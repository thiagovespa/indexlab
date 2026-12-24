---
id: 1
type: story
title: "An author sees their index beside binary search"
parent: epic-first-trusted-comparison
covers: [E01-REQ-01, E01-REQ-02, E01-REQ-03, E01-REQ-04, E01-REQ-05, E01-REQ-06, E01-REQ-07, E01-REQ-08, E01-REQ-09, E01-REQ-10, E01-REQ-11, E01-REQ-12, E01-REQ-13, E01-REQ-14, E01-REQ-15, E01-REQ-44]
okrs: [OKR-2, OKR-3]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
context: [_bmad-output/initiative-indexlab/arch-spine-indexlab-0-1/arch-spine-indexlab-0-1.md, _bmad-output/initiative-indexlab/tickets/epic-first-trusted-comparison/arch-epic-first-trusted-comparison/arch-epic-first-trusted-comparison.md, _bmad-output/initiative-indexlab/tickets/epic-first-trusted-comparison/arch-epic-first-trusted-comparison/contract.yaml]
after: []
refined: true
hitl: false
risk: high
---

# An author sees their index beside binary search

## Description

A researcher who built a new index can compare it with binary search, and can trust the result. This is the first working version of IndexLab, a command-line tool that measures indexes over sorted keys.

**What the researcher does:** writes a small C++ class, lists it in an experiment file and runs one command.

**What they get:** a table with the time per query and the number of key comparisons, for point lookups and range queries. A second table shows what each index costs: size, build time and memory.

**Why they can trust it:** IndexLab checks every answer. An index that gives one wrong answer gets no numbers, only the failing query. Counters come from separate runs, so they never slow the timed one.

The story uses a dataset of 65,536 keys that ships with IndexLab. Later stories add other kinds of failure, the real `wiki` dataset and continuous integration.

## Requirements

- **E01-REQ-01 — Native index:** WHEN an experiment lists the source file of an index class, `indexlab run` shall build, load and measure that index.
- **E01-REQ-02 — Author guide (OKR-3):** The guide shall contain every command and file an author needs from installation to a table with their own index.
- **E01-REQ-03 — Small dataset:** The package shall include the 65,536-key dataset, its two query sets and its golden counters, with the keys AD-24 names.
- **E01-REQ-04 — Binary search:** WHEN an experiment lists `binary_search`, IndexLab shall measure it through the same interface as the index of the author.
- **E01-REQ-05 — Equal builds:** IndexLab shall build every C and C++ index that has no build command of its own with the compiler and flags the table prints.
- **E01-REQ-06 — Two query kinds:** The table shall show point lookups and range queries as separate results of each index.
- **E01-REQ-07 — Measurement procedure:** The runner shall record in its result file the pinned core, the number of warm-up passes and the time of each measured pass.
- **E01-REQ-08 — Every answer checked:** IF an index answers correctly in the warm-up pass and wrongly in a later pass, THEN the runner shall report a wrong answer.
- **E01-REQ-09 — Wrong answer:** IF an index gives a wrong answer, THEN the table shall show `wrong_answer` with the query, the expected answer and the actual answer.
- **E01-REQ-10 — Time per query:** The table shall show the median, the minimum and the maximum time per query in nanoseconds.
- **E01-REQ-11 — Comparable counters:** The table shall show key comparisons for each query set of every index that has counters.
- **E01-REQ-12 — Index-specific counters:** WHERE an index declares its own counter, the table shall show that counter with the index name as prefix.
- **E01-REQ-13 — Counters that differ:** IF the two counted runs of an index differ, THEN the table shall show each differing counter with both values in place of the counters.
- **E01-REQ-14 — Origin of each number:** The result file shall contain every `origin` field and the index version of the contract.
- **E01-REQ-15 — Stated limits (OKR-2):** The table shall state that queries are independent and that a range time covers no scan.
- **E01-REQ-44 — Cost of each index:** The report shall show the size, the build time and the peak memory of each passed index in a second table.

## Invariants & Boundaries

