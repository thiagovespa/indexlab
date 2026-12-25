---
title: "An author compares on wiki with a B+tree"
ticket: 3
status: blocked
baseline_revision: "bbd0e5f256ad2f1da34b020e2b9813fb051c36d4"
blocked_at: "2026-12-25"
blocked_reason: "Harvard Dataverse is offline until about 2027-01-04. The wiki file, its checksums and its terms (OQ-4) come from there."
interactive: true
review: "medium"
---

# Result: the part of the story that does not need Dataverse

The B+tree baseline, `indexlab data fetch`, `indexlab data import` and the table statements work. `wiki` is not in the catalog, so the story is not built yet.

Harvard Dataverse is offline. Its status page (<https://support.dataverse.harvard.edu/status>, read on 2026-12-25) announces a gradual return in the week of 2027-01-04. DataCite lists the deposit as CC0 1.0 with open access. The Dataverse page itself still has to confirm that (OQ-4).

Observed on 2026-12-25, after the last edit: 138 passed with GCC 16.2.1 and 138 passed with Clang 23.1.6, on Python 3.12. An earlier edit of `tests/test_store.py` and `store.py` also passed on Python 3.14 (32 tests).

## What is left

1. The author reads the terms at <https://doi.org/10.7910/DVN/JGVF9A> and records a dated decision (OQ-4).
2. Add `wiki_ts_200M_uint64` to `catalog/catalog.toml`: version 1, zstd, 200,000,000 keys, `page_url` as above, `source_url` `https://dataverse.harvard.edu/api/access/datafile/:persistentId?persistentId=doi:10.7910/DVN/JGVF9A/SVN8PI`, `upstream_md5` `4f1402b1c476d67f77d2da4955432f7d`. The address and the MD5 come from the download script of SOSD. Add `point_10m` and `range_1m` with the counts of the ticket.
3. Run `indexlab data fetch` with 64 zeros as each `sha256`. The command checks the MD5 first, then prints the real SHA-256 of the file. Repeat for each query set.
4. Add the standard experiment (E01-REQ-39) and the guide section on datasets.
5. Free 8 GB of memory, run the experiment, check 1,000 answers per query set with `scripts/check_answers.py`, and decide on AD-21.

## Verification & AC Proof

| ID | Implementation (file:line) | Executed Test / Command | Observed Result |
| --- | --- | --- | --- |
| E01-REQ-29 | `python/indexlab/store.py:45` | `test_fetch_stores_the_dataset_and_its_query_sets`, `test_what_an_interrupted_command_leaves_is_replaced` | Stored after its checksums match. A download that is cut off leaves no file. Real download: NOT VERIFIED. |
| E01-REQ-30 | `python/indexlab/store.py:68` | `test_import_stores_the_same_files` | Same files as a download, from a compressed and an uncompressed file |
| E01-REQ-31 | `python/indexlab/store.py:145` | `test_a_changed_file_is_not_stored`, `test_a_query_set_that_differs_is_not_stored` | An error with the file name. Nothing is stored, and a verified dataset stays. |
| E01-REQ-32 | `python/indexlab/store.py:61` | `test_a_refused_download_shows_the_way_out`; the real address | Page and import command on standard error. The real server answered 403, with the same message. |
| E01-REQ-33 | `python/indexlab/store.py:176` | `test_fetch_stores_the_dataset_and_its_query_sets` | Files equal to the shipped ones, generated twice. On `wiki`: NOT VERIFIED. |
| E01-REQ-34 | `native/generators/generate.cpp:55` | `test_native_code`, case "query sets draw every distinct key equally often" | 100,000 draws: no key with 101 or 1,000 matches, 100 appears, 50 as often as 1 within 10% |
| E01-REQ-35 | `baselines/btree/btree.cpp:72` | `test_baselines_match_the_golden_counters`, `test_native_code`, `test_btree_refuses_other_node_sizes` | 4 nodes per point at 256 bytes and 2 at 4,096. 596,992 and 532,480 bytes. Same counters with both compilers, and from a separate model in Python. |
| E01-REQ-36 | `python/indexlab/table.py:16` | `test_only_the_btree_brings_its_statement` | One statement below the table, none without the B+tree |
| E01-REQ-37 | `python/indexlab/table.py:110` | `test_btree_has_one_row_per_node_size` | Two rows with their values |
| E01-REQ-38 | `python/indexlab/table.py:22` | `test_btree_has_one_row_per_node_size` | One statement per node size, with its bytes |
| E01-REQ-39 | None | None | NOT VERIFIED: waits for `wiki` |
| AD-21, OQ-4 | None | None | NOT VERIFIED: waits for the author and Dataverse |
| INV-4 | `python/indexlab/store.py:145` | `test_both_checksums_of_the_catalog_count` | Size, MD5 of the source and SHA-256 are all checked |
| OKR-2 | `baselines/btree/btree.cpp` | `test_baselines_match_the_golden_counters` | Two baselines, each with its limits stated |
| OKR-3 | None | None | NOT VERIFIED: no person has followed the guide |

**Rehearsal at scale:** 20 million synthetic keys with 10 million points and 1 million ranges, over a local server. Three `passed` rows. The B+tree with 256-byte nodes took 182 MB, as in the prototype. `check_answers.py` found 20,000 sampled answers per query set correct. 200 million keys: NOT VERIFIED.

## Review

Medium: two fresh reviewers, one for the native code and one for the Python package and the contracts. Four low findings.

- Fixed: `check_answers.py` stopped with a traceback on some wrong query sets.
- Fixed: no test covered the default node size.
- Fixed: an uncompressed download that was cut off did not show the page and the import command.
- Open: with two catalog versions of one dataset, `fetch` always takes the last, and query set files carry no version. No entry has a second version today. Solve it before adding one.

## Rulings

- Ruling: `wiki` stays out of the catalog until its file is here - a catalog without the real SHA-256 would break INV-4 - users wait for January.
- Ruling: the catalog has a new optional field `page_url` (one line in `contract.yaml`) - E01-REQ-32 needs the page, and `source_url` is the file - a rename if another name is preferred.
- Ruling: the golden counters of the B+tree are listed by name and parameters, as in `["btree node_bytes=256"]` - each node size has its own values - the CI story reads that form.
