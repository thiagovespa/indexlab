---
id: 2
type: story
title: "Every index gets an honest row, whatever goes wrong"
parent: epic-first-trusted-comparison
covers: [E01-REQ-16, E01-REQ-17, E01-REQ-18, E01-REQ-19, E01-REQ-20, E01-REQ-21, E01-REQ-22, E01-REQ-23, E01-REQ-24, E01-REQ-25, E01-REQ-26, E01-REQ-27, E01-REQ-28, E01-REQ-43]
okrs: [OKR-1, OKR-2]
invariants: [INV-4, INV-5]
context: [_bmad-output/initiative-indexlab/arch-spine-indexlab-0-1/arch-spine-indexlab-0-1.md, _bmad-output/initiative-indexlab/tickets/epic-first-trusted-comparison/arch-epic-first-trusted-comparison/arch-epic-first-trusted-comparison.md, _bmad-output/initiative-indexlab/tickets/epic-first-trusted-comparison/arch-epic-first-trusted-comparison/contract.yaml]
after: [1]
refined: true
hitl: false
risk: medium
---

# Every index gets an honest row, whatever goes wrong

## Description

A comparison survives when one of its indexes fails. IndexLab, a command-line tool that measures indexes over sorted keys, already marks wrong answers. This story covers everything else that can go wrong.

**Failures:** an index may crash, hang, not compile, reject its input or need too much memory. Each case gets its own label and reason in the table, and the other indexes are still measured.

**Memory:** the memory a run needs grows with the dataset. IndexLab warns before it measures anything, so nobody waits for a run that cannot finish.

**More kinds of index:** an index in another language can bring its own build command. An index without counters is measured by time only.

**Repeatability:** each successful result gets a fingerprint, a short code that is the same when another run gives the same answers and counters.

## Requirements

- **E01-REQ-16 — Other languages:** WHERE an index has a `build_command`, IndexLab shall run that command and show the compiler and flags the experiment states.
- **E01-REQ-17 — Index without counters:** WHERE an index sets `counters = false`, the table shall show its time and state that it has no counters.
- **E01-REQ-18 — Every pair shown:** The table shall contain one row for each index configuration and dataset of the experiment.
- **E01-REQ-19 — Run continues:** IF a pair does not pass, THEN IndexLab shall measure the pairs that follow it.
- **E01-REQ-20 — Crash:** IF a runner process ends with an exit code other than 0 or without a valid result, or an index returns an unexpected error, THEN the table shall show `crashed` with the reason.
- **E01-REQ-21 — Timeout:** IF a process passes its timeout, THEN IndexLab shall stop it and show `timed_out` with the limit.
- **E01-REQ-22 — Build failure:** IF an index does not compile, does not load or reports an unexpected ABI version, variant or name, THEN the table shall show `build_failed` with the reason.
- **E01-REQ-23 — Too little memory available:** IF less memory is available than the dataset requires at the start of a pair, THEN the table shall show `not_run` with `low_memory`.
- **E01-REQ-24 — Index over its memory limit:** IF an index allocates more than its memory limit during construction, THEN the table shall show `not_run` with `out_of_memory`.
- **E01-REQ-25 — Rejected input:** IF an index rejects a parameter or a key, THEN the table shall show `not_run` with the reason.
- **E01-REQ-26 — Unusable data:** IF a dataset or query set file is missing or its checksum differs, THEN the table shall show `not_run` with the reason for each pair that needs it.
- **E01-REQ-27 — Fingerprint per pair (OKR-1):** WHEN a pair passes with its counters not withheld, the run summary shall contain its fingerprint as the contract defines it.
- **E01-REQ-28 — Fingerprint of the run (OKR-1):** WHEN a run ends with at least one fingerprint, the run summary shall contain the fingerprint over all pairs.
- **E01-REQ-43 — Memory warning:** IF a pair needs more memory than is available, THEN `indexlab run` shall name the pair, the memory needed and the memory available before the first measurement.

## Invariants & Boundaries

- Binding invariants: `INV-4` (known origin), `INV-5` (failures stay visible)
- Must not change: the golden counters, and the outcomes `passed` and `wrong_answer` from the first story.
- Not in this story: the command `indexlab verify`, which belongs to the reproducible report epic.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E01-REQ-16 | Index in plain C that uses only the ABI header. Its own command stands in for the one of another language. | A `passed` row with its stated compiler and flags | Automated test |
| E01-REQ-17 | Index without counters | Time shown, counters marked as absent, no counted process | Automated test |
| E01-REQ-18 | Experiment with one index per outcome | As many rows as pairs | Automated test |
| E01-REQ-19 | Crashing index listed before binary search | Binary search is `passed` | Automated test |
| E01-REQ-20 | Index that crashes in a lookup; one that crashes in `destroy`; one that calls `exit(0)`; one that returns an internal error | `crashed` with the signal, the exit code, `no result` or the error text | Automated test |
| E01-REQ-21 | Index that never returns, timeout of 2 seconds | `timed_out`, and no process left running | Automated test |
| E01-REQ-22 | One index for each of the five cases | `build_failed` with a different reason for each | Automated test |
| E01-REQ-23 | Simulated available memory just below and just above the limit: 1 GB for the small dataset, 8 GB for a catalog entry of 200 million keys | `not_run` with `low_memory` below, a normal run above | Automated test |
| E01-REQ-24 | On the small dataset, an index that allocates 2 GB and one that allocates 500 MB | `not_run` with `out_of_memory`; `passed` | Automated test |
| E01-REQ-25 | Misspelled parameter; index that rejects the largest key | `invalid_param` with the parameter name; `unsupported_keys` | Automated test |
| E01-REQ-26 | Each file missing, then with one byte changed | `dataset_unavailable`; `query_set_unavailable` | Automated test |
| E01-REQ-27 | The worked example of the contract; two runs; an index with unstable counters; an index without counters | The hash of the contract; equal hashes; no fingerprint; a fingerprint | Automated test |
| E01-REQ-28 | The worked example of the contract; the same experiment run twice | The hash of the contract; equal hashes | Automated test |
| E01-REQ-43 | Simulated available memory below the limit, then above it | The warning on standard error comes before any runner process starts; no warning | Automated test |
| INV-5 | One index for each outcome except `passed` | No time, counter, size, build time or memory in any of those rows | Automated test |

Verify: One experiment prints a row with the right outcome for a crashing, a hanging, a non-compiling, a parameter-rejecting and a memory-hungry index, and a `passed` row for an index without counters and for the plain C index. A second run gives the same fingerprints.

## References

- parent — _bmad-output/initiative-indexlab/tickets/epic-first-trusted-comparison/epic-first-trusted-comparison.md, section Requirements
- architecture — _bmad-output/initiative-indexlab/arch-spine-indexlab-0-1/arch-spine-indexlab-0-1.md (AD-5, AD-9, AD-10, AD-13)
- architecture — _bmad-output/initiative-indexlab/tickets/epic-first-trusted-comparison/arch-epic-first-trusted-comparison/arch-epic-first-trusted-comparison.md (AD-21, AD-25)
- contracts — _bmad-output/initiative-indexlab/tickets/epic-first-trusted-comparison/arch-epic-first-trusted-comparison/contract.yaml

## Notes

- Decision: 2026-12-24, the plain C index is the proof in code that the interface serves an index without the SDK, as a Python adapter needs.
- Story 1 stops the run on any problem but a wrong answer (IndexlabError in measure.py, _run_process). Turn those into outcomes there; the job already carries memory_limit_bytes, and the runner does not apply it yet.
