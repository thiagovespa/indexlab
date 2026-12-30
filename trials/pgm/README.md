# Trial: an instrumented PGM-index

Answers OQ-1 of the 0.1 PRD: how much work is an instrumented PGM-index? Done on 2026-12-30 against commit `c6fcf3d` of the original, the one the architecture pins. This is trial code, not a baseline.

## Answer

Little work, if the instrumented version inherits from the original. The segments of `pgm::PGMIndex` are `protected`, so a derived class reuses the builder and the segments, and only the search is written again: about 20 lines. Nothing in the original is edited. The adapter around both versions takes about 100 lines more.

Writing the builder again as well would add the roughly 300 lines of the original's segment construction, and a proof that both builders give the same segments. The trial did not try it.

## What was checked

| Check | Result |
| --- | --- |
| Predicted windows of both versions, on present and absent keys, epsilon 16, 64 and 256 | No difference on `small_65536` (241,205 keys asked per epsilon), `clustered` (55 million) and `uniform` (80 million) |
| Answers, by the oracle of IndexLab | Every row passed on the three datasets, for points and ranges |
| Counters with GCC 16 and Clang 23 | Same fingerprint on `small_65536` |
| Size in bytes | Equal, for every epsilon |
| Recovery from a window that misses the answer | 4 million queries with misplaced windows, no wrong answer |

`clustered` and `uniform` are synthetic, with 20 million keys. `clustered` has changing gaps, repeated keys and a few runs of 3,000 copies.

## Lookup time (OKR-4)

Points, median ns per query. **Provisional: another program was compiling on all cores during this run.** Repeat on an idle machine before using any of these numbers.

| Dataset | epsilon | Original, `std::lower_bound` | Original, SDK search | Instrumented | Against the original |
| --- | --- | --- | --- | --- | --- |
| clustered | 16 | 413 | 481 | 495 | 1.20x |
| clustered | 64 | 466 | 611 | 575 | 1.24x |
| clustered | 256 | 594 | 790 | 792 | 1.33x |
| uniform | 16 | 325 | 389 | 398 | 1.22x |
| uniform | 64 | 406 | 571 | 585 | 1.44x |
| uniform | 256 | 465 | 778 | 773 | 1.66x |

With the same search in the window, the two versions differ by 6% at most. The rest of the gap comes from the search routine of the SDK, which AD-8 asks for in counted code. On `small_65536` that routine is the faster one. The likely reason is that it has no branches: this helps when the keys are in the cache, and stops the processor from reading ahead when they are in memory.

These ratios are in the Good band of OKR-4 (within 2x). OKR-4 itself is read on `wiki`.

## Findings for the epic

1. **The window can miss.** The original stores slopes as `float`. With 200 million evenly spaced keys and epsilon 16, 568,254 of 1,980,199 windows did not hold the answer. Epsilon 64 and 256 had no miss. No other dataset here had a miss. The adapters check the edges of the window and double it until the answer is inside. The instrumented version counts each step in `pgm_window_misses`.
2. **The largest 64-bit key is reserved.** The original refuses it, and `small_65536` holds it 60 times. The adapters keep those keys out of the index and answer them directly.
3. **Epsilon is a template parameter.** Only values compiled in can be used. The trial has 16, 64 and 256.

## Decisions left

- Is a class that inherits from the original accepted as "IndexLab's own instrumented version"? The brief describes an implementation of our own.
- Which search does the original use in its window: `std::lower_bound`, or the SDK's?
- What is a node? Here it is one segment whose line is followed, so `node_accesses` is the number of levels. The segments passed over in a level count as key comparisons only.
- Which values of epsilon?

## Run it again

From this folder:

```sh
git clone https://github.com/gvinciguerra/PGM-index.git upstream
git -C upstream checkout c6fcf3d
indexlab run experiment.toml
g++ -std=c++20 -O3 -march=x86-64-v3 -ffp-contract=off -Iinclude -Iupstream/include -I../../include tool.cpp -o /tmp/pgm_tool
/tmp/pgm_tool check ../../catalog/small_65536/keys.bin
/tmp/pgm_tool linear 200000000
```

`experiment_20m.toml` needs two datasets that are not in the catalog. `pgm_tool keys clustered 20000000 7 OUT` and `pgm_tool keys uniform 20000000 8 OUT` write their keys. The query sets come from the generator, with 1,000,000 points (seed 1) and 200,000 ranges (seed 2), at most 100 matches and a range width of 100.
