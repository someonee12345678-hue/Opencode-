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
