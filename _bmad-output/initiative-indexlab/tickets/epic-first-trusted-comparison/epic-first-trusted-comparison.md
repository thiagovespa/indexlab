---
type: epic
title: "First trusted comparison"
parent: "initiative-indexlab"
covers: [CAP-1, CAP-2, CAP-3, CAP-4, CAP-5]
okrs: [OKR-1, OKR-2, OKR-3]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
sources: [_bmad-output/initiative-indexlab/initiative-indexlab.md, _bmad-output/initiative-indexlab/prd-indexlab-0-1/prd-indexlab-0-1.md, _bmad-output/initiative-indexlab/arch-spine-indexlab-0-1/arch-spine-indexlab-0-1.md, _bmad-output/initiative-indexlab/tickets/epic-first-trusted-comparison/arch-epic-first-trusted-comparison/arch-epic-first-trusted-comparison.md]
companions: [_bmad-output/initiative-indexlab/prd-indexlab-0-1/prd-indexlab-0-1.md, _bmad-output/initiative-indexlab/arch-spine-indexlab-0-1/arch-spine-indexlab-0-1.md, _bmad-output/initiative-indexlab/tickets/epic-first-trusted-comparison/arch-epic-first-trusted-comparison/arch-epic-first-trusted-comparison.md, _bmad-output/initiative-indexlab/tickets/epic-first-trusted-comparison/arch-epic-first-trusted-comparison/contract.yaml]
after: []
refined: true
risk: high
---

# First trusted comparison

## Description

A native index runs against binary search and a B+tree on the SOSD `wiki` dataset, and the author gets a plain table with counters and time. This epic owns CAP-1 and CAP-3, and starts CAP-2, CAP-4 and CAP-5. It comes first because every other epic builds on its plugin interface.

## Outcome

An index author gets a comparison they can trust against binary search and a B+tree, and sees any wrong answer their index gives.

## OKRs

| ID | Measure | Baseline | Passable | Good | Excellent | How Measured | Owning Stories |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OKR-1 | **Outside reproduction:** people outside the project who reproduce a report from the documentation alone | 0 | 1 | 3 | A conference artifact evaluation confirms it | Each person logs the run and every question they had to ask. Read before release. | S2, S4 |
| OKR-2 | **Choices that hold up in review:** a published comparison repeated on IndexLab, then papers that use it | None | IndexLab repeats the index comparison of one published paper on one-dimensional indexes, and every difference from the paper is explained | In a paper by the author that uses IndexLab, no reviewer objection to datasets, baselines or cost measure is left unanswered | A paper from another group uses IndexLab | The repeated comparison, then the reviews. Passable is read before release, the rest when reviews arrive. | S1, S2, S3 |
| OKR-3 | **Time to a first report:** from installation to a report, for a native index that already works | Unknown | 1 day | 2 hours | 30 minutes | Timed with the people from OKR-1. Read before release. | S1, S3 |

## Invariants

- **INV-1 — No numbers for wrong answers:** IF an index returns an answer that differs from the ground truth, THEN the report shall withhold every performance number of that index on that dataset.
- **INV-2 — Clean timing:** The harness shall measure wall-clock time only with counters and trace off.
- **INV-3 — Repeatable counters:** IF two runs of the same experiment give different counters, THEN the report shall withhold the counters and name the difference.
- **INV-4 — Known origin:** The report shall state the version of every dataset, index and baseline behind each number.
- **INV-5 — Failures stay visible:** IF an index returns a wrong answer, THEN the report shall mark that index as failed on that dataset, with one failing query as an example. The rest of the report stands.

## Requirements

