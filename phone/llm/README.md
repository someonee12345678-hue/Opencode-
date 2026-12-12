# Local models on the phone (tool step 4)

This installs llama.cpp in Termux on your phone and downloads two small GGUF
models, so you can test a local model at night: plugged in, on Wi-Fi, while the
phone charges. Nothing here needs an account, a key or root access.

Both models come from the official Qwen repositories on Hugging Face, and the
installer checks the sha256 of every file it fetches:

| mode | model | size | repository |
| --- | --- | --- | --- |
| night | Qwen3 4B, Q4_K_M | 2.5 GB | `Qwen/Qwen3-4B-GGUF` |
| day | Qwen2.5 1.5B Instruct, Q4_K_M | 1.1 GB | `Qwen/Qwen2.5-1.5B-Instruct-GGUF` |

The night model does the sorting. The day model is the small one, for a quick
test while you are out and about.

## Install it

Get the newest copy of this repository, then run the installer:

```
git -C ~/repos/Opencode- pull --ff-only && bash ~/repos/Opencode-/phone/llm/install.sh
```

The installer asks for nothing. It installs the official Termux packages
`llama-cpp`, `iproute2` and `termux-api`, then downloads both models into
`~/llm-models/`. Each model is fetched once: when the file is already there and
its sha256 matches, the installer leaves it alone. Run it again whenever you
like, it changes nothing.

The runner is `llama-server` from the `llama-cpp` Termux package. The older
`ollama` package exists in Termux too, but `llama-cpp` is the one used here.

**Wi-Fi only.** The installer stops before the download when the phone is on
mobile data, and it also stops when it cannot tell that the phone is on Wi-Fi.
To use mobile data on purpose, run it with `--allow-mobile-data`:

```
bash ~/repos/Opencode-/phone/llm/install.sh --allow-mobile-data
```

To work out the network, the installer reads `termux-wifi-connectioninfo` when
that tool is there, and otherwise looks at the default route in `ip route`. Only
a default route through `wlan0` counts as Wi-Fi.

## Let Termux run all night

In Android: Settings, Apps, Termux, Battery, **Unrestricted**. Without this,
Android stops Termux in the background and the night run dies in the middle.
Termux also asks for the wake lock, which `bench.py` takes with
`termux-wake-lock` and gives back with `termux-wake-unlock` when it finishes.

The Termux:API app gives the phone the battery readings. Without that app the
battery percentage and the temperature show as "unknown", and the night guard
cannot see the charger, so install the app too.

## The night test

Before bed, plug the phone in and join Wi-Fi, then run:

```
python ~/repos/Opencode-/phone/llm/bench.py --mode night --post 124
```

Night mode refuses to start unless the phone is charging and on Wi-Fi, and it
says why when it stops. `--force` runs it anyway, for a test while the phone is
in your hand.

## The day test

During the day, on mobile data, run the small model:

```
python ~/repos/Opencode-/phone/llm/bench.py --mode day
```

## What it does

`bench.py` is plain Python 3 with only the standard library. It starts
`llama-server` on the loopback address, so the model is loaded once, and it
sends two kinds of request:

- one fixed short prompt, to measure prompt speed and generation speed in
  tokens per second;
- the twenty made-up abstracts in `fixtures/abstracts.json`, one request each,
  asking for JSON like `{"label": "retrieval-rag"}`.

The six labels are `context-and-memory`, `agents-and-tools`, `retrieval-rag`,
`evaluation`, `efficiency` and `other`. The bench counts the correct labels,
the answers that were not valid JSON, and the wall time. It also records the
battery percentage, whether the phone is charging, the temperature and the
network type, before and after the run.

The results are written to `~/llm-bench/results-<mode>-<date>.json`, and a
short table is printed. With `--post <issue>` the same table is posted to that
issue with `gh issue comment`, and nothing else is posted.

Useful options:

- `--limit 3` sorts only the first three abstracts, for a quick check.
- `--force` runs night mode without the charging and Wi-Fi guard.
- `--gpu` lets `llama-server` put the model on the phone's GPU through Vulkan.
  The default is the CPU, which is the same on every phone.

## The text test

The installer and the bench have a text test that needs nothing but Python:

```
python3 ~/repos/Opencode-/phone/llm/test_llm_text.py
```

## Delete the models

The models are the big part. To remove both of them:

```
rm -rf ~/llm-models
```

To keep one and drop the other, delete the single file you do not want from
`~/llm-models/`.

To remove the runner as well:

```
pkg uninstall llama-cpp
```

And to remove the bench results:

```
rm -rf ~/llm-bench
```

## Qwen4 on Snapdragon, Stage 1

