---
id: 3
type: story
title: "An author compares on wiki with a B+tree"
parent: epic-first-trusted-comparison
covers: [E01-REQ-29, E01-REQ-30, E01-REQ-31, E01-REQ-32, E01-REQ-33, E01-REQ-34, E01-REQ-35, E01-REQ-36, E01-REQ-37, E01-REQ-38, E01-REQ-39]
okrs: [OKR-2, OKR-3]
invariants: [INV-4]
context: [_bmad-output/initiative-indexlab/arch-spine-indexlab-0-1/arch-spine-indexlab-0-1.md, _bmad-output/initiative-indexlab/tickets/epic-first-trusted-comparison/arch-epic-first-trusted-comparison/arch-epic-first-trusted-comparison.md, _bmad-output/initiative-indexlab/tickets/epic-first-trusted-comparison/arch-epic-first-trusted-comparison/contract.yaml]
after: [2]
refined: true
hitl: true
risk: high
---

# An author compares on wiki with a B+tree

## Description

A researcher compares their index on `wiki`, a real dataset of 200 million keys that published papers use, against the two classical baselines: binary search and a B+tree.

**The data:** one command downloads `wiki`. The server may refuse automated downloads, so a second command accepts a file the researcher downloaded in a browser. IndexLab checks the file and generates the queries, always the same ones.

**The baseline:** a B+tree with its own copy of the keys, measured with small and large nodes, so nobody can say its node size was chosen to lose.

**What a person does:** the author reads the terms of the dataset on its web page, which refused an automated request. The author also frees 8 GB of memory for the full run, and decides from it whether 5 measured passes and a timeout of 30 minutes are right.

## Requirements

- **E01-REQ-29 — Dataset download:** WHEN a user runs `indexlab data fetch` for `wiki`, IndexLab shall store the verified dataset.
- **E01-REQ-30 — Dataset import:** WHEN a user runs `indexlab data import` with a file of `wiki`, IndexLab shall store the verified dataset.
- **E01-REQ-31 — Checksum mismatch:** IF the checksum of a dataset or of a generated query set differs from the catalog, THEN the command shall name the file and end with an error.
- **E01-REQ-32 — Refused download:** IF the server refuses the download, THEN the command shall print the address of the dataset page and the import command.
- **E01-REQ-33 — Query set generation:** WHEN a dataset is stored, IndexLab shall generate the query sets its catalog lists: for `wiki`, 10 million point queries and 1 million ranges of 100 keys, with their answers.
- **E01-REQ-34 — Standard queries (OKR-2):** The generator shall draw from the distinct keys, with no query key or range end that has more than 100 matches.
- **E01-REQ-35 — B+tree:** WHEN an experiment lists `btree`, IndexLab shall measure the B+tree of AD-20 with nodes of the given size.
- **E01-REQ-36 — B+tree statement (OKR-2):** WHEN the table contains the B+tree, the table shall state that its leaves store no position per key.
- **E01-REQ-37 — One row per parameter set:** WHEN an index has several parameter sets, the table shall show the parameter values in the row of each set.
- **E01-REQ-38 — Node statement:** WHERE an index reports node accesses, the table shall show what a node is and its size in bytes.
- **E01-REQ-39 — Standard comparison (OKR-2):** The package shall include the standard experiment with binary search and the B+tree at both node sizes on `wiki`.

## Invariants & Boundaries

- Binding invariants: `INV-4` (known origin)
- Must not change: the golden counters of binary search.
- Not in this story: `books`, `fb`, `osm`, synthetic generators, PGM-index and RMI.
- IndexLab does not host or redistribute `wiki`.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E01-REQ-29 | Test server with a small compressed file; then the real server | File stored after its checksum matches; an interrupted download leaves no usable file | Automated test, then one real download |
| E01-REQ-30 | The same file from disk | The same stored file as a download | Automated test |
| E01-REQ-31 | One byte changed in the dataset; a query set that does not match its checksum | An error with the file name. The bad file is not stored, and a verified dataset stays. | Automated test |
| E01-REQ-32 | Test server that answers 403 | Both printed on standard error | Automated test |
| E01-REQ-33 | `wiki` stored on two occasions | Identical files that match the checksums of the catalog | Automated test on a small dataset, then on `wiki` |
| E01-REQ-34 | Dataset with 20 distinct keys, among them keys of 1, 50, 100, 101 and 1,000 matches, and 100,000 draws | As query keys and as range ends, 101 and 1,000 never appear and 100 does. The key with 50 matches is drawn as often as a single key, within 10%. | Automated test |
| E01-REQ-35 | The small dataset at 256 and 4,096 bytes | Correct answers. Each point lookup visits 4 nodes at 256 bytes and 2 at 4,096. The size is at least 524,288 bytes. Golden counters are equal with GCC and Clang. | Automated test |
| E01-REQ-36 | Any run with the B+tree | The statement below the table | Automated test |
| E01-REQ-37 | `node_bytes` of 256 and 4,096 | Two rows with their values | Automated test |
| E01-REQ-38 | The B+tree | The statement for each node size | Automated test |
| E01-REQ-39 | `indexlab run` with that experiment | Three `passed` rows with both query sets | Full run on the machine of the author |
| AD-21 | First stable run on `wiki` | A dated decision that keeps or changes the passes and the timeout | The author reads the spread between passes |
| OQ-4 | The Dataverse page of SOSD | A dated decision with the terms the page states | The author reads the page |

Verify: On the machine of the author, the standard experiment with the example index added prints four `passed` rows on `wiki`, with counters and time for point lookups and range queries. The B+tree matches its golden counters on the small dataset with GCC and Clang.

## References

- parent — _bmad-output/initiative-indexlab/tickets/epic-first-trusted-comparison/epic-first-trusted-comparison.md, section Requirements
- architecture — _bmad-output/initiative-indexlab/arch-spine-indexlab-0-1/arch-spine-indexlab-0-1.md (AD-4, AD-8, AD-12, AD-13)
- architecture — _bmad-output/initiative-indexlab/tickets/epic-first-trusted-comparison/arch-epic-first-trusted-comparison/arch-epic-first-trusted-comparison.md (AD-16, AD-17, AD-20, AD-21, AD-22, AD-24)
- contracts — _bmad-output/initiative-indexlab/tickets/epic-first-trusted-comparison/arch-epic-first-trusted-comparison/contract.yaml

## Notes

- Extra check for the high risk: a separate script that shares no code with IndexLab recomputes the answers of 1,000 random `wiki` queries.
- Open question: OQ-4, does the Dataverse page confirm the CC0 terms of SOSD? Owner: the author, before this story is done.
