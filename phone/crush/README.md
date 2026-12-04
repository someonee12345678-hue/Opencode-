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
export OPENCODE_API_KEY=your-key-here
```

Type it yourself. Never paste a key into a chat, an issue, or a pull request.

## The one-minute test

Run this script:

```
bash ~/repos/Opencode-/phone/crush/try.sh
```

It uses Big Pickle (`opencode-zen/big-pickle`), the free model in Crush's OpenCode Zen list, for both the main and the small model. Crush's default model, `deepseek-v4.1-flash`, costs money, so the script asks for Big Pickle instead.

The script never approves an edit for you. If Crush asks you to allow the edit, say yes when it does.

## The same test by hand

Make a file to work on:

```
mkdir -p ~/crush-test
echo "hello" > ~/crush-test/hello.txt
```

Ask Crush to change it:

```
cd ~/crush-test
crush run -c ~/crush-test -m opencode-zen/big-pickle --small-model opencode-zen/big-pickle "add a second line that says hello again to hello.txt"
```

Look at the file, it should now have two lines:

```
cat ~/crush-test/hello.txt
```

Then continue the same session:

```
crush run -C -c ~/crush-test -m opencode-zen/big-pickle --small-model opencode-zen/big-pickle "now add a third line"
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
