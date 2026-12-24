"""Dory2.0 4B, NVIDIA's looped model, as a side experiment. Everything big lives in ~/dory-test, outside Winter.

  setup_dory.py    get it, build it, shrink the model
  test_dory.py     the same 15 coding tasks as Qwen, at 2 and 4 loops
  remove_dory.py   delete all of it
"""
import os
from pathlib import Path

HOME = Path(os.environ.get("DORY_HOME", "~/dory-test")).expanduser()
MARK = HOME / "made-by-test-stack"                 # remove_dory.py only deletes a folder that has this file
SOURCE = HOME / "llama.cpp-dory"
SERVER = SOURCE / "build-cuda" / "bin" / "llama-server"
MODEL = HOME / "dory2-4b-Q6_K.gguf"

REPO = "https://github.com/shan18/llama.cpp.git"   # the version NVIDIA's model page says to use, and its exact commit
BRANCH = "nemotron-academia"
COMMIT = "c7a2009584dce855eb7dece379010e89f1ceb521"
HF_REPO = "nvidia/NVIDIA-Nemotron-Labs-Dory2.0-4B-GGUF"
HF_FILE = "NVIDIA-Nemotron-Labs-Dory2.0-4B-BF16.gguf"
