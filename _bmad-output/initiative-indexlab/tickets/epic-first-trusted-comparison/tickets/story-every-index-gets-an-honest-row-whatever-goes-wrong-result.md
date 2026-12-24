---
title: "Every index gets an honest row, whatever goes wrong"
ticket: 2
status: built
interactive: true
review: "medium"
baseline_revision: "ff2b63b072e816f4c8a31d2b3fa4fe1ebcebe2d5"
---

# Result: every index gets an honest row, whatever goes wrong

A failing index now ends in one row with its outcome and reason, and the run goes on. Indexes without counters and indexes with their own build command are measured. Each passed pair and the whole run have a fingerprint.

```bash
uv sync
INDEXLAB_TEST_COMPILER=g++ uv run pytest -n 4
INDEXLAB_TEST_COMPILER=clang++ uv run pytest -n 4
```

Observed on 2026-12-24, after the last edit, in a virtual environment outside the repository: 98 passed with GCC 16.2.1 and 98 passed with Clang 23.1.6.

## Verification & AC Proof

Test names are in `tests/test_outcomes.py`. All of them pass with both compilers. The fixture `mixed` is the experiment of the ticket's `Verify` line: 16 pairs with every outcome, run twice.

| ID | Implementation (file:line) | Executed Test / Command | Observed Result |
| --- | --- | --- | --- |
| E01-REQ-16 | `python/indexlab/build.py:154` | `test_index_in_plain_c_with_its_own_build` | The plain C index passes. The table shows its stated compiler and flags. |
| E01-REQ-17 | `include/indexlab/plugin.h:126`, `python/indexlab/measure.py:212` | `test_index_without_counters` | Time shown, `no counters` in the row, one timed process only |
| E01-REQ-18 | `python/indexlab/table.py:72` | `test_every_pair_has_a_row_and_the_run_continues` | One row for each failed pair, one row per query set for each passed pair |
| E01-REQ-19 | `python/indexlab/measure.py:150` | `test_every_pair_has_a_row_and_the_run_continues` | Binary search passes after the failing index |
| E01-REQ-20 | `python/indexlab/measure.py:336`, `native/runner/main.cpp:206` | `test_each_failure_has_its_outcome_and_reason`, `test_a_signal_without_a_name_and_a_process_left_behind` | `crashed` with the signal, the exit code, `no result` or the error text |
| E01-REQ-21 | `python/indexlab/measure.py:314` | `test_each_failure_has_its_outcome_and_reason`, `test_a_timeout_leaves_no_process` | `timed_out` with the limit of 2 seconds. The index and its child process are gone. |
| E01-REQ-22 | `native/runner/main.cpp:92`, `python/indexlab/build.py:30` | `test_build_failures_have_different_reasons`, `test_reason_of_a_build_failure` | `build_failed` with a different reason for each of the five cases, and for four more |
| E01-REQ-23 | `python/indexlab/measure.py:191` | `test_too_little_memory`, `test_enough_memory`, `test_memory_needed_grows_with_the_dataset` | `low_memory` just below 1 GB and 8 GB, a normal run at the limit. Memory was simulated. |
| E01-REQ-24 | `native/runner/main.cpp:60` | `test_each_failure_has_its_outcome_and_reason`, `test_memory_spent_on_small_nodes_and_memory_below_the_limit` | `out_of_memory` for 2 GB at once and for many small nodes. 500 MB passes. |
| E01-REQ-25 | `native/runner/main.cpp:147` | `test_each_failure_has_its_outcome_and_reason` | `invalid_param` with the name of the parameter, and `unsupported_keys` |
| E01-REQ-26 | `python/indexlab/datasets.py:83` | `test_unusable_data` | `dataset_unavailable` or `query_set_unavailable` for each file, missing and with one byte changed |
| E01-REQ-27 | `python/indexlab/fingerprint.py:30` | `test_fingerprint_matches_the_example_of_the_contract`, `test_fingerprints_repeat`, `test_unstable_counters_have_no_fingerprint` | The hash of the contract, equal hashes in two runs, none for unstable counters, one for the index without counters |
| E01-REQ-28 | `python/indexlab/fingerprint.py:34` | `test_fingerprint_matches_the_example_of_the_contract`, `test_fingerprints_repeat` | The hash of the contract, equal hashes in two runs |
| E01-REQ-43 | `python/indexlab/measure.py:150` | `test_too_little_memory`, `test_memory_that_runs_out_after_the_warning`, `test_enough_memory` | The warning names the pair, the memory needed and the memory available, before the first measurement. No warning with enough memory. |
| INV-4 | `python/indexlab/measure.py:251` | `test_index_in_plain_c_with_its_own_build` | Each result states the compiler of its own index |
| INV-5 | `python/indexlab/measure.py:212` | `test_a_failed_pair_has_no_number` | No number in the row, the summary or the last process result of any failed pair |
| OKR-1 | `docs/fingerprint.md` | The author guide, run by a script in an `ubuntu:24.04` container with GCC 13.3.0 | Same fingerprint as on the host with GCC 16.2.1. Another machine: NOT VERIFIED, because the container uses the same processor. |
| OKR-2 | `python/indexlab/table.py:72` | `test_every_pair_has_a_row_and_the_run_continues` | No result is hidden |

The golden counters did not change. NOT VERIFIED: a real dataset of 200 million keys, which arrives with story 3.

## Rulings

- Ruling: the contract gained a placeholder `{include}` in `build_command` - an author had no way to find `abi.h` - an existing placeholder keeps its meaning.
- Ruling: a mistake in the experiment file, such as a missing source file, still stops the run - without the file there is no source checksum to report - one typing mistake stops the whole run, but before anything is measured.
- Ruling: `build_failed` wins over an unusable dataset, and both win over low memory - a pair has one outcome - the user sees the second problem only after fixing the first.
- Ruling: a counter name without the prefix of the index ends in `build_failed` - the contract demands the prefix, and an index without the SDK can break it - the ticket does not list this case.
- Ruling: a build command has no timeout - the contract gives one to processes only - a build that hangs blocks the run.
- Ruling: `reason` of a build failure is the first error line, and `logs/` holds the rest - a table row is one line - the first line may not be the cause.
- Ruling: the table prints the fingerprint of the run - the ticket asks for it in the summary only - two more lines of output.

## Review

Level `medium`, two independent reviewers: one for the native code, one for Python, documents and the contracts between both. Coverage was complete.

Verdict: 6 findings, 1 high, 1 medium and 4 low. All were confirmed. The five code defects were reproduced with failing tests and fixed. The guide was corrected.

| Finding | Severity | Fix |
| --- | --- | --- |
| An index that used all its memory in small nodes was shown as `crashed` | High | The limit applies only while the index runs, so the runner can report |
| The reason for a Rust build error was always the closing line | Medium | Error codes are recognized |
| A signal without a name ended the whole run with a traceback | Low | Its number is shown |
| A process left behind by a crashed index kept running on the measured core | Low | The process group is always ended |
| `counters = false` on a baseline was ignored | Low | It is refused with a message |
| The guide said that every index is compiled with the same flags | Low | The exception is stated |

Rejected findings: none.
