---
title: "An author sees their index beside binary search"
ticket: 1
status: built
interactive: true
review: "medium"
baseline_revision: "669ff44425d207fe3721e0111687f974091ff0c6"
---

# Result: an author sees their index beside binary search

`indexlab run` builds the indexes of an experiment, measures them on the 65,536-key dataset and prints two tables. A wrong answer ends in `wrong_answer` with one failing query and no numbers.

Run the suite from the repository, once per compiler:

```bash
uv sync
INDEXLAB_TEST_COMPILER=g++ uv run pytest -n 3
INDEXLAB_TEST_COMPILER=clang++ uv run pytest -n 3
```

Observed on 2026-12-24, after the last edit, in a virtual environment outside the repository: 70 passed with GCC 16.2.1 and 70 passed with Clang 23.1.6.

## Verification & AC Proof

Test names are in `tests/test_measurement.py` (M) and `tests/test_files.py` (F). All of them pass with both compilers.

| ID | Implementation (file:line) | Executed Test / Command | Observed Result |
| --- | --- | --- | --- |
| E01-REQ-01 | `include/indexlab/plugin.h:354`, `python/indexlab/measure.py:87` | M `test_example_index_and_binary_search_pass`, outside the repository | `my_index` has a `passed` row |
| E01-REQ-02 | `docs/author-guide.md` | A script ran every block of sections 1 to 6, word for word, in a clean `ubuntu:24.04` container (GCC 13.3.0, Python 3.12.3) | Exit code 0, table printed. A person following the guide: NOT VERIFIED |
| E01-REQ-03 | `catalog/`, `native/generators/generate.cpp` | F `test_small_dataset_has_the_promised_keys`, `test_query_sets_hold_the_ground_truth`, `test_generating_again_gives_the_checksums_of_the_catalog`, `test_native_code`, `test_package_holds_every_file_a_run_needs` | All promised keys are present, the checksums match, and the generators match the output of their authors' C code |
| E01-REQ-04 | `baselines/binary_search/binary_search.cpp` | M `test_binary_search_matches_the_golden_counters` | 17 comparisons per point lookup |
| E01-REQ-05 | `python/indexlab/build.py:23` | M `test_every_index_gets_the_same_compiler_and_flags` | Same compiler and flags in both logs and in the table, for `g++` and `clang++` |
| E01-REQ-06 | `python/indexlab/table.py` | M `test_each_query_set_has_its_own_result` | One result per query set and index |
| E01-REQ-07 | `native/runner/main.cpp:39` | M `test_one_warm_up_five_passes_and_one_core` | 1 warm-up, 5 pass times, one allowed core equal to the recorded one |
| E01-REQ-08 | `native/runner/main.cpp:191` | M `test_every_answer_of_every_pass_is_checked` | `wrong_answer` for all four faults |
| E01-REQ-09 | `native/runner/main.cpp:160`, `python/indexlab/table.py:98` | M `test_broken_index_shows_the_query_and_no_number` | Query, expected and actual answer shown, no number |
| E01-REQ-10 | `python/indexlab/measure.py:209`, `python/indexlab/table.py:50` | F `test_time_per_query_matches_a_hand_calculation` | 30.0, 10.0 and 50.0 ns, as calculated by hand |
| E01-REQ-11 | `include/indexlab/plugin.h` (`lower_bound`) | M `test_binary_search_matches_the_golden_counters`, `test_example_index_matches_a_count_made_by_hand` | 34 comparisons per range, 17 for the 6 ranges that end at the largest key. The example matches the hand count. |
| E01-REQ-12 | `include/indexlab/plugin.h:289` | M `test_index_counters_carry_the_index_name` | `demo_probes=2` in the table |
| E01-REQ-13 | `python/indexlab/measure.py:244`, `python/indexlab/table.py:75` | M `test_counters_that_differ_are_withheld` | `withheld`, both values named, time shown |
| E01-REQ-14 | `python/indexlab/models.py:103` | M `test_files_match_the_published_schemas`, `test_origin_matches_the_real_files` | Files validate. Checksums, versions and compiler equal the real ones. |
| E01-REQ-15 | `python/indexlab/table.py:8` | M `test_table_states_its_limits` | Both statements below the table |
| E01-REQ-44 | `native/runner/main.cpp:51`, `python/indexlab/table.py:66` | M `test_cost_of_an_index` | Stated size, at least 200 ms and at least 100 MB |
| INV-1 | `python/indexlab/models.py:153` | F `test_only_passed_results_carry_numbers`, M `test_every_answer_of_every_pass_is_checked` | Schema and classes refuse numbers next to any outcome but `passed` |
| INV-2 | `include/indexlab/plugin.h:149` | M `test_timed_library_has_no_counter_code` | The timed library has the same machine code as the source with its counter calls deleted |
| INV-3 | `python/indexlab/measure.py:244` | M `test_counters_that_differ_are_withheld` | Differing counters are withheld |
| INV-4 | `python/indexlab/models.py:103` | M `test_origin_matches_the_real_files`, `test_sources_that_change_during_the_build_stop_the_run` | Origin matches the real files |
| INV-5 | `python/indexlab/table.py:98` | M `test_broken_index_shows_the_query_and_no_number` | The failed row is visible and the other rows stand |
| OKR-2 | `python/indexlab/table.py:8` | As E01-REQ-15 | Limits stated with every table |
| OKR-3 | `docs/author-guide.md` | The container run above | 20 seconds of machine time from installation to the second table. The reading with a person: NOT VERIFIED |
| Extra check for high risk | `native/runner/main.cpp:116` | M `test_time_covers_the_lookups` | An index that waits 2,000 ns per lookup shows at least 2,000 ns |

