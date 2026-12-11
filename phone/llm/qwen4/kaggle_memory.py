"""Measure packed Qwen4 GGUF attention LoRA on a Kaggle GPU runtime."""
import argparse
from importlib.metadata import version
import json
import math
from pathlib import Path
import resource
import tempfile
import time

MODEL = "unsloth/Qwen4-35B-A3B-GGUF"
BATCH_ACCUMULATION = 4
MIB = 1024 ** 2


def synthetic_data(tokenizer, length, rows):
    # Repeat harmless code to exercise the requested sequence length on every batch.
    examples = []
    for index in range(rows):
        messages = [
            {"role": "user", "content": f"Write Python tests for adding {index}."},
            {"role": "assistant", "content": "assert add(x) == x + 1\n" * length},
        ]
        ids = tokenizer.apply_chat_template(
            messages, tokenize=True, add_generation_prompt=False, return_dict=False,
            truncation=True, max_length=length,
        )
        if len(ids) != length:
            raise ValueError("Could not construct a full-length test sequence.")
        examples.append(ids)
    return examples


def run(args):
    working = Path("/kaggle/working")
    if not working.is_dir():
        raise SystemExit("Run this script in a Kaggle GPU notebook.")
    output = Path(tempfile.mkdtemp(prefix="qwen4-memory-", dir=working))
    gguf = f"{args.quant}/Qwen4-35B-A3B-{args.quant}-00001-of-00002.gguf"
    report = dict(status="running", stage="setup", model=MODEL, gguf=gguf,
                  sequence_length=args.length, requested_steps=args.steps)
    cuda = None
    devices = []

    def save():
        report["process_peak_rss_mib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
        report["gpus"] = [
            dict(index=i, name=cuda.get_device_name(i),
                 total_mib=cuda.get_device_properties(i).total_memory / MIB,
                 peak_allocated_mib=cuda.max_memory_allocated(i) / MIB,
                 peak_reserved_mib=cuda.max_memory_reserved(i) / MIB)
            for i in devices
        ]
        temporary = output / "memory.json.tmp"
        temporary.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
        temporary.replace(output / "memory.json")

    print(f"Results directory {output}", flush=True)
    save()
    try:
        # Unsloth must patch Transformers and TRL before they are imported.
        from unsloth import FastModel
        import torch
        from datasets import Dataset
        from transformers import AutoTokenizer
        from trl import SFTConfig, SFTTrainer

        if not torch.cuda.is_available() or torch.version.cuda is None:
            raise RuntimeError("Select an NVIDIA GPU accelerator in Kaggle.")
        cuda = torch.cuda
        devices = list(range(cuda.device_count()))
        report["versions"] = {name: version(name) for name in (
            "unsloth", "unsloth_zoo", "torch", "transformers", "trl", "gguf",
        )}

        report["stage"] = "data"
        save()
        reference = AutoTokenizer.from_pretrained("Qwen/Qwen4-35B-A3B", trust_remote_code=True)
        dataset = Dataset.from_dict({"input_ids": synthetic_data(
            reference, args.length, args.steps * BATCH_ACCUMULATION,
        )})

        report["stage"] = "load"
        save()
        model, processor = FastModel.from_pretrained(
            model_name=MODEL, gguf_file=gguf, gguf_packed=True,
            offload_layers="auto", max_seq_length=args.length,
            full_finetuning=False,
        )
        report["stage"] = "lora"
        save()
        model = FastModel.get_peft_model(
            model, finetune_vision_layers=False, finetune_language_layers=True,
            finetune_attention_modules=True, finetune_mlp_modules=False,
            r=16, lora_alpha=16, lora_dropout=0, bias="none",
            use_gradient_checkpointing="unsloth", random_state=3407,
        )
        trainable = [(name, parameter.numel()) for name, parameter in model.named_parameters()
                     if parameter.requires_grad]
        if not trainable or any(
            ".lora_" not in name or any(part in name for part in (
                ".experts.", ".router.", ".engram.", ".gate.", "per_layer_token_embd",
            )) for name, _ in trainable
        ):
            raise RuntimeError("Unexpected trainable parameters in the attention LoRA.")
        report["trainable_parameters"] = sum(count for _, count in trainable)
        tokenizer = getattr(processor, "tokenizer", processor)
        trainer = SFTTrainer(
            model=model, processing_class=tokenizer, train_dataset=dataset,
            args=SFTConfig(
                max_length=args.length, packing=False,
                per_device_train_batch_size=1,
                gradient_accumulation_steps=BATCH_ACCUMULATION,
                max_steps=args.steps, learning_rate=2e-4,
                optim="adamw_8bit", logging_steps=1, save_strategy="no",
                dataloader_num_workers=0, seed=3407, report_to="none",
                output_dir=str(output / "trainer"),
            ),
        )

        report["stage"] = "train"
        save()
        started = time.monotonic()
        result = trainer.train()
        for device in devices:
            cuda.synchronize(device)
        seconds = time.monotonic() - started
        if result.global_step != args.steps or not math.isfinite(result.training_loss):
            raise RuntimeError("Training did not complete the requested steps with finite loss.")
        report.update(completed_steps=result.global_step, training_loss=result.training_loss,
                      train_seconds=seconds, seconds_per_step=seconds / result.global_step)
        save()
        report["through_training"] = {
            "process_peak_rss_mib": report["process_peak_rss_mib"],
            "gpus": report["gpus"],
        }

        report["stage"] = "export"
        save()
        adapter_dir = output / "adapter"
        model.save_pretrained_gguf(
            str(adapter_dir), processor, save_method="lora", quantization_method="q8_0",
        )
        adapters = sorted(
            path.relative_to(output).as_posix() for path in adapter_dir.rglob("*.gguf")
        )
        if not adapters:
            raise RuntimeError("Export produced no LoRA GGUF.")
        report.update(status="ok", stage="complete", adapter_files=adapters)
    except Exception as error:
        report.update(status="failed", error_type=type(error).__name__)
        raise
    finally:
        save()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quant", choices=("UD-IQ2_XXS", "UD-IQ1_S"), default="UD-IQ2_XXS")
    parser.add_argument("--length", type=int, choices=(512, 1024, 2048, 4096), default=1024)
    parser.add_argument("--steps", type=int, default=4)
    args = parser.parse_args()
    if args.steps < 1:
        parser.error("--steps must be positive")
    run(args)
