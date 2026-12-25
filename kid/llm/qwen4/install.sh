#!/bin/sh
set -eu
if ! python3 -c 'import sys; assert sys.version_info >= (3,12)' 2>/dev/null; then
    echo 'Ask an adult for Python 3.12 or newer. Then run the line again.'
    exit 1
fi
umask 077
python3 -c 'import sys; SOURCE=sys.stdin.read(); __file__="<stdin>"; exec(SOURCE)' "$@" <<'PYTHON'
# BEGIN CORE
import gzip, signal, ctypes, hashlib, http.client, http.server, json, math, os, platform
import re, shutil, socket, subprocess, sys, tarfile, threading, time
import urllib.parse, webbrowser, zipfile
from pathlib import Path

TABLE = json.loads(r"""{"builds":{"Windows-x64":["llama-b13016-bin-win-cpu-x64.zip","7e207a3cc9308f053f217bbf8b4f073625cff47bc48a54e6cf1132afb2a892aa"],"Windows-x64-vulkan":["llama-b13016-bin-win-vulkan-x64.zip","7d4874f7936fea638fa044c75ca19b9d70090c5ec58fce507069c9837922cf26"],"Windows-arm64":["llama-b13016-bin-win-cpu-arm64.zip","9ce7da39bade3163e1fa70f7b4c489fd5f01b1ac5077276393a5038784237a30"],"Windows-arm64-vulkan":["llama-b13016-bin-win-vulkan-arm64.zip","1f55a589e313eb8fdef91e932767b2345b9fd75d715e9aa99781dceb05c06cb4"],"Linux-x64":["llama-b13016-bin-ubuntu-x64.tar.gz","63f3a3aefa7c02059982b553a85173871e111f58ace687d4885136c4901b96f4"],"Linux-x64-vulkan":["llama-b13016-bin-ubuntu-vulkan-x64.tar.gz","c42d75cbb67985d83ce3e1d93b32894618d782154e6e940acc0dff0f9f079901"],"Linux-arm64":["llama-b13016-bin-ubuntu-arm64.tar.gz","c8cef68fc47a72fde6c0c750dc443f33bdeef54aa44792a30d428d9eee35a6e8"],"Linux-arm64-vulkan":["llama-b13016-bin-ubuntu-vulkan-arm64.tar.gz","ad20166e8375d2553081fe6b9468a24ff4134cc9154b6aa8cb7eccec5d69b498"],"Darwin-x64":["llama-b13016-bin-macos-x64.tar.gz","83805ef4f1bc5d0d4e35c65ad9503a6e29a036badd978542f5bb3c06f6f6de5b"],"Darwin-arm64":["llama-b13016-bin-macos-arm64.tar.gz","72cba52eea8609a22963531291d621fe136d505eeef8309a544bad8703255a2d"]},"context":4096,"generated":64,"fast":5,"slow":1,"reserve":20000000000,"archive":2000000000,"revision":"9bf175881f7277a5721b020e78d42b0983b07cb1","shards":{"UD-IQ2_XXS":[11876524128,"a3279790ac5ed52479275f9d7877f473f98261620541184d51a46d4414e2cc3b"],"UD-IQ1_S":[9752076384,"4356054864a5999aabbf931e13198f0c05bc3e9a65f95ab625caa412a2ce25ee"],"shared":[11520258240,"419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4"]},"startupFree":4000000000,"minimumRam":8000000000,"fullOffload":28000000000,"allLayers":99}""")
ROOT = Path.home() / "Qwen4Helper"
OS = platform.system()
UNKNOWN = "unknown"
BLOCK = "This computer is managed by someone else, so ask them."
POWER = "Plug in the charger and run the line again."
COST = "Use home Wi-Fi or a cable, not a phone hotspot."
GB = 10**9
LOOP = socket.inet_ntoa(bytes([127, 0, 0, 1]))


