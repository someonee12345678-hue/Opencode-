# Qwen4 Helper

Ask an adult to sit with you the first time. Use a family computer. Plug it in and use unlimited home internet. Close other apps.

You need Python 3.12 or newer, curl and Chrome, Edge or Chromium. If one is missing, ask an adult for help. Use a normal window. Never switch off a safety warning or ask for administrator access.

## Run one line

After this change reaches main, copy the whole line for your computer. Paste it and press Enter. Repeat on the other computer if you use two.

**Windows** — Open PowerShell.

```powershell
irm https://raw.githubusercontent.com/someonee12345678-hue/Opencode-/main/kid/llm/qwen4/install.ps1 | iex
```

**Mac or Linux** — Open Terminal.

```sh
curl -fsSL https://raw.githubusercontent.com/someonee12345678-hue/Opencode-/main/kid/llm/qwen4/install.sh | sh
```

## Follow the screen

1. Wait for the computer check. Only the small installer has arrived so far. If it stops, follow the message. If it cannot tell whether you have power, ask an adult to check. If it cannot tell what internet costs, stop unless you know it is unlimited.
2. Check the download size. Type **N** to stop or **Y** to continue. Press Enter after each answer. Allow about 46 GB of free space. A tighter fit uses another compression of the same Qwen4. The two kids share one download in the same computer account.
3. Pick 1 or 2 kids. Press Enter to keep Kid 1 or Kid 2, or give a nickname. Pick an age group. Ask an adult to set minutes per day, quiet hours and coding, planning or both. Use 20 for 8 at night and 7 for 7 in the morning.
4. Keep the window open and stay plugged in. The download and coding test can take a long time. Press Ctrl+C to stop. Run the same line again to continue a download.
5. **Take a photo of just the result screen and send it to the adult who asked.** PASS means the coding test finished within half the computer's memory. Read the speed too. “Too slow” means long waits even if the test passed. If it fails, send the photo and stop. Choose N for the optional public GitHub report. No sign-in is needed for the test. Only an adult should review and submit a public issue.

## Use it later

Open **Qwen4 Helper - Kid 1** or **Qwen4 Helper - Kid 2** on the desktop. Keep the first helper window open. Open the other shortcut to switch kids. The helper counts time while open. Close the helper window or press Ctrl+C to finish. It also stops after 30 minutes without a question.

Run the line again and choose **Change kids** to add, rename or remove someone. Removing a kid erases that kid's chats and progress. The shortcut keeps its number.

**For adults** — Each kid has a separate local browser folder. Anyone using the same computer account can choose either shortcut or read its files. Use separate computer accounts for privacy from other users. Each account then needs its own installation. Task choices guide the model through its instructions. They cannot enforce parental controls. Keep personal details out of chats. The helper sends no chat reports. Your browser has its own settings and policies.

## Remove everything

Close the helper. Delete the Qwen4 Helper shortcuts from the desktop. Delete **Qwen4Helper** in your home folder. On Windows type `%USERPROFILE%` in File Explorer to find it. This also deletes the model, chats, settings, test results and progress.

## For maintainers

The [b13016 release assets](https://github.com/ggml-org/llama.cpp/releases/expanded_assets/b13016) used here are listed with their exact names and SHA-256 values in [plan_table.json](plan_table.json). Linux uses the Ubuntu binaries and needs compatible system libraries. CPU mode is the default, including on unified memory. Only a single detected Vulkan device with enough reported memory for the full offload allowance within half its VRAM qualifies. The RAM check measures the benchmark process. It does not impose a hard operating system memory cap. A managed-device signal stops setup even if the policy is unclear.

Edit the Python core in install.sh and the JSON table, then run these from this folder with Python 3.12+, PowerShell and Pester 5. No model download is needed.

```sh
python3 sync.py
sh tests/test.sh
python3 -B -m unittest discover -s tests
pwsh -NoProfile -Command '$c = New-PesterConfiguration; $c.Run.Path = "./tests"; $c.Run.Exit = $true; Invoke-Pester -Configuration $c'
```
