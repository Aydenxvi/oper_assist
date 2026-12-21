"""Build the optional C17 matcher with GCC or Clang (MinGW-w64 on Windows)."""
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    (ROOT / "build").mkdir(exist_ok=True)
    ext = {"win32": ".dll", "darwin": ".dylib"}.get(sys.platform, ".so")
    target = ROOT / "build" / ("matcher" + ext)
    flags = ["-dynamiclib"] if sys.platform == "darwin" else ["-shared"]
    if sys.platform != "win32":
        flags.append("-fPIC")
    compiler = os.environ.get("CC", "gcc" if sys.platform == "win32" else "cc")
    subprocess.run([
        compiler, "-std=c17", "-Wall", "-Wextra", "-Werror", "-pedantic", "-O2",
        *flags, str(ROOT / "native/matcher.c"), "-o", str(target),
    ], check=True)
    print(f"Built {target}")


if __name__ == "__main__":
    main()
