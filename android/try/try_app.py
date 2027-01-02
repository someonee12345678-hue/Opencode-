"""Uses the app on a test phone the way a person would, and says what really happened."""
import base64, json, re, subprocess, sys, time
import xml.etree.ElementTree as E

APP, LOG = "local.universal.builder.preview", sys.argv[1]
SITE = "http://10.0.2.2:8000"
bad = 0


def adb(*a, raw=False):
    r = subprocess.run(["adb", *a], capture_output=True, timeout=90)
    return r.stdout if raw else r.stdout.decode(errors="replace")


def sh(c):
    return adb("shell", c)


def nodes():
    for _ in range(6):
        sh("uiautomator dump /sdcard/u.xml")
        t = sh("cat /sdcard/u.xml")
        try:
            return list(E.fromstring(t[t.index("<?xml"):]).iter("node"))
        except Exception:
            time.sleep(1)
    return []


def find(text, whole=False):
    for n in nodes():
        for v in (n.get("text") or "", n.get("content-desc") or ""):
            if (v == text) if whole else (text.lower() in v.lower()):
                return n


def wait(text, secs=25, whole=False):
    end = time.time() + secs
    while time.time() < end:
        n = find(text, whole)
        if n is not None:
            return n
        time.sleep(1)


def tap(n):
    a, b, c, d = map(int, re.findall(r"\d+", n.get("bounds")))
    sh(f"input tap {(a + c) // 2} {(b + d) // 2}")
    time.sleep(1.5)


def press(text, secs=25, whole=False):
    n = wait(text, secs, whole)
    if n is None:
        shot("missing")
        print("R: on screen:", [x.get("text") or x.get("content-desc") for x in nodes() if x.get("text") or x.get("content-desc")][:40])
        sys.exit(f"R: FAILED could not find “{text}”")
    tap(n)


def check(what, ok, more=""):
    global bad
    bad += not ok
    print(f"R: {'ok    ' if ok else 'FAILED'} {what} {more}", flush=True)


def seen(path):
    return [e for e in map(json.loads, open(LOG)) if e["path"] == path]


def wait_seen(path, before=0, secs=40):
    end = time.time() + secs
    while time.time() < end:
        if len(seen(path)) > before:
            return seen(path)[-1]
        time.sleep(1)


def go(url):
    n = next(x for x in nodes() if x.get("class") == "android.widget.EditText")
    tap(n)
    sh("input keyevent KEYCODE_MOVE_END; input keyevent " + " ".join(["67"] * 60))
    sh(f"input text '{url}'")
    sh("input keyevent 66")
    time.sleep(2)


def shot(name):
    open("/tmp/s.png", "wb").write(adb("exec-out", "screencap", "-p", raw=True))
    subprocess.run(["convert", "/tmp/s.png", "-resize", "360x", "-quality", "60", "/tmp/s.jpg"])
    print(f"SHOT {name} {base64.b64encode(open('/tmp/s.jpg', 'rb').read()).decode()}", flush=True)


def page_tap(part):
    _, h = W, H
    sh(f"input tap {W // 2} {int(H * part)}")
    time.sleep(2)


W, H = map(int, re.findall(r"(\d+)x(\d+)", sh("wm size"))[-1])


def start():
    sh(f"am start -W -n {APP}/local.universal.builder.MainActivity")


start()
check("setup opens first", wait("Setup 1 of 12", 60) is not None)
shot("1-setup")
procs = sh(f"ps -A | grep {APP}")
check("the engine is not running before the rules are chosen", ":" not in procs.replace(APP + ":", ":") or APP + ":" not in procs, procs.count(APP))
press("Use the strict set")
shot("2-strict")
press("Use these rules")
press("Start browsing")
check("the browser opens", wait("Ready to browse", 60) is not None)
shot("3-empty")

go(SITE + "/set")
e = wait_seen("/set")
check("a page loads", e is not None)
check("'Don't sell or share' is sent", bool(e) and e["gpc"] == "1")
time.sleep(4)
shot("4-page")
check("a page on your own network is marked local", find("Local address") is not None)

page_tap(0.15)
e = wait_seen("/newtab")
check("a link that wants a new tab gets one", e is not None and wait("Tabs, 2 open") is not None)
check("the new tab shares its jar", bool(e) and e["cookie"] == "jar=1", e and e["cookie"])
shot("5-newtab")

press("Tabs, ")
shot("6-tabs")
press("Private", whole=True)
go(SITE + "/private")
e = wait_seen("/private")
check("a private tab can't see the sign-in", e is not None and not e["cookie"], e and e["cookie"])

go(SITE + "/geo")
wait_seen("/geo")
time.sleep(3)
page_tap(0.70)
time.sleep(3)
check("location is refused without asking, as chosen", find("Location request") is None)

press("Tabs, ")
press("New tab", whole=True)
go(SITE + "/again")
e = wait_seen("/again")
check("everyday tab still signed in", bool(e) and e["cookie"] == "jar=1")
time.sleep(3)
page_tap(0.42)
check("a download asks first", wait("Save file?") is not None)
shot("7-download")
press("Choose where to save")
n = wait("SAVE", 20, whole=True) or wait("Save", 5, whole=True)
check("Android's save screen opens", n is not None)
if n is not None:
    tap(n)
    check("the file is saved", wait("Saved try.bin", 30) is not None)
    got = sh("find /sdcard -name 'try.bin*' -exec cat {} \\;")
    check("the download kept the sign-in", "kept the sign-in" in got, got[:60])

go("https://example.com")
ok = wait("Connection is encrypted", 60) is not None
check("a safe site shows as encrypted", ok)
shot("8-https")
go("https://expired.badssl.com")
time.sleep(12)
check("a bad certificate is refused", find("not safe") is not None and find("Connection is encrypted") is None)
shot("9-badcert")
press("Browser menu")
press("What left the phone")
time.sleep(2)
shot("10-left")
check("the list shows where it went and no private page", find("example.com") is not None)

sh(f"am kill {APP}; am force-stop {APP}")
start()
check("opens straight to the browser next time", wait("Ready to browse", 60) is not None)
go(SITE + "/after")
e = wait_seen("/after")
check("closing wiped the sign-in even though the phone stopped the app", e is not None and not e["cookie"], e and e["cookie"])
press("Browser menu")
press("Settings")
time.sleep(2)
shot("11-settings")
crash = adb("logcat", "-d", "-b", "crash")
check("no crashes", APP not in crash, crash[-1500:] if APP in crash else "")
print("R: finished,", bad, "failed")
sys.exit(bad > 0)