This stage measures Qwen4-35B-A3B on the Nothing Phone (3) before tuning expert
caching, Hexagon or MTP. The manual GitHub Actions workflow builds llama.cpp
`b13016` with CPU dot-product/i8mm, Adreno OpenCL and Hexagon support using the
Snapdragon Android preset. The workflow is staged in
[`runner/phone-llm-build.yml`](../../runner/phone-llm-build.yml) for promotion to
`.github/workflows/`. Dispatch it once to publish `phone-llm-b13016`.

In Termux on Wi-Fi, after the release is available and the repository is up to
date, run:

```sh
pkg install -y curl unzip util-linux coreutils python && bash ~/repos/Opencode-/phone/llm/qwen4/install.sh
```

The installer checks the remaining model bytes plus space for the package before a
download and binds the connections to `wlan0`. Use `--allow-mobile-data` to permit other routes.
It verifies the ZIP and resumes partial model downloads in `~/llm-qwen4/`.
The workflow verifies the installer's model lock against the immutable Unsloth
revision and includes a copy in the package. It pins the byte count and SHA-256 for the two shards
of each quant, `UD-IQ1_S` and `UD-IQ2_XXS`. Shard 2 is the Engram table.

```sh
bash ~/repos/Opencode-/phone/llm/qwen4/bench.sh all
```

Use `cpu`, `gpu` or `npu` for a shorter run. For a phone runner job, use that
command in a foreground `JOB: shell` with `TIMEOUT: 1800`. The runner posts
the printed summary to the job issue. Use separate jobs by backend if the
full matrix exceeds the runner's time limit.

Each attempt starts a fresh llama.cpp server on a private Unix socket and
streams one 128-token prompt and 64-token completion. CPU uses four threads
with one six-thread comparison on `UD-IQ1_S`. Accelerator trials request four
offloaded layers to limit allocation on the shared-memory phone. Hexagon tries
one HTP session and then four, with the package libraries on both search paths.
Successful baselines get an MTP comparison where the runtime advertises the
flag. Draft counts in the JSON show whether drafting happened.

Results are saved as `results.json` and `summary.txt` in a new directory under
`~/llm-qwen4/`, updated after each attempt. Compare generation tok/s with the
~20 tok/s demo. Peak RSS comes from the server process's high-water mark and
can include mapped pages. Read MB/tok estimates physical storage reads between
the first observed generation event and completion from `/proc/<pid>/io`.
It excludes load and prefill, uses decimal MB, and can be lower on a warm
filesystem cache. A missing counter appears as `n/a`. File-backed Engram
means llama.cpp reported lazy reads for the table. The kernel can still cache
its pages in RAM.

Use the JSON's layer-offload diagnostics to interpret accelerator numbers.
The summary reports the Hexagon architecture and runtime errors. If Termux
cannot open a FastRPC session, the next test is Android Wireless debugging
with Termux `adb` to localhost. This stage requires neither root nor a PC.

## Qwen4 coder step 1

Both tests report to the **Qwen4 step 1 results** issue in Opencode-.

After the Stage 1 install, leave the phone runner on with Termux:API available.
Between 01:00 and 06:00 Vancouver time it automatically runs the CPU benchmark
once per night when plugged in, connected to Wi-Fi, below 40 °C and out of
owner mode. A pass skips future nights until bench.py or bench.sh changes.
The managed shared server pauses during the run and resumes afterward.
Unplugging, losing Wi-Fi, exceeding 42 °C or exceeding 8,192 MiB server
peak RSS stops the benchmark.

For a manual fallback, close owner mode and run in Termux:

```sh
bash ~/repos/Opencode-/phone/llm/qwen4/bench.sh coder
```

The run uses Qwen4-35B-A3B `UD-IQ2_XXS`, memory-mapped weights and lazy reads,
and four generation and batch threads. It sends 4,032 synthetic coding prompt
tokens and requests 64 generated tokens in one 4,096-token context. A pass
requires complete timings and measured server `VmHWM` at or below 8,192 MiB.
Pick up `results.json` and `summary.txt` from the printed results directory.