## Rulings

- Ruling: any problem other than a wrong answer stops the run with a message and exit code 1 - the ticket leaves the other outcomes to story 2 - until then one crashing index costs the whole table.
- Ruling: `counters = false`, `build_command` and `INDEXLAB_REGISTER_UNCOUNTED` are refused or absent - story 2 owns them - an author without counters has to wait.
- Ruling: the job carries `memory_limit_bytes`, but the runner does not apply it - story 2 owns the limit and its outcome - an oversized index can exhaust the machine.
- Ruling: a wrong answer ends with exit code 0 - it is a result, and the table shows it - scripts must read `summary.json`.
- Ruling: `include_dirs` may not contain the experiment file - run results would count as sources and change the checksum on every run - the contract does not state this limit.
- Ruling: `size in bytes` of binary search is 0 - it stores nothing beyond the borrowed keys - a reader may expect the size of the key array.

## Review

Level `medium`, two independent reviewers: one for the native code, one for Python, schemas and the contracts between both. Coverage was complete, except that no reviewer decoded the binary data files. Tests check them instead.

Verdict: 8 findings, 3 medium and 5 low. All 8 were reproduced with a failing test and fixed:

| Finding | Severity | Fix |
| --- | --- | --- |
| The source checksum could belong to code that was not measured | Medium | IndexLab compares the sources before and after each build |
| A second build could replace the library of a run in progress | Medium | Each run measures its own copy, in `plugins/` |
| An optional member with a wrong signature was ignored | Medium | It no longer compiles |
| Headers behind a linked folder were missing from the checksum | Low | Links are followed |
| An answer of 2^64-1 was shown as "nothing" | Low | The value is shown |
| The error message could show what the index printed | Low | The runner marks its own message |
| A folder without write access gave a traceback | Low | It gives a message |
| `include_dirs = ["."]` changed the checksum on every run | Low | It is refused |

Rejected findings: none. One reviewer observed that a plugin exports more symbols than `indexlab_plugin_get`, although `abi.h` says otherwise. This causes no known failure, and it stays as it is.
