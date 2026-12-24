#!/usr/bin/env python
"""Deletes the Dory experiment: the code, the build and the model in ~/dory-test. Your scores stay.

  python test_stack/dory/remove_dory.py
"""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from test_stack.dory import HOME, MARK


def main(ask=input):
    if not HOME.exists():
        return print("Dory isn't here. Nothing to delete.")
    if not MARK.exists():
        return print(f"{HOME} wasn't made by this experiment, so I won't touch it.")
    size = sum(f.stat().st_size for f in HOME.rglob("*") if f.is_file() and not f.is_symlink()) / 1e9
    if ask(f"Delete {HOME} ({size:.1f} GB)? This can't be undone. Type yes: ").strip().lower() != "yes":
        return print("Kept.")
    shutil.rmtree(HOME)
    print("Deleted.")


if __name__ == "__main__":
    main()
