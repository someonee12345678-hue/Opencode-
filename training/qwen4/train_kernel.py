"""Overnight Qwen4 coder training kernel (issue #717, Part 3).

Runs on Kaggle as a pushed script kernel, never inside a held Actions
runner. It trains the same attention + gated-delta-net LoRA on the same
GGUF quant the memory probe passed with (phone/llm/qwen4/kaggle_memory.py),
on the private dataset built by dataset_builder.py, and:

- resumes from the newest checkpoint found in the kernel output/input,
- saves a checkpoint every few hundred steps to /kaggle/working,
- stops before Kaggle's 12-hour session limit (Kaggle's own docs,
  https://www.kaggle.com/docs/notebooks, read 2026-12-25: "12 hours
  execution time for CPU and GPU notebook sessions"),
- keeps the week's GPU time under half the weekly quota. The weekly quota
  number itself is shown only on the signed-in account page
  (https://www.kaggle.com/settings), so it is an input here
  (QWEN4_WEEKLY_GPU_QUOTA_HOURS, default 30) and the week's use is carried
  in week_state.json in the kernel output,
- exports the adapter as a GGUF LoRA (q8_0) plus train_report.json.

The budget helpers are pure stdlib so they are unit-tested off Kaggle.
"""
import json
import os
from pathlib import Path
import time

SESSION_LIMIT_SECONDS = 12 * 3600
DEFAULT_WEEKLY_QUOTA_HOURS = 30.0
WEEK_BUDGET_FRACTION = 0.5
DEFAULT_NIGHT_CAP_SECONDS = 5 * 3600
CHECKPOINT_EVERY_STEPS = 200


def week_key(moment=None):
    import datetime
    moment = moment or datetime.datetime.now(datetime.timezone.utc)
    iso = moment.isocalendar()
    return f"{iso[0]}-W{iso[1]:02d}"


def week_budget_seconds(quota_hours=DEFAULT_WEEKLY_QUOTA_HOURS):
    return int(quota_hours * 3600 * WEEK_BUDGET_FRACTION)


def allowed_seconds(state, quota_hours=DEFAULT_WEEKLY_QUOTA_HOURS,
                    night_cap=DEFAULT_NIGHT_CAP_SECONDS, key=None):
    """Seconds this run may train: the smallest of the caps still left."""
    key = key or week_key()
    used = state.get(key, 0) if isinstance(state, dict) else 0
    return max(0, min(night_cap, week_budget_seconds(quota_hours) - used,
                      SESSION_LIMIT_SECONDS - 600))


def record_use(state, seconds, key=None):
    key = key or week_key()
    state = dict(state or {})
    state[key] = state.get(key, 0) + int(seconds)
    return state


def newest_checkpoint(folder):
    """The newest checkpoint-* directory under `folder`, or None."""
    folder = Path(folder)
    if not folder.is_dir():
        return None
    candidates = [p for p in folder.rglob("checkpoint-*") if p.is_dir()]
    if not candidates:
        return None
    return max(candidates, key=lambda p: (p.stat().st_mtime, p.name))


def quant_from_probe(input_dir, default="UD-IQ2_XXS"):
    """The quant the probe passed with, from its memory.json if attached."""
    for report in Path(input_dir).rglob("memory.json"):
        try:
            data = json.loads(report.read_text())
        except (OSError, ValueError):
            continue
        if data.get("status") == "ok" and data.get("stage") == "complete":
            gguf = data.get("gguf", "")
            for quant in ("UD-IQ2_XXS", "UD-IQ1_S"):
                if quant in gguf:
                    return quant
    return default