def command(*args):
    try:
        return subprocess.check_output(args, stderr=subprocess.DEVNULL, timeout=5,
                                       text=True, errors="replace").strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def windows(script):
    return command("powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script)


def read(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return ""


def number(value):
    return int(value) if str(value).isdigit() else UNKNOWN


def power():
    if OS == "Windows":
        status = ctypes.create_string_buffer(12)
        if ctypes.windll.kernel32.GetSystemPowerStatus(status):
            return {0:"battery", 1:"ac"}.get(status.raw[0], UNKNOWN)
    elif OS == "Darwin":
        line = command("pmset", "-g", "batt")
        if "AC Power" in line:
            return "ac"
        if "Battery Power" in line:
            return "battery"
    else:
        supplies = list(Path("/sys/class/power_supply").glob("*"))
        if any(read(s/"status") == "Discharging" for s in supplies):
            return "battery"
        if any(read(s/"online") == "1" or read(s/"status") == "Charging" for s in supplies):
            return "ac"
        if any(read(s/"type") == "Battery" for s in supplies):
            return UNKNOWN
        if read("/sys/class/dmi/id/chassis_type") in ("3","4","5","6","7","15","16","17"):
            return "desktop"
    return UNKNOWN


def probe():
    arch = {"amd64":"x64","x86_64":"x64","aarch64":"arm64","arm64":"arm64"}.get(
        platform.machine().lower(), UNKNOWN)
    p = dict(os=OS, version=platform.release(), arch=arch, power=power(),
             disk=shutil.disk_usage(ROOT).free, cpu=UNKNOWN, cores=UNKNOWN,
             ram=UNKNOWN, free=UNKNOWN, managed=UNKNOWN, metered=UNKNOWN, gpus=[])
    flags = ""
    if OS == "Windows":
        data = windows(r"""
$c = @(Get-CimInstance Win32_Processor)
$o = Get-CimInstance Win32_OperatingSystem
$m = (Get-CimInstance Win32_ComputerSystem).PartOfDomain
$cost = 'unknown'
try {
  $n = [Windows.Networking.Connectivity.NetworkInformation,Windows.Networking.Connectivity,ContentType=WindowsRuntime]::GetInternetConnectionProfile()
  $v = $n.GetConnectionCost()
  if ($v.NetworkCostType -ne 'Unknown') { $cost = ($v.NetworkCostType -ne 'Unrestricted' -or $v.Roaming -or $v.OverDataLimit) }
} catch {}
@{cpu=$c[0].Name; cores=($c | Measure-Object NumberOfCores -Sum).Sum
version=$o.Caption; ram=1024L*$o.TotalVisibleMemorySize; free=1024L*$o.FreePhysicalMemory
managed=($m -or (Test-Path 'HKLM:\SOFTWARE\Microsoft\Provisioning\OMADM\Accounts\*'))
metered=$cost; gpus=@(Get-CimInstance Win32_VideoController | ForEach-Object {
  @{vendor=$_.AdapterCompatibility; name=$_.Name; driver=$_.DriverVersion; vram=$_.AdapterRAM}
})} | ConvertTo-Json -Compress -Depth 4
""")
        p.update({k:v for k,v in json.loads(data or "{}").items() if v is not None})
        if p.get("version"):
            p["version"] = p["version"].removeprefix("Microsoft ")
        flags = " ".join(k for k,v in [("avx2",40),("avx512",41),("neon",19)]
                         if ctypes.windll.kernel32.IsProcessorFeaturePresent(v))
    elif OS == "Darwin":
        def sysctl(key):
            return command("sysctl","-n",key)
        vm = command("vm_stat")
        pages = re.search(r"page size of (\d+)", vm)
        free = re.search(r"Pages free:\s+(\d+)",vm)
        p.update(version=platform.mac_ver()[0], cpu=sysctl("machdep.cpu.brand_string"),
                 cores=number(sysctl("hw.physicalcpu")),ram=number(sysctl("hw.memsize")))
        if pages and free:
            available = re.findall(r"Pages (?:free|inactive|speculative):\s+(\d+)",vm)
            p["free"] = int(pages[1])*sum(map(int,available))
        flags = sysctl("machdep.cpu.leaf7_features") + (" neon" if sysctl("hw.optional.neon")=="1" else "")
        enrollment = command("profiles","status","-type","enrollment")
        # Local interface flags only. Never run a network speed test.
        route = re.search(r"interface: (\w+)",command("route","-n","get","default"))
        if route and "CONSTRAINED" in command("ifconfig",route[1]).upper():
            p["metered"] = True
        if enrollment:
            p["managed"] = "Yes" in enrollment or "profileIdentifier" in command("profiles","list")
        for g in json.loads(command("system_profiler","SPDisplaysDataType","-json") or "{}").get("SPDisplaysDataType",[]):
            unified = arch=="arm64"
            p["gpus"].append(dict(name=g.get("_name"),vendor=g.get("spdisplays_vendor",UNKNOWN),
                driver=p["version"],metal=g.get("spdisplays_metal",UNKNOWN),
                vram=p["ram"] if unified else g.get("spdisplays_vram",UNKNOWN), unified=unified))
    elif OS == "Linux":
        flags = read("/proc/cpuinfo").lower()
        brand = re.search(r"model name\s*:\s*(.+)", flags)
        pairs = {s for s in command("lscpu","-p=SOCKET,CORE").splitlines() if re.fullmatch(r"\d+,\d+",s)}
        mem = dict(re.findall(r"(\w+):\s+(\d+)",read("/proc/meminfo")))
        chrome = Path("/dev/.cros_milestone").exists() or Path("/opt/google/cros-containers").exists()
        p.update(cpu=brand[1] if brand else UNKNOWN, cores=len(pairs) or UNKNOWN,
                 ram=int(mem.get("MemTotal",0))*1024, free=int(mem.get("MemAvailable",0))*1024,
                 managed=True if chrome else UNKNOWN, chrome=chrome)
        cost = command("nmcli","-g","GENERAL.METERED","device","show").lower().splitlines()
        if any(x.startswith("yes") for x in cost):
            p["metered"] = True
        elif "no" in cost:
            p["metered"] = False
        for card in Path("/sys/class/drm").glob("card[0-9]*"):
            if "-" in card.name:
                continue
            d = card/"device"
            vendor = read(d/"vendor")
            driver = (d/"driver").resolve().name if (d/"driver").exists() else UNKNOWN
            p["gpus"].append(dict(vendor={"0x8086":"Intel","0x1002":"AMD","0x10de":"NVIDIA"}.get(vendor,UNKNOWN),
                name=read(d/"device"),driver=driver,vram=number(read(d/"mem_info_vram_total"))))
    p["flags"] = {f:(any(x in flags.lower() for x in alternatives) if flags else UNKNOWN)
                  for f,alternatives in {"avx2":["avx2"],"avx512":["avx512"],"neon":["neon","asimd"]}.items()}
    smi = command("nvidia-smi","--query-gpu=name,memory.total,driver_version","--format=csv,noheader,nounits")
    cards = []
    for row in smi.splitlines():
        name, size, driver = row.split(", ")
        if size.isdigit():
            cards.append(dict(name=name,vendor="NVIDIA",driver=driver,vram=int(size)*2**20))
    if cards:
        p["gpus"] = [g for g in p["gpus"] if "nvidia" not in str(g["vendor"]).lower()] + cards
    if OS in ("Windows","Linux"):
        summary = command("vulkaninfo","--summary")
        devices = re.findall(r"deviceName\s*=\s*([^\n]+)", summary)
        p["vulkan"] = len(devices)==1 if summary else UNKNOWN
        if not p["gpus"]:
            for name in devices:
                vendor = next((v for v in ("Intel","AMD","NVIDIA") if v.lower() in name.lower()),UNKNOWN)
                p["gpus"].append(dict(name=name,vendor=vendor,driver=UNKNOWN,vram=UNKNOWN))
    return p


def plan(p):
    t = TABLE
    if p.get("managed") is True or p.get("chrome"):
        return dict(stop=BLOCK)
    if p.get("power")==UNKNOWN or "power" not in p:
        return dict(stop="Power unknown. Connect the charger and check power settings.")
    if p.get("power") not in ("ac","desktop"):
        return dict(stop=POWER)
    if p.get("metered") is True:
        return dict(stop=COST)
    build = p.get("os","")+"-"+p.get("arch","")
    if build not in t["builds"]:
        return dict(stop="Qwen4 cannot run on this system. Send a photo.")
    if any(not isinstance(p.get(k), (float,int)) or p[k]<=0 for k in ("cores","ram","disk","free")):
        return dict(stop="Memory, cores or space unknown. Ask an adult to check.")
    if p["cores"]<2 or p["ram"]<t["minimumRam"]:
        return dict(stop="Qwen4 needs at least two cores and 8 GB of memory here.")
    budget = int(p["ram"]//2)
    if p["free"]<min(budget,t["startupFree"]):
        return dict(stop="Close other apps to free some memory. Then try again.")
    gpus = p.get("gpus",[])
    layers = 0
    # Only attempt full offload with room for the whole file plus scratch.
    if len(gpus)==1 and p.get("vulkan") is True and build+"-vulkan" in t["builds"]:
        vram = gpus[0].get("vram")
        if isinstance(vram,int) and vram//2 >= t["fullOffload"]:
            layers = t["allLayers"]
            build += "-vulkan"
    cached = p.get("cached",{})
    reserve = 0 if build in p.get("installedBuilds",[]) else t["archive"]
    for q in ("UD-IQ2_XXS","UD-IQ1_S"):
        size = sum(t["shards"][k][0]-cached.get(k,0) for k in (q,"shared"))
        shortage = size+t["reserve"]+reserve-p["disk"]
        if shortage<=0:
            return dict(build=build,asset=t["builds"][build][0],quant=q,download=size,
                        gpu=p.get("vulkan",UNKNOWN),flags=p.get("flags",UNKNOWN),
                        threads=int(p["cores"]//2),layers=layers,budget=budget,context=t["context"],
                        metered=p.get("metered",UNKNOWN), managed=p.get("managed",UNKNOWN))
    return dict(stop=f"Free {math.ceil(shortage/GB)} GB more space. Then try again.")


def save(path,data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,indent=2), encoding="utf8")
    tmp.replace(path)


def ask(prompt,options=None):
    with open("CONIN$" if OS=="Windows" else "/dev/tty", encoding="utf8") as tty:
        while True:
            print(prompt, flush=True)
            line = tty.readline()
            if not line:
                raise SystemExit
            answer = line.strip()
            if options is None or answer in options:
                return answer


def yes(prompt):
    return ask(prompt+" Y or N",("y","Y","n","N")).lower()=="y"


def check_power():
    if power() not in ("ac","desktop"):
        raise RuntimeError(POWER)


def fetch(url,path,digest,size=None):
    def valid(file):
        if not file.exists() or (size and file.stat().st_size!=size):
            return False
        with file.open("rb") as stream:
            return hashlib.file_digest(stream,"sha256").hexdigest()==digest
    if valid(path):
        return
    part = Path(str(path)+".part")
    if path.exists():
        path.unlink()
    if not valid(part):
        if part.exists() and (not size or part.stat().st_size>=size):
            part.unlink()
        check_power()
        if size and shutil.disk_usage(ROOT).free < TABLE["reserve"]+size-(part.stat().st_size if part.exists() else 0):
            raise RuntimeError("More space is needed. Run the line again.")
        result = subprocess.run(["curl.exe" if OS=="Windows" else "curl","-q","-fLs",
            "--proto","=https","--retry","2","-C","-","-o",str(part),url])
        if result.returncode:
            if result.returncode in (23,60,77):
                raise RuntimeError(BLOCK)
            raise RuntimeError("Download stopped. Check Wi-Fi and run the line again.")
        if not valid(part):
            part.unlink(missing_ok=True)
            raise RuntimeError("The file failed its safety check. Run the line again.")
    part.replace(path)


def model(q,i):
    return ROOT/f"Qwen4-35B-A3B-{q}-{i:05}-of-00002.gguf"


def cache():
    found = {}
    for q in ("UD-IQ2_XXS","UD-IQ1_S"):
        for i,key in enumerate((q,"shared"),1):
            path = model(q,i)
            for file in (path,Path(str(path)+".part")):
                if file.exists():
                    found[key] = max(found.get(key,0),min(file.stat().st_size,TABLE["shards"][key][0]))
    return found


def install(a):
    build,asset = a["build"],a["asset"]
    archive = ROOT/asset
    print("Getting the helper. Keep this window open.")
    fetch("https://github.com/ggml-org/llama.cpp/releases/download/b13016/"+asset,
          archive,TABLE["builds"][build][1])
    folder = ROOT/build
    if OS=="Windows":
        with zipfile.ZipFile(archive) as f:
            f.extractall(folder)
    else:
        with tarfile.open(archive) as f:
            f.extractall(folder,filter="data")
    q = a["quant"]
    for i,key in enumerate((q,"shared"),1):
        print(f"Checking Qwen4 part {i} of 2. This can take a while.",flush=True)
        path = model(q,i)
        size,digest = TABLE["shards"][key]
        if i==2:
            other = model("UD-IQ1_S" if q=="UD-IQ2_XXS" else "UD-IQ2_XXS",2)
            for suffix in ("",".part"):
                src,dst = Path(str(other)+suffix),Path(str(path)+suffix)
                if src.exists() and not dst.exists():
                    os.link(src,dst)
        fetch("https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/resolve/"+
              TABLE["revision"]+"/"+q+"/"+path.name,path,digest,size)


def port():
    with socket.socket() as sock:
        sock.bind((LOOP,0))
        return sock.getsockname()[1]


def request(n,path,data=None):
    conn = http.client.HTTPConnection(LOOP,n,timeout=1800)
    try:
        conn.request("GET" if data is None else "POST",path,
                     None if data is None else json.dumps(data),{"Content-Type":"application/json"})
        response = conn.getresponse()
        if response.status!=200:
            raise OSError
        return json.load(response)
    finally:
        conn.close()


def peak(proc):
    if OS=="Linux":
        match = re.search(r"VmHWM:\s+(\d+)",read(f"/proc/{proc.pid}/status"))
        return int(match[1])*1024 if match else 0
    if OS=="Darwin":
        return int(command("ps","-o","rss=","-p",str(proc.pid)) or 0)*1024
    counters = (ctypes.c_size_t*12)()
    if ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(int(proc._handle)),
                                               counters,ctypes.sizeof(counters)):
        return counters[1]
    return 0


def launch(a):
    exe = next((ROOT/a["build"]).rglob("llama-server.exe" if OS=="Windows" else "llama-server"),None)
    if exe is None:
        raise RuntimeError(BLOCK)
    n = port()
    args = [str(exe),"-m",str(model(a["quant"],1)),"-t",str(a["threads"]),
            "-ngl",str(a["layers"]),"-b","128","-ub","128","--load-mode","mmap",
            "--lazy-mode","on","--no-warmup","--fit","off","-c",str(a["context"]),
            "-np","1","--host",LOOP,"--port",str(n),"--offline"]
    if not a["layers"]:
        args += ["--device","none"]
    env = os.environ.copy()
    env["LD_LIBRARY_PATH"] = str(exe.parent)
    if OS=="Windows":
        # The kernel closes the job when the launching console disappears.
        api = ctypes.WinDLL("kernel32",use_last_error=True)
        api.CreateJobObjectW.restype = ctypes.c_void_p
        job = ctypes.c_void_p(api.CreateJobObjectW(None,None))
        limits = ctypes.create_string_buffer(144)
        ctypes.c_uint32.from_buffer(limits,16).value = 0x2000
        if not job or not api.SetInformationJobObject(job,9,limits,len(limits)):
            raise PermissionError
    proc = subprocess.Popen(args,cwd=exe.parent,env=env,stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,stdin=subprocess.DEVNULL)
    if OS=="Windows" and not api.AssignProcessToJobObject(job,ctypes.c_void_p(int(proc._handle))):
        stop(proc)
        raise PermissionError
    return proc,n


def stop(proc):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


def ready(proc,n):
    for _ in range(600):
        if proc.poll() is not None:
            if proc.returncode in (126,5,225,226,577,1260):
                raise RuntimeError(BLOCK)
            raise RuntimeError("Qwen4 could not start. Ask an adult to check this computer.")
        try:
            request(n,"/health")
            return
        except OSError:
            time.sleep(.5)
    raise RuntimeError("Qwen4 took too long to start. Send a photo.")


def coding(proc,n):
    ready(proc,n)
    prompt = ("Review this Python function and write unit tests for empty and repeated values.\n"
              "def unique_in_order(items):\n    return list(dict.fromkeys(items))\n\n")
    count = TABLE["context"]-TABLE["generated"]
    tokens = request(n,"/tokenize",{"content":prompt*count,"add_special":True})["tokens"][:count]
    if len(tokens)!=count:
        raise ValueError
    timings = request(n,"/completion",dict(prompt=tokens,n_predict=TABLE["generated"],
                   ignore_eos=True,cache_prompt=False,temperature=0))["timings"]
    return timings, exam(proc,n)


EXAM_TASKS = json.loads(r"""[{"name": "is_prime", "prompt": "Write a Python function is_prime(n) that returns True if n is a prime number, else False.", "tests": [[[2], true], [[4], false], [[17], true], [[1], false], [[0], false], [[29], true]]}, {"name": "unique_in_order", "prompt": "Write a Python function unique_in_order(items) that returns the items with duplicates removed, keeping the first occurrence of each.", "tests": [[[[1, 1, 2, 1, 3]], [1, 2, 3]], [[[]], []], [[["a", "a", "b"]], ["a", "b"]]]}, {"name": "count_words", "prompt": "Write a Python function count_words(text) that returns a dict counting how often each word appears in text. Words are separated by spaces.", "tests": [[["the cat the"], {"the": 2, "cat": 1}], [[""], {}], [["one"], {"one": 1}]]}, {"name": "fizzbuzz", "prompt": "Write a Python function fizzbuzz(n) that returns a list for the numbers 1 to n: 'Fizz' for multiples of 3, 'Buzz' for multiples of 5, 'FizzBuzz' for both, else the number itself.", "tests": [[[5], [1, 2, "Fizz", 4, "Buzz"]], [[15], [1, 2, "Fizz", 4, "Buzz", "Fizz", 7, 8, "Fizz", "Buzz", 11, "Fizz", 13, 14, "FizzBuzz"]]]}, {"name": "safe_divide", "prompt": "Write a Python function safe_divide(a, b) that returns a divided by b, or None when b is 0.", "tests": [[[10, 2], 5.0], [[1, 0], null], [[7, 2], 3.5]]}]""")


def exam_code(answer):
    """The Python code out of the model's answer (a fenced block, or the bare text)."""
    match = re.search(r"```(?:python)?\n(.*?)```", answer or "", re.S)
    body = match.group(1) if match else (answer or "")
    return body if "def " in body else None


def exam_check(task, code):
    """Run one exam task's tests against the model's code, in a fresh Python."""
    harness = ["import json, sys", code or "", "",
               "task = json.loads(sys.argv[1])", "ok = True",
               "for args, expected in task['tests']:",
               "    try:",
               "        ok = ok and " + task["name"] + "(*args) == expected",
               "    except Exception:",
               "        ok = False",
               "print('EXAM-OK' if ok else 'EXAM-NO')"]
    try:
        proc = subprocess.run([sys.executable, "-c", "\n".join(harness), json.dumps(task)],
                              capture_output=True, text=True, timeout=30,
                              stdin=subprocess.DEVNULL)
        return proc.returncode == 0 and "EXAM-OK" in proc.stdout
    except Exception:
        return False


def exam(proc, n):
    """The coding exam: Qwen writes each function, and its answers are run against tests."""
    passed = 0
    for task in EXAM_TASKS:
        prompt = (task["prompt"] + "\nWrite only the Python function, in a code block. "
                  "No examples, no tests of your own.")
        try:
            answer = request(n, "/completion", dict(
                prompt=prompt, n_predict=400, temperature=0, cache_prompt=False))["content"]
        except Exception:
            answer = ""
        if exam_check(task, exam_code(answer)):
            passed += 1
    return passed, len(EXAM_TASKS)


def benchmark(a,row):
    from concurrent.futures import ThreadPoolExecutor
    check_power()
    proc,n = launch(a)
    row["peak"] = 0
    try:
        with ThreadPoolExecutor(1) as pool:
            task = pool.submit(coding,proc,n)
            try:
                while True:
                    check_power()
                    row["peak"] = max(row["peak"],peak(proc))
                    if row["peak"]>a["budget"]:
                        raise RuntimeError("Qwen4 used more than half the memory.")
                    if task.done():
                        break
                    time.sleep(.25)
                t = task.result()
            finally:
                stop(proc)
    finally:
        stop(proc)
    if OS=="Darwin":
        import resource
        # Darwin reports bytes. Include the high-water mark after reaping.
        row["peak"] = max(row["peak"],resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
        if row["peak"]>a["budget"]:
            raise RuntimeError("Qwen4 used more than half the memory.")
    t, (exam_passed, exam_total) = t
    row["timings"] = t
    if (not row["peak"] or t["prompt_n"]!=4032 or t["predicted_n"]!=64 or
        not all(math.isfinite(t[k]) and t[k]>0 for k in ("prompt_per_second","predicted_per_second"))):
        raise RuntimeError("The test did not finish. Send a photo.")
    speed = t["predicted_per_second"]
    row["speed"] = ("fast enough to use" if speed>=TABLE["fast"] else
                    "slow but works" if speed>=TABLE["slow"] else "too slow")
    row["fits"] = True  # finishing at all means the memory budget held (it stops the run if not)
    row["exam"] = "%d of %d" % (exam_passed, exam_total)
    row["pass"] = exam_passed == exam_total


PROFILES = ROOT/"profiles.json"


def profiles():
    previous = json.loads(read(PROFILES) or "{}")
    if previous and not yes("Change kids?"):
        return previous
    total = int(ask("How many kids use this computer? 1 or 2",("1","2")))
    result = {}
    order = list(previous) + [k for k in ("1","2") if k not in previous]
    for i in range(1,total+1):
        key = order[i-1]
        if total==1 and len(previous)==2:
            key = ask("Which kid stays? 1 or 2",("1","2"))
        old = previous.get(key,{})
        name = old.get("name",f"Kid {key}")
        new = ask(f"Kid {key}. Type a nickname or press Enter to keep {name}.")
        band = ask("Type the age group. 6-8, 9-12 or 13-17",("6-8","9-12","13-17"))
        minutes = int(ask("How many minutes each day? Type 1 to 1440.",map_minutes))
        start = int(ask("Quiet time starts at what hour? Type 0 to 23.",hours))
        end = int(ask("Quiet time ends at what hour? Use the same hour for no quiet time.",hours))
        kinds = ask("Type coding, planning or both.",("coding","planning","both"))
        result[key] = dict(name=new[:24] or name,band=band,minutes=minutes,quiet=[start,end],
                           tasks=["coding","planning"] if kinds=="both" else [kinds])
        (ROOT/("kid"+key)).mkdir(exist_ok=True)
    for key in previous.keys()-result.keys():
        if key in ("1","2"):
            if not yes(f"Erase Kid {key}'s chats and progress forever?"):
                raise SystemExit
            shutil.rmtree(ROOT/("kid"+key))
    save(PROFILES,result)
    return result


hours = {str(i) for i in range(24)}
map_minutes = {str(i) for i in range(1,1441)}


def quiet(limits,hour):
    start,end = limits["quiet"]
    return start<=hour<end if start<=end else hour>=start or hour<end


def desktop():
    if OS=="Windows":
        directory = windows("[Environment]::GetFolderPath('DesktopDirectory')")
        if not directory:
            raise RuntimeError("Desktop unknown. Ask an adult to check the desktop.")
        return Path(directory)
    return Path(command("xdg-user-dir","DESKTOP") or Path.home()/"Desktop")


def shortcuts(kids):
    import shlex
    desk = desktop()
    desk.mkdir(exist_ok=True)
    ext = {"Windows":".lnk","Linux":".desktop","Darwin":".command"}[OS]
    for key in ("1","2"):
        link = desk/("Qwen4 Helper - Kid "+key+ext)
        if key not in kids:
            link.unlink(missing_ok=True)
            continue
        args = [sys.executable,str(ROOT/"helper.py"),"start",key]
        if OS=="Windows":
            def quote(s):
                return "'"+str(s).replace("'","''")+"'"
            if windows(f"""
$s=(New-Object -ComObject WScript.Shell).CreateShortcut({quote(link)})
$s.TargetPath={quote(sys.executable)}
$s.Arguments={quote(subprocess.list2cmdline(args[1:]))}
$s.Save()
'OK'""")!="OK":
                raise RuntimeError(BLOCK)
        elif OS=="Darwin":
            link.write_text("#!/bin/sh\nexec "+shlex.join(args)+"\n")
        else:
            def escape(arg):
                return '"'+re.sub(r'(["`$\\])',r'\\\1',arg).replace("%","%%").replace("\\","\\\\")+'"'
            link.write_text(f"[Desktop Entry]\nType=Application\nTerminal=true\nName={link.stem}\nExec="+
                            " ".join(map(escape,args))+"\n")
        link.chmod(0o700)


class Page(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def allowed(self):
        return (self.headers.get("Host")==self.server.origin.split("//")[1] and
                self.headers.get("Origin",self.server.origin)==self.server.origin)

    def do_GET(self):
        if not self.allowed():
            return self.send_error(403)
        if self.path.split("?")[0] not in ("/","/props","/models","/v1/models","/health","/favicon.ico") and not self.path.startswith("/assets/"):
            return self.send_error(404)
        self.forward(None)

    def reply(self,status,mime,data):
        self.send_response(status)
        self.send_header("Content-Type",mime)
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if not self.allowed() or self.headers.get_content_type()!="application/json":
            return self.send_error(403)
        length = int(self.headers.get("Content-Length",0))
        if not 0<length<2**20:
            return self.send_error(400)
        data = json.loads(self.rfile.read(length))
        if self.path in ("/v1/chat/completions","/chat/completions"):
            kid = self.server.kid
            line = (f"Audience: kid, ages {kid['band']}\nHelp only with {', '.join(kid['tasks'])}. "
                    "Use short, plain sentences. Ask what to do next.")
            messages = [m for m in data["messages"] if m.get("role") in ("user","assistant")]
            save(self.server.folder/"chat.json",messages)
            data = dict(messages=[dict(role="system",content=line)]+messages,
                        stream=bool(data.get("stream")),max_tokens=512)
            self.server.last = time.monotonic()
        elif self.path!="/tokenize":
            return self.send_error(403)
        self.forward(json.dumps(data))

    def forward(self,body):
        conn = http.client.HTTPConnection(LOOP,self.server.backend,timeout=1800)
        try:
            conn.request(self.command,self.path,body,{"Content-Type":"application/json"})
            response = conn.getresponse()
            mime = response.getheader("Content-Type","text/plain")
            if "event-stream" in mime:
                self.send_response(response.status)
                self.send_header("Content-Type",mime)
                self.end_headers()
                while chunk := response.read1(8192):
                    self.wfile.write(chunk)
            else:
                data = response.read()
                if response.getheader("Content-Encoding")=="gzip":
                    data = gzip.decompress(data)
                self.reply(response.status,mime,data)
        finally:
            conn.close()


def browser():
    candidates = ["chromium","chromium-browser","google-chrome","microsoft-edge"]
    if OS=="Windows":
        for root in ("ProgramFiles(x86)","ProgramFiles","LOCALAPPDATA"):
            if root in os.environ:
                for path in ("Microsoft/Edge/Application/msedge.exe","Google/Chrome/Application/chrome.exe"):
                    candidates.append(str(Path(os.environ[root])/path))
    if OS=="Darwin":
        for name in ("Google Chrome","Chromium","Microsoft Edge"):
            candidates.append(f"/Applications/{name}.app/Contents/MacOS/{name}")
    for name in candidates:
        found = shutil.which(name)
        if found:
            return found
    raise RuntimeError("Ask an adult for Chrome, Edge or Chromium. Then run the line again.")


def open_page(folder,origin):
    # Keep the built-in UI's IndexedDB, history and settings inside this kid's folder.
    return subprocess.Popen([browser(),"--user-data-dir="+str(folder/"browser"),
        "--no-first-run","--disable-sync","--disable-background-mode","--disable-background-networking",
        "--disable-breakpad","--app="+origin],
        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,stdin=subprocess.DEVNULL)


def serve(proc,n,key,kids,control):
    folder = ROOT/("kid"+key)
    kid = kids[key]
    path = folder/"progress.json"
    progress = json.loads(read(path) or "{}")
    day = time.strftime("%Y-%m-%d")
    used = progress.get("seconds",0) if progress.get("day")==day else 0
    began = time.monotonic()
    with http.server.ThreadingHTTPServer((LOOP,49371+int(key)),Page) as page:
        page.kid,page.folder,page.backend = kid,folder,n
        page.origin = f"http://{LOOP}:{page.server_port}"
        page.last = began
        worker = threading.Thread(target=page.serve_forever,daemon=True)
        try:
            opened = None
            while proc.poll() is None:
                now = time.monotonic()
                if time.strftime("%Y-%m-%d")!=day:
                    day,began,used = time.strftime("%Y-%m-%d"),now,0
                elapsed = used+now-began
                save(path,dict(day=day,seconds=elapsed))
                if quiet(kid,time.localtime().tm_hour) or elapsed>=kid["minutes"]*60:
                    print("Time for a break. Try again later.")
                    return
                if now-page.last>=1800:
                    return
                if not opened:
                    worker.start()
                    print("Keep this window open. Press Ctrl+C here to finish.",flush=True)
                    opened = open_page(folder,page.origin)
                if opened.poll() is not None:
                    return
                try:
                    conn,_ = control.accept()
                except socket.timeout:
                    continue
                with conn:
                    conn.settimeout(2)
                    choice = conn.recv(4).decode()
                    if choice in kids:
                        conn.sendall(b"ok")
                        return choice
        finally:
            if opened is not None:
                stop(opened)
            if worker.is_alive():
                page.shutdown()


def start(key):
    kids = json.loads(read(PROFILES))
    a = json.loads(read(ROOT/"installed.json"))
    with socket.socket() as control:
        try:
            control.bind((LOOP,49371))
        except OSError:
            with socket.create_connection((LOOP,49371),3) as conn:
                conn.sendall(key.encode())
                if conn.recv(2)!=b"ok":
                    raise OSError
            return
        control.listen()
        control.settimeout(1)
        proc,n = launch(a)
        try:
            ready(proc,n)
            while key in kids:
                key = serve(proc,n,key,kids,control)
        finally:
            stop(proc)


def report(p,row):
    a = row.get("plan",{})
    speed = row.get("timings",{}).get("predicted_per_second")
    lines = ["QWEN4 HELPER",f"{p['os']} {p['version']} | {p['cores']} cores",
             f"{round(p['ram']/GB,1) if isinstance(p['ram'],int) else UNKNOWN} GB memory",
             "Qwen4-35B-A3B "+a.get("quant",""),
             f"{speed:.2f} tokens/s | {row['speed']}" if row.get("speed") else "Speed unknown",
             "Memory: fits in half the computer" if row.get("fits") else "Memory: not measured",
             ("Coding exam: %s - Qwen can code" % row["exam"]) if row.get("exam") else "Coding exam: not run",
             "PASS - Qwen can code" if row.get("pass") else "FAIL",
             row.get("reason","Open your shortcut to start."),"Send a photo of this screen."]
    summary = "\n".join(lines)
    save(ROOT/"results.json",row)
    (ROOT/"summary.txt").write_text(summary,encoding="utf8")
    print("\n"+summary+"\n")
    try:
        import tkinter as tk
        window = tk.Tk()
        window.title("Qwen4 Helper")
        tk.Label(window,text=summary,font=("Helvetica",20),padx=16,pady=16).pack()
        tk.Button(window,text="Done. Return to the window.",command=window.destroy).pack()
        window.mainloop()
    except Exception:
        pass
    if yes("Open a public GitHub report to review? You can skip this."):
        url = "https://github.com/someonee12345678-hue/Opencode-/issues/new?"
        webbrowser.open(url+urllib.parse.urlencode(dict(title="Qwen4 computer test",body=summary)))


def main():
    ROOT.mkdir(mode=0o700,exist_ok=True)
    print("Checking this computer. Please wait.")
    p = probe()
    p["cached"] = cache()
    p["installedBuilds"] = [build for build,(file,_) in TABLE["builds"].items()
                            if (ROOT/file).is_file() and (ROOT/build).is_dir()]
    save(ROOT/"probe.json",p)
    a = plan(p)
    row = {"plan":a,"pass":False}
    if "stop" in a:
        print(a["stop"])
        save(ROOT/"results.json",row)
        (ROOT/"summary.txt").write_text(a["stop"])
        return
    print(f"{OS} {p['version']}, {p['ram']/GB:.1f} GB memory, {p['cores']} cores, {p['disk']/GB:.1f} GB free.")
    print(f"Qwen4 needs {a['download']/GB:.1f} GB plus the helper. Keep the charger plugged in.")
    if p["metered"]==UNKNOWN:
        print("Network cost unknown. Only continue on unlimited home internet.")
    if p["managed"]==UNKNOWN and not yes("Management unknown. Is this your family computer?"):
        return
    if p["metered"]==UNKNOWN and not yes("Can you confirm unlimited internet?"):
        return
    if not yes("Start?"):
        return
    if not shutil.which("curl.exe" if OS=="Windows" else "curl"):
        print("Ask an adult for curl. Then run the line again.")
        return
    if PROFILES.exists():
        with socket.socket() as check:
            try:
                check.bind((LOOP,49371))
            except OSError:
                print("Close the helper first. Then run the line again.")
                return
    browser()
    before = read(PROFILES)
    kids = profiles()
    (ROOT/"helper.py").write_text(SOURCE,encoding="utf8")
    installed = ROOT/"installed.json"
    if before and before!=read(PROFILES) and installed.exists():
        current = json.loads(read(installed))
        if all(model(current["quant"],i).exists() for i in (1,2)):
            shortcuts(kids)
            print("Kids updated. Open your shortcut to start.")
            return
    try:
        install(a)
        print("Testing Qwen4. Keep this window open.")
        benchmark(a,row)
        save(ROOT/"installed.json",a)
        shortcuts(kids)
    except PermissionError:
        row.update(reason=BLOCK,**{"pass":False})
    except RuntimeError as exc:
        row.update(reason=str(exc),**{"pass":False})
    except (OSError,ValueError,KeyError,TypeError,http.client.HTTPException):
        row.update(reason="The test stopped. Ask an adult to check this computer.",**{"pass":False})
    report(p,row)


def interrupted(*_):
    raise KeyboardInterrupt


if __name__=="__main__":
    if OS!="Windows":
        signal.signal(signal.SIGHUP,interrupted)
        signal.signal(signal.SIGTERM,interrupted)
    try:
        if sys.argv[1:2]==["plan"]:
            print(json.dumps(plan(json.loads(read(sys.argv[2])))))
        elif sys.argv[1:2]==["start"]:
            start(sys.argv[2])
        else:
            main()
    except (KeyboardInterrupt,EOFError):
        print("Stopped. You can close this window.")
    except PermissionError:
        print(BLOCK)
    except RuntimeError as error:
        print(error)
    except Exception:
        print("Could not finish. Ask an adult to check this computer.")
PYTHON
