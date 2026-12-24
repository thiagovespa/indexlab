---
type: initiative
title: "IndexLab"
sources: [_bmad-output/initiative-indexlab/brief-indexlab-2026-09-25/brief-indexlab-2026-09-25.md]
companions: [_bmad-output/initiative-indexlab/brief-indexlab-2026-09-25/addendum.md]
---

# IndexLab

## Description

IndexLab is an open-source library with Python bindings. An index builder implements one plugin interface, runs their index against the standard setup for its family, and gets back a reproducible report and a comparison table against canonical baselines. Release 0.1 covers one-dimensional indexes. The metric family comes next and includes the M-tree and the Slim-tree.

## Outcome

Index builders can defend a new index's competitiveness with a reproducible comparison against the baselines their field expects.

## Done when

- A new one-dimensional index, added through the plugin interface, produces a report that compares it with the baselines on the canonical datasets (SOSD).
- The counters are identical when the same experiment runs on different machines (RMI is exempt, because 0.1 compares it on wall-clock time only).
- The correctness oracle confirms every answer.
- Someone outside the project can reproduce the report using only the documentation.

## References

- brief — _bmad-output/initiative-indexlab/brief-indexlab-2026-09-25/brief-indexlab-2026-09-25.md
- companion — _bmad-output/initiative-indexlab/brief-indexlab-2026-09-25/addendum.md, dataset and baseline survey

## Notes

- Open question: Capabilities and invariants are not written yet, because there is no PRD.
- Open question: How much work is an instrumented PGM-index? Nobody has estimated it, and 0.1 depends on it. For the PRD and architecture.
- Open question: How does the plugin interface guarantee identical counters across machines? Parallelism or unseeded randomness in an index would break them. For the architecture.
