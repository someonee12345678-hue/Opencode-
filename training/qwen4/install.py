"""Unsloth Kaggle Qwen4 GGUF notebook Installation cell, in a separate process."""
from importlib.metadata import version
import subprocess
import sys


def install(*packages):
    subprocess.run(["uv", "pip", "install", "-qqq", *packages], check=True)


subprocess.run([sys.executable, "-m", "pip", "install", "--upgrade", "-qqq", "uv"], check=True)
try:
    import numpy
    import PIL
    base = [f"numpy=={numpy.__version__}", f"pillow=={PIL.__version__}"]
except Exception:
    base = ["numpy", "pillow"]
try:
    import torch
    import torchvision
    torch_packages = [f"torch=={torch.__version__.split('+')[0]}",
                      f"torchvision=={torchvision.__version__.split('+')[0]}"]
except Exception:
    torch_packages = ["torch", "torchvision"]
install(*base, *torch_packages, "bitsandbytes", "xformers", "unsloth")
install("triton", "huggingface_hub>=0.34.0", "datasets>=4.7.0,<5.0.0")
release = tuple(map(int, version("torch").split("+")[0].split(".")[:2]))
install("--no-deps", "--upgrade", "torchao>=0.16.0" + (",<0.18.0" if release < (2, 10) else ""))
install("transformers==5.18.0")
install("--no-deps", "trl==1.15.0")
install("--no-deps", "--upgrade", "unsloth>=2026.12.4",
        "unsloth_zoo @ git+https://github.com/unslothai/unsloth-zoo")
install("gguf>=0.17.0")
