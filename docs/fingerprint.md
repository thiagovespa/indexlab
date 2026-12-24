# Fingerprints

A fingerprint is a short code for a result. Two runs that give the same answers and the same counters, from the same sources and data, have the same fingerprint, also on two machines. `indexlab run` writes it into `summary.json`.

This is fingerprint version 1.

## Fingerprint of a pair

A pair is one index configuration on one dataset. Its fingerprint is the SHA-256, as lowercase hex, of a JSON document with these fields:

| Field | Holds |
|---|---|
| `fingerprint_version` | 1 |
| `indexlab_version` | Version of IndexLab |
| `index` | `name`, `implementation`, `version`, `source_sha256`, `params` (values as strings) |
| `dataset` | `name`, `version`, `sha256` |
| `query_sets` | A list sorted by name, each with `name`, `version`, `sha256`, `answers_sha256` and `counters` |

The document is UTF-8 with its keys sorted, no whitespace, and only integers and strings as values.

- `source_sha256` is the SHA-256 of one line per file, `<sha256 hex> <relative path>` and a newline, sorted by path. The files are the sources and every file under `include_dirs`. For a baseline they are the files of its folder.
- `answers_sha256` is the SHA-256 of the answers in query order, as little-endian 64-bit integers. A range answer is its begin, then its end.
- An index without counters has no `counters` field.

Only a pair that passed has a fingerprint. A pair whose two counted runs differ has none.

## Fingerprint of a run

It is the SHA-256 of the pair fingerprints, sorted and joined with newlines. A pair without a fingerprint is left out.

## What is left out

Times, repeats, timeout, compiler, compiler flags and the machine. They change from run to run, or must not change an answer or a counter.

## Example

```json
{"dataset":{"name":"example","sha256":"3e23e8160039594a33894f6564e1b1348bbd7a0088d42c4acb73eeaed59c009d","version":"1"},"fingerprint_version":1,"index":{"implementation":"indexlab","name":"binary_search","params":{},"source_sha256":"ca978112ca1bbdcafac231b39a23dc4da786eff8147c4e72b9807785afee48bb","version":"1.0.0"},"indexlab_version":"0.1.0","query_sets":[{"answers_sha256":"35be322d094f9d154a8aba4733b8497f180353bd7ae7b0a15f90b586b549f28b","counters":{"key_comparisons":17},"name":"point_1","sha256":"2e7d2c03a9507ae265ecf5b5356885a53393a2029d241394997265a1a25aefc6","version":"1"}]}
```

| Fingerprint | Value |
|---|---|
| Of this pair | `bab5a2a5df05f8b608ab9b95868068c6cd03cd460e16f659ea15d69eea1492b1` |
| Of a run with only this pair | `77be3f3d3de5d7009e38b9af59b4865344fa514b382c9f60bc37f9c868098a15` |
