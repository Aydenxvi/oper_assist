"""Time each matcher on identical input, including argument checks and ctypes."""
import argparse
from platform import platform, python_version
from random import Random
from statistics import median
from timeit import repeat

from oper.routing import load_engine, python_match


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=200)
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be positive")
    native = load_engine("native")
    print(f"Python {python_version()} on {platform()}")
    print(f"Median microseconds per call across 7 rounds of {args.runs} calls")
    print("Queue       Slots    Matched      Python         C17")
    for size, capacity in [(7, 5), (64, 32), (256, 128)]:
        rng = Random(42)
        queue = [1 << rng.randrange(5) for _ in range(size)]
        slots = [rng.randint(1, 31) for _ in range(capacity)]
        expected = python_match(queue, slots)
        if native(queue, slots) != expected:
            raise RuntimeError("Different results on benchmark input")

        def time_engine(fn):
            times = repeat(lambda: fn(queue, slots), number=args.runs, repeat=7)
            return median(times) * 1_000_000 / args.runs

        print(f"{size:<11}{capacity:<9}{sum(x >= 0 for x in expected):<9}"
              f"{time_engine(python_match):>10.1f}{time_engine(native):>12.1f}")


if __name__ == "__main__":
    main()