Once the workflow in `runner/qwen4-kaggle-auto.yml` is installed in Actions,
merging changes to `phone/llm/qwen4/kaggle_memory.py` or `training/qwen4/**`
into main automatically starts a private Kaggle probe. It uses the repository
secret `KAGGLE_API_TOKEN` or the legacy username and key pair. Kaggle’s
[kernel metadata format](https://github.com/Kaggle/kaggle-cli/blob/main/docs/kernels_metadata.md)
lists `machine_shape` as `NvidiaTeslaT4` for two T4 GPUs.

For a manual fallback, open the
[Unsloth Qwen4 GGUF Kaggle notebook](https://www.kaggle.com/notebooks/welcome?src=https://github.com/unslothai/notebooks/blob/main/nb/Kaggle-Qwen4_%2835B_A3B%29-GGUF_Conversational_IQ2_XXS.ipynb&accelerator=nvidiaTeslaT4)
with internet access and GPU T4 x2. Run its **Installation** cell. Upload
[`kaggle_memory.py`](qwen4/kaggle_memory.py) to the notebook or attach the script
as a Kaggle input. Run it in a fresh Python process from a notebook cell,
using its actual path:

```python
!python /kaggle/working/kaggle_memory.py
```

The default probe trains four optimizer steps at 1,024 tokens on synthetic
coding data. It uses packed `UD-IQ2_XXS` with automatic layer placement and
attention-only LoRA at rank 16, alpha 16 and learning rate 2e-4. Batch size
is 1 with accumulation 4 and packing disabled. To test the smaller quant of
the same model, run with `--quant UD-IQ1_S`. To test longer training sequences,
pass `--length 2048` or `--length 4096` in a separate run.

Each run writes `memory.json` under its own `/kaggle/working/qwen4-memory-*`
directory. It records wall-clock seconds per optimizer step, per-GPU PyTorch
allocator peaks and the training process's peak RSS. The `through_training`
snapshot excludes export. The last stage in the report helps locate a failure
if Kaggle kills the process. A successful run saves a smoke-test LoRA GGUF in
the output directory. Keep it in Kaggle for this probe. The [Unsloth Qwen4
training guide](https://unsloth.ai/docs/models/qwen4/train) covers the loader
and export API.

## BigMoeOnEdge Stage 2 candidate

After Claude moves `runner/phone-bigmoe-build.yml` into the Actions workflows,
run **Build phone BigMoeOnEdge** to publish `phone-bigmoe-58ef986`. The Android
arm64 package includes CPU streaming and Hexagon prefill support.

Install in Termux over Wi-Fi from your current checkout:

```sh
bash ~/repos/Opencode-/phone/llm/bigmoe/install.sh
```

The installer needs about 21 GB free for the release and the pinned
Qwen3.6-35B-A3B Q4_K_M GGUF. Rerun the same command to resume an interrupted download.

Run the benchmark:

```sh
bash ~/repos/Opencode-/phone/llm/qwen4/bench.sh bigmoe
```

The benchmark runs CPU expert streaming at four and six threads with a 3,000 MiB
cache and opens the two Stage 1 Qwen4 quants directly from `~/llm-qwen4/models`
when their shards are present. It records loader architecture errors explicitly.
Use `all` to include the installed BigMoeOnEdge backend with the Stage 1 runs.

Results go into `~/llm-qwen4/results-*/`. BigMoeOnEdge reports the token count
after applying each model's template to the fixed text prompt. Stage 1 sends
exactly 128 token IDs. BigMoeOnEdge's read metric uses its own decode-phase
expert-read counter, converted to decimal MB per generated token. Stage 1
samples the process's physical read counter during generation.

## Qwen4 owner mode on the phone

After the reviewed `runner/phone-llm-build.yml` workflow is promoted and run,
install the optional adapter on Wi-Fi. The existing normal GGUFs are reused.

```sh
cd ~/repos/Opencode-/phone/llm/qwen4
bash install.sh --owner
bash bench.sh owner
```

The bench compares normal vs LoRA on CPU for each quant and writes
`~/llm-qwen4/owner-bench.json`. It records load status, prompt and generation
speed, peak RSS, adapter load messages, and whether the same fixed-seed sunrise
prompt produced different text with the adapter disabled and enabled. Identical
responses are possible even when the loader confirms the adapter. Compatibility
with the quantized GGUFs needs a result from the device.

Start the normal server with `python3 owner_mode.py on --shared` if you want the
owner switch to manage it. If you already run a normal server, stop it and switch
to that command to enable automatic pause and restart. Then run these commands
in separate local terminals as needed:

```sh
./qwen4-owner on
./qwen4-owner status
./qwen4-owner off
```

Keep the `on` terminal open. Use the private session passphrase you entered as
the bearer credential in your local API client on `http://localhost:8087/v1`.
Use `--quant UD-IQ1_S` on both servers if you use the 1-bit base. Both servers
use mmap. The switch pauses the managed normal server if available RAM falls
below the measured owner peak plus 1 GB, or if no matching measurement is
available. It resumes the normal server when owner mode stops, including after
60 idle minutes. Owner requests in progress defer the idle shutdown.

Keep the owner terminal and passphrase in your own OS account. Only the normal
server is eligible for OmniRoute discovery. Never add the owner endpoint or
credential to a router, builder, Conductor, or kid profile.

If the adapter fails to load, keep the diagnostics from `owner-bench.json`.
The merged fallback is an explicit download of about 23 GB:

```sh
bash install.sh --full-model
./qwen4-owner on --full-model
```

The installer records the selected adapter and its release pins under
`~/llm-qwen4/models/owner/`. The root adapter uses scale 1.8. AtomicChat's
[recompute README](https://huggingface.co/AtomicChat/Qwen4-35B-A3B-Uncensored-GGUF/blob/main/recompute-20261205/README.md)
currently describes an alternative build and leaves the published adapter in place.
