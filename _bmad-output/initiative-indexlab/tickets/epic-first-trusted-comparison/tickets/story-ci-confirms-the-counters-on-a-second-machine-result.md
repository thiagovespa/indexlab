---
title: "CI confirms the counters on a second machine"
ticket: 4
status: built
baseline_revision: "32ecdec71effd7e98cc8c78f2bc7bdc9a4dc2e9f"
interactive: true
review: "medium"
---

# Result: CI confirms the counters on a second machine

GitHub Actions builds every pushed change and runs all tests with four compilers. The repository is public: <https://github.com/thiagovespa/indexlab>.

| Image | Compiler | Python |
| --- | --- | --- |
| `ubuntu:22.04` | GCC 10.5.0 | 3.12 |
| `ubuntu:22.04` | Clang 12.0.1 | 3.12 |
| `ubuntu:26.04` | GCC 16.0.1, a prerelease of 2026-03-22 | 3.14 |
| `ubuntu:26.04` | Clang 21.1.8 | 3.14 |

Observed on 2026-12-25, after the last edit: all four jobs are green ([run 51787449227](https://github.com/thiagovespa/indexlab/actions/runs/51787449227)). The two GCC jobs skip the test that names `clang++`, which they do not install. On the author's machine, 139 passed with GCC 16.2.1 and 139 with Clang 23.1.6.

## Verification & AC Proof

| ID | Implementation (file:line) | Executed Test / Command | Observed Result |
| --- | --- | --- | --- |
| E01-REQ-40 | `.github/workflows/ci.yml`, `tests/test_measurement.py:53` | [Green run](https://github.com/thiagovespa/indexlab/actions/runs/51787449227), and a [push with one changed golden value](https://github.com/thiagovespa/indexlab/actions/runs/51787138403) | Green with all compilers. Red with all compilers: `btree node_bytes=256, point_20k, key_comparisons: golden 398761, measured 398760` |
| E01-REQ-41 | `tests/test_measurement.py:123`, `tests/test_outcomes.py:76`, `tests/known_outcomes.toml` | The same green run, and a [push in which the broken index answers correctly](https://github.com/thiagovespa/indexlab/actions/runs/51787143872) | `wrong_answer` and `crashed` in the log and green. Red: `assert 'passed' == 'wrong_answer'` |
| E01-REQ-42 | `docs/author-guide.md`, section 1 | `test_guide_states_the_oldest_versions_of_ci` | The guide and CI both state GCC 10, Clang 12 and Python 3.12. GCC 9 and Clang 11 do not know the flags of IndexLab. |
| INV-3 | `catalog/small_65536/golden_counters.toml` | The green run | The golden values did not change in this story |
| OKR-1 | `tests/known_outcomes.toml` | Fingerprint in the four job logs and on the author's machine | The same in all five: `b4a0b7d702265476f618df1c85f20b37906e1022987c6704957f08fe3d88a008` |

The two pushes that had to fail were made from temporary branches, which are deleted. Their runs stay on GitHub, but GitHub deletes logs after some time.

## Review

Medium: one fresh reviewer. Two low findings, both fixed.

- The new version test failed in the source distribution, which did not hold the workflow.
- The Clang jobs skipped the test of the compiler flags, because no `clang++` was on the PATH.

## Rulings

- Ruling: story 4 was built although story 3 is blocked - it needs only the golden counters, which are done - nothing to redo when `wiki` arrives.
- Ruling: CI tests the oldest and the newest versions only - a fault in a version between them stays unseen - add a row to the matrix.