def run():
    working = Path("/kaggle/working")
    if not working.is_dir():
        raise SystemExit("Run this script in a Kaggle GPU notebook.")
    inputs = Path("/kaggle/input")
    report = {"status": "running", "stage": "setup"}
    started = time.monotonic()

    def save():
        report["elapsed_seconds"] = round(time.monotonic() - started, 1)
        tmp = working / "train_report.json.tmp"
        tmp.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
        tmp.replace(working / "train_report.json")

    save()
    state_file = next(inputs.rglob("week_state.json"), None) if inputs.is_dir() else None
    state = json.loads(state_file.read_text()) if state_file else {}
    quota = float(os.environ.get("QWEN4_WEEKLY_GPU_QUOTA_HOURS", DEFAULT_WEEKLY_QUOTA_HOURS))
    budget = allowed_seconds(state, quota_hours=quota)
    report.update(week=week_key(), week_budget_seconds=week_budget_seconds(quota),
                  allowed_seconds=budget)
    if budget <= 0:
        report.update(status="skipped", stage="budget",
                      reason="the week's GPU budget (half the weekly quota) is used up")
        save()
        (working / "week_state.json").write_text(json.dumps(state, indent=2) + "\n")
        return

    # Unsloth must patch Transformers and TRL before they are imported.
    from unsloth import FastModel
    import torch
    from datasets import Dataset
    from transformers import AutoTokenizer
    from trl import SFTConfig, SFTTrainer

    if not torch.cuda.is_available():
        raise RuntimeError("Select an NVIDIA GPU accelerator in Kaggle.")
    quant = quant_from_probe(inputs)
    report["quant"] = quant
    dataset_file = next(inputs.rglob("train.jsonl"), None)
    if dataset_file is None:
        raise RuntimeError("The private training dataset (train.jsonl) is not attached.")
    rows = [json.loads(line) for line in dataset_file.read_text().splitlines() if line.strip()]
    report["rows"] = len(rows)
    report["stage"] = "data"
    save()
    reference = AutoTokenizer.from_pretrained("Qwen/Qwen4-35B-A3B", trust_remote_code=True)
    dataset = Dataset.from_dict({"text": [row["text"] for row in rows]})

    resume = newest_checkpoint(inputs) or newest_checkpoint(working)
    report["resume_from"] = str(resume) if resume else None
    report["stage"] = "load"
    save()
    model, processor = FastModel.from_pretrained(
        model_name="unsloth/Qwen4-35B-A3B-GGUF",
        gguf_file=f"{quant}/Qwen4-35B-A3B-{quant}-00001-of-00002.gguf",
        gguf_packed=True, offload_layers="auto", max_seq_length=4096,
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
    trainable = [(name, p.numel()) for name, p in model.named_parameters() if p.requires_grad]
    if not trainable or any(
        ".lora_" not in name or any(part in name for part in (
            ".experts.", ".router.", ".engram.", ".gate.", "per_layer_token_embd",
        )) for name, _ in trainable
    ):
        raise RuntimeError("Unexpected trainable parameters in the attention LoRA.")
    tokenizer = getattr(processor, "tokenizer", processor)
    trainer = SFTTrainer(
        model=model, processing_class=tokenizer, train_dataset=dataset,
        args=SFTConfig(
            max_length=4096, packing=False, per_device_train_batch_size=1,
            gradient_accumulation_steps=4, learning_rate=2e-4, optim="adamw_8bit",
            logging_steps=20, save_strategy="steps", save_steps=CHECKPOINT_EVERY_STEPS,
            save_total_limit=2, dataloader_num_workers=0, seed=3407,
            report_to="none", output_dir=str(working / "trainer"),
            max_time=budget,
        ),
    )
    report["stage"] = "train"
    save()
    result = trainer.train(resume_from_checkpoint=str(resume) if resume else None)
    report.update(completed_steps=result.global_step, training_loss=result.training_loss)

    report["stage"] = "export"
    save()
    adapter_dir = working / "adapter"
    model.save_pretrained_gguf(str(adapter_dir), processor,
                               save_method="lora", quantization_method="q8_0")
    adapters = sorted(p.name for p in adapter_dir.rglob("*.gguf"))
    if not adapters:
        raise RuntimeError("Export produced no LoRA GGUF.")
    state = record_use(state, time.monotonic() - started)
    (working / "week_state.json").write_text(json.dumps(state, indent=2) + "\n")
    report.update(status="ok", stage="complete", adapter_files=adapters)
    save()


if __name__ == "__main__":
    try:
        run()
    except Exception as error:  # keep the report for the watcher
        report_path = Path("/kaggle/working/train_report.json")
        data = {}
        if report_path.exists():
            data = json.loads(report_path.read_text())
        data.update(status="failed", error_type=type(error).__name__)
        report_path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
        raise
