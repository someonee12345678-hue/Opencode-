# Crush on the phone (a test only)

This installs [Crush](https://github.com/charmbracelet/crush) on your phone in Termux so you can try it for a minute. It is a test, not a permanent setup. Nothing here needs sudo, and nothing here needs a key from anybody else.

The installer downloads one pinned release (`0.105.0`, the Android arm64 asset `crush_0.105.0_Android_arm64.tar.gz`), checks it against the `checksums.txt` that the same release publishes, and unpacks it into `$PREFIX/bin`. It also turns off Crush's metrics in `~/.bashrc`. It changes no other files, and you can run it twice.

## Install it

Get the newest copy of this repository, then run the installer:

```
git -C ~/repos/Opencode- pull --ff-only
bash ~/repos/Opencode-/phone/crush/install.sh
```

The installer asks for nothing and prints the version at the end.

There is a small text test for the installer. Run it any time:

```
python3 ~/repos/Opencode-/phone/crush/test_install_text.py
```

## Your own key

Crush needs a key of your own. You add it yourself, in your own Termux window:

```
export NVIDIA_API_KEY=your-key-here
```

Get the key from https://build.nvidia.com/settings/api-keys. Type it yourself. Never paste a key into a chat, an issue, or a pull request.

OpenCode Zen's free models do not work in Crush: they are free inside OpenCode only, and Crush gets "Free usage limit reached" from them. NVIDIA's free API works in Crush, so the test below uses your own NVIDIA key.

## The one-minute test

Run this script:

```
bash ~/repos/Opencode-/phone/crush/try.sh
```

It writes `~/crush-test/.crushrc` with the free NVIDIA provider and the free model `nvidia/minimaxai/minimax-m3.1-flash` for both the main and the small model, then asks Crush to add two lines to `~/crush-test/hello.txt`. Crush's default model, `deepseek-v4.1-flash`, costs money, so the script asks for the NVIDIA model instead.

The config file allows the `view`, `ls` and `edit` tools, so Crush does not stop to ask for those. The script never turns on Crush's yolo flag.

## The same test by hand

Make a file to work on, and write the same config the script writes:

```
mkdir -p ~/crush-test
echo "hello" > ~/crush-test/hello.txt
cat > ~/crush-test/.crushrc <<'CRUSHRC'
provider add nvidia --type completions --base-url "https://integrate.api.nvidia.com/v1" --api-key "$NVIDIA_API_KEY"
model add nvidia/minimaxai/minimax-m3.1-flash --name "MiniMax M3.1 Flash (NVIDIA, free)" --context-window 262144 --default-max-tokens 8192 --price-input 0 --price-output 0
permissions allow view ls edit
CRUSHRC
```

The `~/crush-test/.crushrc` file holds the literal text `$NVIDIA_API_KEY`, never the key itself. Crush reads it when it starts in that folder.

Ask Crush to change the file:

```
cd ~/crush-test
crush run -m nvidia/minimaxai/minimax-m3.1-flash --small-model nvidia/minimaxai/minimax-m3.1-flash "add a second line that says hello again to hello.txt"
```

Look at the file, it should now have two lines:

```
cat ~/crush-test/hello.txt
```

Then continue the same session:

```
crush run -C -m nvidia/minimaxai/minimax-m3.1-flash --small-model nvidia/minimaxai/minimax-m3.1-flash "now add a third line"
```

Check the file again:

```
cat ~/crush-test/hello.txt
```

## Remove it

Remove the binary from Termux's bin folder:

```
rm "$PREFIX/bin/crush"
```

Remove the two lines from `~/.bashrc` if you want them gone:

```
sed -i '/CRUSH_DISABLE_METRICS=1/d; /DO_NOT_TRACK=1/d' ~/.bashrc
```

Remove the test folder:

```
rm -rf ~/crush-test
```