- **E01-REQ-01 — Native index:** WHEN an author lists a C++ index class in an experiment, IndexLab shall build and load that index without any change to IndexLab.
- **E01-REQ-02 — Author guide (OKR-3):** The documentation shall lead an author from installation to a table that contains their own index.
- **E01-REQ-03 — Small dataset:** IndexLab shall ship a dataset of 65,536 keys with its query sets and golden counters.
- **E01-REQ-04 — Binary search:** IndexLab shall ship binary search as a baseline that uses the plugin interface.
- **E01-REQ-05 — Equal builds:** IndexLab shall build every C and C++ index that has no build command of its own with one compiler and one set of flags per run.
- **E01-REQ-06 — Two query kinds:** The runner shall measure point lookups and range queries as separate query sets.
- **E01-REQ-07 — Measurement procedure:** The runner shall time each query set on one pinned core, with one warm-up pass and 5 measured passes by default.
- **E01-REQ-08 — Every answer checked:** The runner shall compare every answer of every pass with the ground truth.
- **E01-REQ-09 — Wrong answer:** IF an index gives a wrong answer, THEN the table shall mark that pair of index and dataset as `wrong_answer` with one failing query.
- **E01-REQ-10 — Time per query:** The table shall show the median, the minimum and the maximum time per query over the measured passes.
- **E01-REQ-11 — Comparable counters:** The table shall show the key comparisons of every index that has counters.
- **E01-REQ-12 — Index-specific counters:** WHERE an index declares its own counters, the table shall show them under the name of that index.
- **E01-REQ-13 — Counters that differ:** IF two counted runs of a pair give different counters, THEN the table shall withhold the counters of that pair and name each difference.
- **E01-REQ-14 — Origin of each number:** Each result file with numbers shall state the versions of the dataset, query set, index and IndexLab, with the compiler, its flags and the machine environment.
- **E01-REQ-15 — Stated limits (OKR-2):** The table shall state that queries are independent and that a range time covers no scan.
- **E01-REQ-16 — Other languages:** WHERE an index supplies its own build command, IndexLab shall build the index with that command.
- **E01-REQ-17 — Index without counters:** WHERE an index declares that it has no counters, IndexLab shall report its time without counters.
- **E01-REQ-18 — Every pair shown:** The table shall show every pair of index configuration and dataset, whatever its outcome.
- **E01-REQ-19 — Run continues:** IF a pair ends in any outcome but `passed`, THEN IndexLab shall continue with the next pair.
- **E01-REQ-20 — Crash:** IF the process of an index ends abnormally or without a result, or the index returns an unexpected error, THEN IndexLab shall mark the pair as `crashed` with the reason.
- **E01-REQ-21 — Timeout:** IF a process runs longer than its timeout, THEN IndexLab shall stop that process and mark the pair as `timed_out`.
- **E01-REQ-22 — Build failure:** IF an index does not compile, does not load, or has another ABI version, variant or name than expected, THEN IndexLab shall mark each of its pairs as `build_failed` with the reason.
- **E01-REQ-23 — Too little memory available:** IF the machine has less memory available than a run requires, THEN IndexLab shall mark the pair as `not_run` with the reason.
- **E01-REQ-24 — Index over its memory limit:** IF the construction of an index needs more memory than its limit, THEN IndexLab shall mark the pair as `not_run` with the reason.
- **E01-REQ-25 — Rejected input:** IF an index rejects a parameter or a key, THEN IndexLab shall mark the pair as `not_run` with the reason.
- **E01-REQ-26 — Unusable data:** IF a dataset or query set is missing or altered, THEN IndexLab shall mark each pair that needs it as `not_run` with the reason.
- **E01-REQ-27 — Fingerprint per pair (OKR-1):** WHEN a pair passes and its counters are not withheld, the run summary shall record the fingerprint of that pair.
- **E01-REQ-28 — Fingerprint of the run (OKR-1):** WHEN a run ends with at least one pair fingerprint, the run summary shall record one fingerprint over all of them.
- **E01-REQ-29 — Dataset download:** WHEN a user fetches `wiki`, IndexLab shall download, verify and store the dataset.
- **E01-REQ-30 — Dataset import:** WHEN a user imports a `wiki` file from disk, IndexLab shall verify and store it as it does a download.
- **E01-REQ-31 — Checksum mismatch:** IF a dataset or query set does not match its published checksum, THEN IndexLab shall refuse it.
- **E01-REQ-32 — Refused download:** IF the server refuses the download, THEN IndexLab shall print the page to open and the import command.
- **E01-REQ-33 — Query set generation:** WHEN `wiki` is stored, IndexLab shall generate the query sets its catalog lists, with their ground truth.
- **E01-REQ-34 — Standard queries (OKR-2):** The `wiki` query sets shall draw from the distinct keys and skip keys with more than 100 matches.
- **E01-REQ-35 — B+tree:** IndexLab shall ship a B+tree with its own leaves as a baseline that uses the plugin interface.
- **E01-REQ-36 — B+tree statement (OKR-2):** The table shall state that the B+tree leaves store no position per key.
- **E01-REQ-37 — One row per parameter set:** WHEN an experiment gives an index several parameter sets, the table shall show each set as its own row.
- **E01-REQ-38 — Node statement:** WHERE an index reports node accesses, the table shall state what a node is and its size in bytes.
- **E01-REQ-39 — Standard comparison (OKR-2):** The standard experiment shall compare binary search and the B+tree at 256-byte and 4,096-byte nodes on `wiki`.
- **E01-REQ-40 — Golden counters (OKR-1):** WHEN a change is pushed, CI shall compare the counters of every shipped baseline with golden values under GCC and Clang.
- **E01-REQ-41 — Known failures in CI:** WHEN a change is pushed, CI shall check that a broken index and a crashing index end in their expected outcomes.
- **E01-REQ-42 — Oldest versions:** The documentation shall state the oldest GCC, Clang and Python versions that CI tests.
- **E01-REQ-43 — Memory warning:** IF a pair needs more memory than the machine has available, THEN IndexLab shall warn the user before the first measurement of the run.
- **E01-REQ-44 — Cost of each index:** The report shall show the size, the build time and the peak memory of each passed index in a table separate from the query results.

