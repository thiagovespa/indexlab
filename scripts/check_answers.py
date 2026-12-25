"""Recomputes the answers of random queries of a query set, as a check on IndexLab.

Usage: python scripts/check_answers.py KEYS QUERY_SET [SAMPLES [SEED]]

It shares no code with IndexLab on purpose: it reads both files itself and searches
with Python's own `bisect`. It also counts the matches of each query key.
"""

import mmap
import random
import struct
import sys
from bisect import bisect_left, bisect_right


def view(path: str, skip: int) -> memoryview:
    with open(path, "rb") as file:
        return memoryview(mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ))[skip:].cast("Q")


def check(keys_path: str, set_path: str, samples: int = 1000, seed: int = 1) -> list[str]:
    """One line per wrong answer."""
    keys = view(keys_path, 8)
    with open(set_path, "rb") as file:
        magic, kind, count = struct.unpack("<8sQQ", file.read(24))
    if magic != b"ILQSET01" or kind not in (1, 2):
        raise SystemExit(f"{set_path} is not a query set")
    body = view(set_path, 56)
    queries, answers = body[: count * kind], body[count * kind :]
    problems = []
    for i in random.Random(seed).sample(range(count), min(samples, count)):
        query = list(queries[i * kind : (i + 1) * kind])
        answer = list(answers[i * kind : (i + 1) * kind])
        first, last = bisect_left(keys, query[0]), bisect_right(keys, query[-1])
        if answer != [first, last][:kind]:
            problems.append(f"query {i} {query}: answer {answer}, expected {[first, last][:kind]}")
        for key in query:
            matches = bisect_right(keys, key) - bisect_left(keys, key)
            if not 1 <= matches <= 100:
                problems.append(f"query {i}: key {key} has {matches} matches")
        if kind == 2 and list(keys[first + 99 : first + 100]) != query[1:]:
            problems.append(f"query {i} {query}: does not span 100 keys")
    return problems


if __name__ == "__main__":
    found = check(*sys.argv[1:3], *map(int, sys.argv[3:]))
    print("\n".join(found) or "every sampled answer is correct")
    sys.exit(bool(found))