- Binding invariants: `INV-1` (no numbers for wrong answers), `INV-2` (clean timing), `INV-3` (repeatable counters), `INV-4` (known origin), `INV-5` (failures stay visible)
- The plugin interface and the file formats follow the contract file. A needed change goes to the contract first, because later epics build on it.
- Not in this story: outcomes other than `passed` and `wrong_answer`, fingerprints, `wiki`, the B+tree and CI.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E01-REQ-01 | Experiment with the example index, outside the IndexLab folder | A `passed` row for the index | Automated test of the command |
| E01-REQ-02 | A clean Linux x86-64 machine with a C++20 compiler and Python | The guide alone leads to the table | A person or agent follows it word for word |
| E01-REQ-03 | Installed package | Key 0, the largest 64-bit key, a key with 2 to 100 matches and one with more than 100 are present. Generating the query sets again gives the checksums of the catalog. The random number generators match their published reference values. | Automated test |
| E01-REQ-04 | Binary search on the small dataset | 17 key comparisons per point lookup | Automated test against the golden value |
| E01-REQ-05 | Two indexes, with GCC and then with Clang | The build log shows the same compiler and the flags of AD-6 for both indexes, equal to the table | Automated test |
| E01-REQ-06 | Experiment with both query sets | One result per query set and index | Automated test |
| E01-REQ-07 | Default settings; a test index that reads its allowed cores in a lookup | One warm-up pass, 5 pass times, and one allowed core, equal to the recorded one | Automated test of the result file |
| E01-REQ-08 | Four indexes: wrong only in a middle pass; wrong only on one query; writes no answers after the first pass; wrong only in the counted variant | `wrong_answer` for each | Automated test |
| E01-REQ-09 | The broken example index | The failing query, and no time, counter, size or memory for that index | Automated test of the command |
| E01-REQ-10 | Result file with 5 known pass times | Values that match a hand calculation | Automated test |
| E01-REQ-11 | Binary search and the example index | For binary search, 34 comparisons per range, or 17 when the range ends at the largest 64-bit key. The example index matches a count made by hand. | Automated test |
| E01-REQ-12 | Index `demo` that declares `probes` | `demo_probes` in the table | Automated test |
| E01-REQ-13 | Index that adds a random number to a counter | No counters, both values named, time still shown | Automated test |
| E01-REQ-14 | Any passed run | The file validates against the published schema. Its checksums, versions and compiler equal those of the real files and of the compiler itself. | Automated test |
| E01-REQ-15 | Any run | Both statements below the table | Automated test |
| E01-REQ-44 | Index with a known size, a construction delay of 200 ms and an allocation of 100 MB | The stated size, at least 200 ms and at least 100 MB | Automated test |
| INV-2 | The timed library of an index with counters | No counter name or counter code in the timed run; the result file of a timed run has no counters | Automated test |

Verify: From a fresh install, a person follows the guide and runs the example index, the broken index and binary search. Two rows show numbers, binary search shows 17 comparisons per point lookup, and the broken index shows `wrong_answer` with a failing query. The tests pass with GCC and with Clang.

## References

- parent — _bmad-output/initiative-indexlab/tickets/epic-first-trusted-comparison/epic-first-trusted-comparison.md, section Requirements
- architecture — _bmad-output/initiative-indexlab/arch-spine-indexlab-0-1/arch-spine-indexlab-0-1.md (AD-2, AD-4, AD-5, AD-6, AD-7, AD-8, AD-10, AD-11, AD-12, AD-14)
- architecture — _bmad-output/initiative-indexlab/tickets/epic-first-trusted-comparison/arch-epic-first-trusted-comparison/arch-epic-first-trusted-comparison.md (AD-15, AD-17, AD-18, AD-19, AD-21, AD-23, AD-24)
- contracts — _bmad-output/initiative-indexlab/tickets/epic-first-trusted-comparison/arch-epic-first-trusted-comparison/contract.yaml

## Notes

- The generator of query sets belongs to this story. The `wiki` story uses it on the large dataset.
- The person who follows the guide records the time from installation to the table, as an early reading of OKR-3.
- Extra check for the high risk: an index that waits a known time in each lookup shows at least that time in the table.