## Story Coverage Matrix

| Story | Chunky Vertical Slice | Requirements Covered | Binding Invariants | OKRs Moved |
| --- | --- | --- | --- | --- |
| **S1** | An author sees their index beside binary search on the small dataset, and a wrong answer is caught | E01-REQ-01, E01-REQ-02, E01-REQ-03, E01-REQ-04, E01-REQ-05, E01-REQ-06, E01-REQ-07, E01-REQ-08, E01-REQ-09, E01-REQ-10, E01-REQ-11, E01-REQ-12, E01-REQ-13, E01-REQ-14, E01-REQ-15, E01-REQ-44 | INV-1, INV-2, INV-3, INV-4, INV-5 | OKR-2, OKR-3 |
| **S2** | Every index gets an honest row, whatever goes wrong | E01-REQ-16, E01-REQ-17, E01-REQ-18, E01-REQ-19, E01-REQ-20, E01-REQ-21, E01-REQ-22, E01-REQ-23, E01-REQ-24, E01-REQ-25, E01-REQ-26, E01-REQ-27, E01-REQ-28, E01-REQ-43 | INV-4, INV-5 | OKR-1, OKR-2 |
| **S3** | An author compares on `wiki`, with the B+tree | E01-REQ-29, E01-REQ-30, E01-REQ-31, E01-REQ-32, E01-REQ-33, E01-REQ-34, E01-REQ-35, E01-REQ-36, E01-REQ-37, E01-REQ-38, E01-REQ-39 | INV-4 | OKR-2, OKR-3 |
| **S4** | CI confirms the counters on a second machine | E01-REQ-40, E01-REQ-41, E01-REQ-42 | INV-3 | OKR-1 |

## Done when

- A deliberately broken index is caught and marked as failed, with one failing query and no performance numbers (INV-1, INV-5).
- A native index, added through the plugin interface, appears in a plain table with binary search and the B+tree, with counters and time for point lookups and range queries on `wiki`.
- Two runs of the same experiment give the same counters, and CI matches the golden values on a second machine (INV-3).
- Each result file states the versions of the dataset, index and baselines (INV-4).

## Boundaries

- Non-goal: the PGM-index and RMI baselines; owner: epic-learned-baselines.
- Non-goal: `books`, `fb`, `osm`, the seeded generators, `indexlab verify` and the reference container; owner: epic-reproducible-report.
- In scope: CI on both compilers, with the 65,536-key dataset that ships with IndexLab.
- Touch point: SOSD data on Harvard Dataverse — the `wiki` key file; owner: this epic.
- Touch point: the researcher's index — code behind the plugin interface; owner: this epic.

## References

- parent — _bmad-output/initiative-indexlab/initiative-indexlab.md, section Capabilities
- prd — _bmad-output/initiative-indexlab/prd-indexlab-0-1/prd-indexlab-0-1.md, section Epic map, E01
- architecture — _bmad-output/initiative-indexlab/arch-spine-indexlab-0-1/arch-spine-indexlab-0-1.md, section Capability map
- technical design — _bmad-output/initiative-indexlab/tickets/epic-first-trusted-comparison/arch-epic-first-trusted-comparison/arch-epic-first-trusted-comparison.md
- contracts — _bmad-output/initiative-indexlab/tickets/epic-first-trusted-comparison/arch-epic-first-trusted-comparison/contract.yaml

## Notes

- Open question: OQ-4, does the Dataverse page confirm the CC0 terms of SOSD? Owner: the author, before this epic ships a dataset.
- Decision: 2026-12-24, queries on `wiki` skip keys with more than 100 matches, as SOSD does, and the dataset keeps them (AD-17).
- Decision: 2026-12-24, the technical design settles ABI signatures, result fields, batch size and B+tree node layout.
- Decision: 2026-12-24, 5 measured passes after one warm-up, and a 30-minute timeout per process. The author revisits both after the first stable run at 200 million keys (AD-21).
- Decision: 2026-12-24, no PRD for this epic. The 0.1 PRD, the architecture spine and the technical design settle its behavior, failure paths and evidence.
- Decision: 2026-12-24, four stories in one lane, because all of them change the runner, the Python package and the golden values. S1 comes first because it proves the interface and the measurement. S4 comes last because it needs a remote repository that does not exist yet, and `wiki` must not wait for it.
- Decision: 2026-12-24, the memory requirement grows with the dataset, and IndexLab warns before the first measurement (AD-13).
- Decision: 2026-12-24, index size, build time and peak memory appear in a table of their own.
- Open question: The PRD says this epic confirms in code that the interface fits a trace, a Python index and an M-tree. Suggestion: S2 confirms it with an index in plain C that uses only the ABI, the route a Python adapter takes. Trace and M-tree stay checked on paper until their releases. Owner: the author; it does not block S1.
