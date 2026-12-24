---
type: epic
title: "First trusted comparison"
parent: "initiative-indexlab"
covers: [CAP-1, CAP-2, CAP-3, CAP-4, CAP-5]
okrs: [OKR-1, OKR-2, OKR-3]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
sources: [_bmad-output/initiative-indexlab/initiative-indexlab.md, _bmad-output/initiative-indexlab/prd-indexlab-0-1/prd-indexlab-0-1.md, _bmad-output/initiative-indexlab/arch-spine-indexlab-0-1/arch-spine-indexlab-0-1.md]
companions: [_bmad-output/initiative-indexlab/prd-indexlab-0-1/prd-indexlab-0-1.md, _bmad-output/initiative-indexlab/arch-spine-indexlab-0-1/arch-spine-indexlab-0-1.md, _bmad-output/initiative-indexlab/tickets/epic-first-trusted-comparison/arch-epic-first-trusted-comparison/arch-epic-first-trusted-comparison.md]
after: []
refined: false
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
| OKR-1 | **Outside reproduction:** people outside the project who reproduce a report from the documentation alone | 0 | 1 | 3 | A conference artifact evaluation confirms it | Each person logs the run and every question they had to ask. Read before release. | Not sliced yet |
| OKR-2 | **Choices that hold up in review:** a published comparison repeated on IndexLab, then papers that use it | None | IndexLab repeats the index comparison of one published paper on one-dimensional indexes, and every difference from the paper is explained | In a paper by the author that uses IndexLab, no reviewer objection to datasets, baselines or cost measure is left unanswered | A paper from another group uses IndexLab | The repeated comparison, then the reviews. Passable is read before release, the rest when reviews arrive. | Not sliced yet |
| OKR-3 | **Time to a first report:** from installation to a report, for a native index that already works | Unknown | 1 day | 2 hours | 30 minutes | Timed with the people from OKR-1. Read before release. | Not sliced yet |

## Invariants

- **INV-1 — No numbers for wrong answers:** IF an index returns an answer that differs from the ground truth, THEN the report shall withhold every performance number of that index on that dataset.
- **INV-2 — Clean timing:** The harness shall measure wall-clock time only with counters and trace off.
- **INV-3 — Repeatable counters:** IF two runs of the same experiment give different counters, THEN the report shall withhold the counters and name the difference.
- **INV-4 — Known origin:** The report shall state the version of every dataset, index and baseline behind each number.
- **INV-5 — Failures stay visible:** IF an index returns a wrong answer, THEN the report shall mark that index as failed on that dataset, with one failing query as an example. The rest of the report stands.

## Done when

- A deliberately broken index is caught and marked as failed, with one failing query and no performance numbers (INV-1, INV-5).
- A native index, added through the plugin interface, appears in a plain table with binary search and the B+tree, with counters and time for point lookups and range queries on `wiki`.
- Two runs of the same experiment give the same counters, and CI matches the golden values on a second machine (INV-3).
- Each result file states the versions of the dataset, index and baselines (INV-4).

## Boundaries

- Non-goal: the PGM-index and RMI baselines; owner: epic-learned-baselines.
- Non-goal: `books`, `fb`, `osm`, the seeded generators, `indexlab verify` and the reference container; owner: epic-reproducible-report.
- In scope: CI on both compilers, with a small dataset of its own.
- Touch point: SOSD data on Harvard Dataverse — the `wiki` key file; owner: this epic.
- Touch point: the researcher's index — code behind the plugin interface; owner: this epic.

## References

- parent — _bmad-output/initiative-indexlab/initiative-indexlab.md, section Capabilities
- prd — _bmad-output/initiative-indexlab/prd-indexlab-0-1/prd-indexlab-0-1.md, section Epic map, E01
- architecture — _bmad-output/initiative-indexlab/arch-spine-indexlab-0-1/arch-spine-indexlab-0-1.md, section Capability map
- technical design — _bmad-output/initiative-indexlab/tickets/epic-first-trusted-comparison/arch-epic-first-trusted-comparison/arch-epic-first-trusted-comparison.md

## Notes

- Open question: OQ-4, does the Dataverse page confirm the CC0 terms of SOSD? Owner: the author, before this epic ships a dataset.
- Decision: 2026-12-24, queries on `wiki` skip keys with more than 100 matches, as SOSD does, and the dataset keeps them (AD-17).
- Decision: 2026-12-24, the technical design settles ABI signatures, result fields, batch size and B+tree node layout.
- Decision: 2026-12-24, 5 measured passes after one warm-up, and a 30-minute timeout per process. The author revisits both after the first stable run at 200 million keys (AD-21).
