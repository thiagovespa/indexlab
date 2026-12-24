---
type: epic
title: "A report a reviewer can reproduce"
parent: "initiative-indexlab"
covers: [CAP-2, CAP-5]
okrs: [OKR-1, OKR-2, OKR-3]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5]
sources: [_bmad-output/initiative-indexlab/initiative-indexlab.md, _bmad-output/initiative-indexlab/prd-indexlab-0-1/prd-indexlab-0-1.md, _bmad-output/initiative-indexlab/arch-spine-indexlab-0-1/arch-spine-indexlab-0-1.md]
companions: [_bmad-output/initiative-indexlab/prd-indexlab-0-1/prd-indexlab-0-1.md, _bmad-output/initiative-indexlab/arch-spine-indexlab-0-1/arch-spine-indexlab-0-1.md]
after: [epic-first-trusted-comparison, epic-learned-baselines]
refined: false
risk: medium
---

# A report a reviewer can reproduce

## Description

The comparison runs on the four SOSD datasets and the seeded generators, and the report records versions, seeds and environment. This epic completes CAP-2 and CAP-5. It builds on the formats, catalog and fingerprint from E01, and on the learned baselines from E02.

## Outcome

A reviewer reproduces an author's report from the documentation alone.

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

- One person outside the project reproduces a report from the documentation alone (OKR-1 Passable).
- The index comparison of one published paper is repeated on IndexLab, and every difference is explained (OKR-2 Passable).
- The people from OKR-1 go from installation to a first report within 1 day (OKR-3 Passable).
- The report covers `books`, `fb`, `osm`, `wiki` and the synthetic datasets, and states versions, seeds and environment (INV-4).
- `indexlab verify` compares a report's fingerprint with a new run on another machine and names any pair that differs.
- OKR-4 is read on all four SOSD datasets and meets its Passable band.

## Boundaries

- Non-goal: a public gallery of reports, or any ranking by wall-clock time.
- Non-goal: SOSD datasets above 200 million keys.
- In scope: the reference container and the hosting of the reduced `books` and `osm` files.
- Touch point: SOSD data on Harvard Dataverse and Dropbox — the remaining key files; owner: this epic.

## References

- parent — _bmad-output/initiative-indexlab/initiative-indexlab.md, section Capabilities
- prd — _bmad-output/initiative-indexlab/prd-indexlab-0-1/prd-indexlab-0-1.md, section Epic map, E03
- architecture — _bmad-output/initiative-indexlab/arch-spine-indexlab-0-1/arch-spine-indexlab-0-1.md, section Capability map

## Notes

- Open question: OQ-5, which published comparison does OKR-2 repeat? Owner: the author, before this epic starts.
- Open question: OQ-6, is a smaller dataset also offered for a quick reproduction? Owner: this epic, when it starts.
- Open question: Which report formats are needed beyond JSON and a plain table? Owner: this epic, when it starts.
- Open question: OQ-4, the CC0 terms must be confirmed before the reduced files are hosted. Owner: the author.
