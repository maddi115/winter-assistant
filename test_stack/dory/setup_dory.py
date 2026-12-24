#!/usr/bin/env python
"""Gets Dory ready. Safe to run again: finished steps are skipped.

  python test_stack/dory/setup_dory.py

What it does, all inside ~/dory-test:
  1. checks your PC has what it needs
  2. downloads the source code NVIDIA's model page points to, at the exact commit it names
  3. builds it for your GPU
  4. downloads NVIDIA's own model file (about 8 GB) and shrinks it so it fits your card
Winter, Ollama and your models aren't touched. This script never uses sudo itself.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from test_stack.dory import BRANCH, COMMIT, HF_FILE, HF_REPO, HOME, MARK, MODEL, REPO, SERVER, SOURCE
from test_stack.progress import Bar

STAGES = ["check", "code", "build", "model", "shrink"]
LOG = HOME / "setup.log"


def stop(why, fix=""):
    raise SystemExit(f"\n🛑 {why}" + (f"\n   {fix}" if fix else ""))


def run(cmd, cwd=None, env=None):
    """Run quietly. If it fails, show the last lines and say which step it was."""
    with open(LOG, "a") as log:
        log.write(f"\n$ {' '.join(map(str, cmd))}\n")
        log.flush()
        code = subprocess.run([str(c) for c in cmd], cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT).returncode
    if code:
        tail = "\n   ".join(LOG.read_text(errors="replace").splitlines()[-12:])
        stop(f"This step failed: {Path(str(cmd[0])).name} {cmd[1] if len(cmd) > 1 else ''}",
             f"Paste this to Claude:\n   {tail}\n   (all of it is in {LOG})")


def find_nvcc():
    for p in [shutil.which("nvcc"), "/usr/local/cuda/bin/nvcc", "/usr/lib/cuda/bin/nvcc"]:
        if p and Path(p).exists():
            return str(p)
    return None


def gpu():
    """('NVIDIA GeForce RTX 3050', '86') - the name, and the chip version the build needs."""
    smi = shutil.which("nvidia-smi") or "/usr/lib/wsl/lib/nvidia-smi"
    try:
        out = subprocess.run([smi, "--query-gpu=name,compute_cap", "--format=csv,noheader"], capture_output=True, text=True,
                             timeout=20).stdout.strip().splitlines()[0]
        name, cap = (x.strip() for x in out.rsplit(",", 1))
        return name, cap.replace(".", "")
    except Exception:
        return None, None


def check():
    missing = [x for x in ("git", "g++") if not shutil.which(x)]
    if missing:
        stop(f"Missing: {', '.join(missing)}", "Run this, then try again:  sudo apt install -y git build-essential")
    name, cap = gpu()
    if not name:
        stop("I can't see an NVIDIA GPU from Ubuntu.", "Run  nvidia-smi  and paste Claude what it says.")
    nvcc = find_nvcc()
    if not nvcc:
        stop("The CUDA toolkit isn't installed in Ubuntu, so this can't be built for your GPU.",
             "Paste this to Claude. Don't install anything yet, the right version matters.")
    space = shutil.disk_usage(HOME).free / 1e9
    if not MODEL.exists() and space < 25:
        stop(f"Only {space:.0f} GB free. This needs about 25 GB while it sets up (about 6 GB after).")
    cmake = shutil.which("cmake")
    if not cmake:
        run([sys.executable, "-m", "pip", "install", "-q", "cmake"])
        cmake = shutil.which("cmake") or str(Path(sys.executable).parent / "cmake")
    return name, cap, nvcc, cmake


def code():
    if not (SOURCE / ".git").exists():
        run(["git", "clone", "--filter=blob:none", "--branch", BRANCH, REPO, SOURCE])
    run(["git", "checkout", "--detach", COMMIT], SOURCE)
    now = subprocess.run(["git", "rev-parse", "HEAD"], cwd=SOURCE, capture_output=True, text=True).stdout.strip()
    if now != COMMIT:
        stop("The source code isn't the exact version NVIDIA names, so I won't build it.")


def newer_compiler():
    """g++ 9 crashes on this code. Returns a newer g++ to use instead, or None if the normal one is fine."""
    try:
        version = subprocess.run(["g++", "-dumpversion"], capture_output=True, text=True).stdout.strip()
        if int(version.split(".")[0]) >= 10:
            return None
    except (OSError, ValueError):
        return None
    for n in (10, 11, 12, 13, 14):
        if shutil.which(f"g++-{n}"):
            return shutil.which(f"g++-{n}")
    stop(f"Your compiler (g++ {version}) is too old and crashes on this code.",
         "Run this, then try again. Finished work is kept:  sudo apt install -y g++-10")


def swap(compiler):
    """A tiny script that hands each file to the newer compiler. The finished files stay, so it carries on from there."""
    path = HOME / "newer-compiler.sh"
    path.write_text(f'#!/bin/sh\nshift\nexec "{compiler}" "$@"\n')
    path.chmod(0o755)
    return path


def build(cap, nvcc, cmake):
    newer = newer_compiler()
    env = {**os.environ, "PATH": f"{Path(nvcc).parent}:{os.environ['PATH']}"}
    run([cmake, "-S", ".", "-B", "build-cuda", "-DCMAKE_BUILD_TYPE=Release", "-DGGML_CUDA=ON", "-DGGML_CUDA_GRAPHS=ON",
         "-DGGML_NATIVE=OFF", "-DLLAMA_BUILD_SERVER=ON", "-DLLAMA_BUILD_TESTS=OFF", "-DLLAMA_BUILD_EXAMPLES=OFF",
         "-DLLAMA_BUILD_APP=OFF", "-DLLAMA_BUILD_UI=OFF", "-DLLAMA_USE_PREBUILT_UI=OFF", "-DLLAMA_OPENSSL=OFF",
         f"-DCMAKE_CUDA_COMPILER={nvcc}"] + ([f"-DCMAKE_CUDA_ARCHITECTURES={cap}"] if cap else [])
        + ([f"-DCMAKE_CXX_COMPILER_LAUNCHER={swap(newer)}"] if newer else []), SOURCE, env)
    jobs = max(1, min(4, os.cpu_count() or 1))              # more than 4 at once can run out of memory
    run([cmake, "--build", "build-cuda", "--target", "llama-server", "llama-quantize", "-j", jobs], SOURCE, env)


def main():
    HOME.mkdir(parents=True, exist_ok=True)
    if not MARK.exists():
        if any(HOME.iterdir()):
            stop(f"{HOME} already has other files in it, so I won't use it.")
        MARK.write_text("Made by test_stack/dory. Safe to delete with remove_dory.py\n")
    print(f"\nSetting up Dory in {HOME}\nThe build can take up to an hour the first time. You can use your PC meanwhile.\n")
    with Bar(STAGES, note_room=26) as bar:
        bar.stage("check")
        name, cap, nvcc, cmake = check()
        if not SERVER.exists() or not (SERVER.parent / "llama-quantize").exists():
            bar.stage("code", "downloading the code")
            code()
            bar.stage("build", "building, the slow part")
            build(cap, nvcc, cmake)
        big = HOME / HF_FILE
        if not MODEL.exists():
            bar.stage("model", "downloading 8 GB")
            if not big.exists():
                os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"
                from huggingface_hub import hf_hub_download
                hf_hub_download(HF_REPO, HF_FILE, local_dir=str(HOME))
            bar.stage("shrink", "making it fit")
            part = MODEL.with_suffix(".part")
            run([SERVER.parent / "llama-quantize", big, part, "Q6_K"])
            part.rename(MODEL)                               # only a finished file gets the real name
            big.unlink()                                     # the 8 GB original can be downloaded again
        bar.finish("done")
    print(f"\n✅ Dory is ready on your {name} ({MODEL.stat().st_size / 1e9:.1f} GB)")
    print("Now run:  python test_stack/dory/test_dory.py")


if __name__ == "__main__":
    main()
