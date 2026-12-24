---
id: 4
type: story
title: "CI confirms the counters on a second machine"
parent: epic-first-trusted-comparison
covers: [E01-REQ-40, E01-REQ-41, E01-REQ-42]
okrs: [OKR-1]
invariants: [INV-3]
context: [_bmad-output/initiative-indexlab/arch-spine-indexlab-0-1/arch-spine-indexlab-0-1.md, _bmad-output/initiative-indexlab/tickets/epic-first-trusted-comparison/arch-epic-first-trusted-comparison/arch-epic-first-trusted-comparison.md, _bmad-output/initiative-indexlab/tickets/epic-first-trusted-comparison/arch-epic-first-trusted-comparison/contract.yaml]
after: [3]
refined: true
hitl: true
risk: medium
---

# CI confirms the counters on a second machine

## Description

IndexLab promises that its counters are the same on every Linux x86-64 machine. This story puts that promise under a check that runs on each pushed change, on a machine that is not the one of the author.

**What runs:** continuous integration builds IndexLab with GCC and with Clang, measures every shipped baseline on the 65,536-key dataset and compares the counters with values kept in the repository. It also confirms that a broken index and a crashing index are still caught.

**What does not run:** no time is compared, because shared machines are too noisy. The large `wiki` dataset stays out.

**What a person does:** the author creates the remote repository, chooses the CI service and connects the two. The repository has no remote today.

## Requirements

- **E01-REQ-40 — Golden counters (OKR-1):** WHEN a change is pushed, CI shall fail if a counter of a shipped baseline differs from its golden value under GCC or Clang.
- **E01-REQ-41 — Known failures in CI:** WHEN a change is pushed, CI shall fail unless the broken index ends in `wrong_answer` and the crashing index ends in `crashed`.
- **E01-REQ-42 — Oldest versions:** The documentation shall name the oldest GCC, Clang and Python versions that pass in CI.

## Invariants & Boundaries

- Binding invariants: `INV-3` (repeatable counters)
- Must not change: the golden values from the earlier stories. A difference on the CI machine is a defect to explain, not a value to update.
- CI never compares times.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E01-REQ-40 | A push without changes to counters; a push that changes one golden value | Green with both compilers; red, naming the counter and both values | Two pushes to a test branch |
| E01-REQ-41 | Both example indexes; a push in which the broken index answers correctly | Both outcomes in the CI log and green; red | Two pushes to a test branch |
| E01-REQ-42 | The CI configuration | The same versions in the documentation and in CI | Compare the two |

Verify: A pushed change turns CI green under both compilers, and a pushed change to one golden value turns it red.

## References

- parent — _bmad-output/initiative-indexlab/tickets/epic-first-trusted-comparison/epic-first-trusted-comparison.md, section Requirements
- architecture — _bmad-output/initiative-indexlab/arch-spine-indexlab-0-1/arch-spine-indexlab-0-1.md (AD-3, AD-6)
- architecture — _bmad-output/initiative-indexlab/tickets/epic-first-trusted-comparison/arch-epic-first-trusted-comparison/arch-epic-first-trusted-comparison.md (AD-24)
- contracts — _bmad-output/initiative-indexlab/tickets/epic-first-trusted-comparison/arch-epic-first-trusted-comparison/contract.yaml

## Notes

- Open question: Which CI service, and is the remote repository public from the start? Owner: the author, when this story starts.
