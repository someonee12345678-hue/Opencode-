# Qwen4 stage 1 on the Dell Latitude 5420

Paste this single line into Windows PowerShell after the change is merged to main.

```powershell
irm https://raw.githubusercontent.com/someonee12345678-hue/Opencode-/main/laptop/llm/qwen4/run.ps1 | iex
```

The runner downloads the official llama.cpp b13016 CPU, Vulkan and Intel SYCL Windows x64 packages and the same pinned Unsloth UD-IQ1_S and UD-IQ2_XXS model shards as the [phone benchmark](https://github.com/someonee12345678-hue/apccs/issues/315). It verifies SHA-256 for every download and checks exact GGUF sizes. Both shards stay together on the SSD. The runner requests mmap and lazy Engram reads. Everything stays in `%USERPROFILE%\llm-qwen4\` and works with the laptop's existing drivers. No admin rights, API keys, paid services or telemetry are required.

The initial download is about 22 GB for 1-bit or 45 GB for both. At a sustained 100 Mbps, allow about 30–60 minutes for downloads, plus verification, extraction and benchmarking. The runner falls back to 1-bit if both quants would leave less than 20 GB free. Run the same line again to reuse verified files and resume interrupted downloads.

## Reading and sharing results

Once the run finishes, the browser opens a GitHub issue with the summary already filled in. Review the text and tap **Submit new issue**. GitHub uses your browser sign-in. The script saves the full `results.json` and `summary.txt` in the same folder.

- Baseline results show separate llama-bench tests for a 128-token prompt and 64-token generation, with 4 and 8 CPU threads and with up to 99 layers requested on Vulkan and SYCL. Peak MiB is the highest observed Windows peak working set, comparable to peak RSS. CPU flags and Engram placement appear when confirmed by llama.cpp output.
- Windows process read MB/token estimates read transfers from the generation-start marker to the generation result. It can count cached reads and miss memory-mapped page-ins. The shared `generation_read_mb_per_token` field is therefore null, and the Windows estimate is in `generation_process_read_mb_per_token`. A missing sample displays as `n/a`.
- CPU MTP is an exploratory llama-cli run with its own chat prompt and up to 64 generated tokens. Compare baseline rows across devices. Failed backends report recognized diagnostics and exit codes. A GPU result without verified layer offload is marked as unconfirmed.

Official metadata for the pins is available in the [llama.cpp release assets](https://github.com/ggml-org/llama.cpp/releases/expanded_assets/b13016) and the [Unsloth model revision](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/9bf175881f7277a5721b020e78d42b0983b07cb1).

## Optional Qwen4 owner mode

Install the normal models using the command above. For owner mode, use a local
checkout and Python 3.9 or newer. After the reviewed release workflow publishes
`models.lock`, run these commands from the repository root:

```powershell
.\laptop\llm\qwen4\run.ps1 -InstallOwner -OwnerBench
. .\laptop\llm\qwen4\owner.ps1
qwen4-owner on
```

The benchmark writes `$env:USERPROFILE\llm-qwen4\owner-bench.json`. It compares
the base and the base with LoRA for each installed quant on CPU, including peak
working set, adapter load diagnostics, and the fixed-seed sunrise comparison.
A disk-limited install can benchmark the 1-bit quant and will report the
missing 2-bit shards.

Keep the owner terminal open. In a separate PowerShell window, dot-source
`owner.ps1` and use `qwen4-owner status` or `qwen4-owner off`. Use the private
session passphrase as the bearer credential in your local API client at
`http://localhost:8087/v1`. Run `qwen4-shared on` in a separate window to use
the managed normal server. Pass `-Quant UD-IQ1_S` to both commands to use the
1-bit base. See the [phone owner mode instructions](../../../phone/llm/README.md#qwen4-owner-mode-on-the-phone)
for RAM-based pause and restart, idle shutdown, and routing restrictions.
