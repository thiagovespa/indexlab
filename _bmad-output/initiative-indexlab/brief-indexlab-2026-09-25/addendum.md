---
title: "Addendum: IndexLab Product Brief"
created: 2026-11-25
updated: 2026-11-25
---

# Addendum: IndexLab Product Brief

Depth that informs the brief but belongs to downstream documents (PRD, architecture).

## Dataset and baseline canon by index family (web survey, 2026-11-25)

Context: the core pain is defending experimental choices to reviewers ("why these datasets / baselines?"). This survey records what the literature expects per family. Repository activity dates come from the GitHub API on 2026-11-25.

### 1. One-dimensional / learned indexes
- **Datasets:** SOSD (200M–800M uint32/64 keys):
  - books: Amazon sales popularity
  - fb: upsampled Facebook IDs
  - osm: OSM cell IDs
  - wiki: edit timestamps, has duplicates

  osm and fb are the hard sets. GRE adds covid, genome, libio, planet, stack, wise and history.
- **Baselines:**
  - Static: RMI, PGM, RadixSpline, binary search, B+tree/STX, ART, FAST, wormhole.
  - Updatable: ALEX, LIPP, PGM-dynamic, XIndex, FINEdex, against B+tree, ART, Masstree and HOT.
- **Suites:**
  - SOSD (github.com/learnedsystems/SOSD): last push April 2022, dormant. Data on Harvard Dataverse, doi:10.7910/DVN/JGVF9A.
  - GRE (github.com/gre4index/GRE): last push November 2022, dormant.
- **Synthetic data:** uniform, normal and lognormal keys. Workloads are read-only, read-heavy, write-heavy and range.

### 2. Metric-space indexes
- **Datasets:**
  - SISAP library: nasa (40,150 × 20-d, L2), colors (112,682 × 112-d, L2), English/Spanish dictionaries (edit distance).
  - Gutenberg: 2.18M items, edit distance.
  - CoPhIR: 1M–10M objects, 208-d; the dimensionality varies across papers.
  - LA: 1.07M 2-d points.
  - Moby words: 611K words.
  - Synthetic: 20-d, L∞.
- **Baselines:** LAESA/pivot tables, M-tree, M-index*, VP-tree, MVP-tree, GNAT, EPT, CPT, SPB-tree, PM-tree, List of Clusters. Chen et al. (PVLDB 10, 2017; ACM survey 2022, arXiv 2005.03468) is the de facto reference comparison.
- **Metrics:**
  - Distance computations per query, plus CPU time and page accesses.
  - Range queries use fixed radii at a target selectivity. kNN uses k = 1..100.
  - 500–1,000 held-out queries.
  - Intrinsic dimensionality is reported.
- **Suites:** no maintained exact-search suite. The SISAP Indexing Challenge has drifted to approximate search over embedding vectors (LAION CLIP in 2024, Sentence-BERT in 2025).

### 3. Multidimensional / spatial indexes
- **Datasets:**
  - OSM points: 100M+, regional extracts.
  - TIGER rectangles.
  - NYC Taxi, Tweets, FourSquare, Toronto3D.
  - UCR-Star (star.cs.ucr.edu) hosts hundreds of datasets.
- **Baselines:**
  - Traditional: R-tree (STR, R*), kd-tree, quadtree, grid file, Z-order/Hilbert plus B+tree.
  - Learned: Flood, LISA, ZM, RSMI, IFI, WAZI.
  - Reference implementations: Boost.Geometry, GEOS.
- **Suites:** only one-off surveys and benchmarks, with no community standard:
  - Liu et al. (VLDBJ 2024, arXiv 2405.05536)
  - arXiv 2606.19034 (2026)
  - Indexicon (arXiv 2606.04676)
  - arXiv 2512.11161
- **Synthetic data:** uniform, gaussian and lognormal/skewed data (Spider generator), with range selectivity from 0.0001% to 1%.

### 4. Approximate vector search
- **Datasets:**
  - SIFT1M, GIST1M, GloVe-25/100/200, NYTimes-256, Fashion-MNIST, Deep1B.
  - Billion-scale: BIGANN, SPACEV, Turing, Text2Image (OOD).
  - NeurIPS'23 tracks: YFCC-10M (filtered), MSMARCO/SPLADE (sparse), streaming.
  - Modern embedding sets used by VIBE.
- **Baselines:** HNSW, IVF-PQ/IVF-Flat (FAISS), DiskANN/Vamana, ScaNN, NSG, Annoy, NGT. Results are reported as recall@10 vs QPS, build time and memory.
- **Suites:**
  - ann-benchmarks: unmaintained, points to VIBE.
  - big-ann-benchmarks: active, pushed October 2026.
  - VIBE (github.com/vector-index-bench/vibe): active, pushed November 2026, 22 indexes.

### Observations
1. Maintenance is uneven. Vector search has living suites. The 1-D suites have been frozen since 2022. Metric and spatial indexes have none.
2. Dataset canons exist but are scattered (Dataverse, Zenodo, SISAP, UCR-Star). Versioned, checksummed and citable bundles with fixed queries and ground truth would add value.
3. Each family measures cost differently: distance computations (metric), node/page accesses (spatial), ns/lookup (1-D), recall-vs-QPS (ANN). Recording all of them together would be novel.
4. Synthetic generators are seldom seeded or published. Standardizing them is low-hanging fruit.
5. Metric and vector search are converging. No current suite puts exact metric baselines next to ANN baselines.

### Not verified
- Whether Flood or LISA use TIGER specifically.
- The exact 2025 SISAP dataset list.
- CoPhIR dimensionality across papers.
- Whether Sun et al. (PVLDB 2023) has a maintained repository.

### Sources
arxiv.org/pdf/1911.13014 · vldb.org/pvldb/vol15/p3004-wongkham.pdf · vldb.org/pvldb/vol16/p1992-li.pdf · vldb.org/pvldb/vol10/p1058-gao.pdf · arxiv.org/pdf/2005.03468 · arxiv.org/pdf/1707.08361 · sisap-challenges.github.io/2024/tasks/ · arxiv.org/html/2405.05536 · arxiv.org/html/2606.19034 · arxiv.org/html/2606.04676v1 · arxiv.org/html/2512.11161v1 · arxiv.org/pdf/2409.17424 · big-ann-benchmarks.com/neurips23.html · arxiv.org/html/2505.17810
