# Author guide

This guide takes you from installation to a table that compares your own index with binary search.

## 1. Check your machine

You need:

- Linux on an x86-64 processor with AVX2 (Intel from 2013 on, AMD from 2015 on)
- Python 3.12 or later, with `venv` and `pip`
- a C++20 compiler, available as `c++`

IndexLab is tested on every change, on another machine. The oldest versions it tests are GCC 10, Clang 12 and Python 3.12.

```bash
python3 --version
c++ --version
grep -c -w avx2 /proc/cpuinfo
```

The last command prints the number of processor threads with AVX2. It must not be 0.

## 2. Install IndexLab

IndexLab is not on PyPI yet, so you install it from a copy of the repository. Replace `/path/to/indexlab` with the folder of that copy.

```bash
python3 -m venv ~/indexlab-venv
source ~/indexlab-venv/bin/activate
pip install /path/to/indexlab
```

CMake and Ninja come with it. In a new terminal, run the `source` line again before you use `indexlab`.

## 3. Write an index

Work in a folder of your own, outside the IndexLab repository.

```bash
mkdir -p ~/my-index
cd ~/my-index
```

Save this file as `my_index.cpp`:

```cpp
// A minimal index: it keeps the last key of every block of 256 keys. A lookup
// finds the block among those keys, then the position inside the block.
#include <indexlab/plugin.h>

#include <algorithm>
#include <vector>

template <class Counters>
class MyIndex {
 public:
  MyIndex(std::span<const uint64_t> keys, const indexlab::Params& params)
      : keys_(keys), block_size_(params.get_u64("block_size", 256)) {
    if (block_size_ == 0) throw indexlab::InvalidParam("block_size must be at least 1");
    for (uint64_t start = 0; start < keys.size(); start += block_size_) {
      last_keys_.push_back(keys[start + length_of_block(start) - 1]);
    }
  }

  // The position of the first key that is not smaller than `key`.
  uint64_t lower_bound(uint64_t key, Counters& counters) const {
    const uint64_t block =
        indexlab::lower_bound(last_keys_.data(), last_keys_.size(), key, counters);
    if (block == last_keys_.size()) return keys_.size();
    const uint64_t start = block * block_size_;
    return start + indexlab::lower_bound(keys_.data() + start, length_of_block(start), key, counters);
  }

  // Everything the index stores, without the keys it borrows.
  uint64_t size_in_bytes() const { return last_keys_.size() * sizeof(uint64_t); }

 private:
  uint64_t length_of_block(uint64_t start) const {
    return std::min<uint64_t>(block_size_, keys_.size() - start);
  }

  std::span<const uint64_t> keys_;
  uint64_t block_size_;
  std::vector<uint64_t> last_keys_;
};

INDEXLAB_REGISTER(MyIndex, "my_index", "1.0.0")
```

An index is a class template with three members:

| Member | What it does |
|---|---|
| Constructor | Receives the sorted keys, which may hold duplicates, and the parameters. The keys stay valid while the index exists, so you may keep the span. |
| `lower_bound` | Returns the position of the first key greater than or equal to `key`, or the number of keys when there is none. |
| `size_in_bytes` | Returns the bytes your index stores, without the keys it borrows. |

The last line gives the index its name and version. The name must equal the name in the experiment file.

## 4. Write an experiment

Save this file as `experiment.toml`, next to `my_index.cpp`:

```toml
schema_version = 1
name = "first_comparison"

[[dataset]]
name = "small_65536"
version = "1"
query_sets = [
  { name = "point_20k", version = "1" },
  { name = "range_10k", version = "1" },
]

[[index]]
name = "binary_search"

[[index]]
name = "my_index"
sources = ["my_index.cpp"]
```

`small_65536` ships with IndexLab. It has 65,536 keys, a set of 20,000 point lookups and a set of 10,000 range queries.

## 5. Run it

```bash
indexlab run experiment.toml
```

The first run also compiles IndexLab's own measurement program. The table looks like this, with other times on your machine:

```text
Experiment first_comparison

Dataset:    small_65536 version 1
Query sets: point_20k version 1, range_10k version 1
IndexLab:   0.1.0.dev0
Compiler:   c++ (Gentoo 16.2.1_p20260926 p1) 16.2.1 20260926
Flags:      -std=c++20 -O3 -march=x86-64-v3 -ffp-contract=off -fPIC

Query results
query set  index          version  params  outcome  median ns  min ns  max ns  key_comparisons  details
---------  -------------  -------  ------  -------  ---------  ------  ------  ---------------  -------
point_20k  binary_search  1.0.0    -       passed        24.6    24.5    26.3               17
point_20k  my_index       1.0.0    -       passed        23.4    21.3    26.5               18
range_10k  binary_search  1.0.0    -       passed        39.3    39.2    46.2           33.990
range_10k  my_index       1.0.0    -       passed        41.9    41.9    43.0           35.989

Cost of each index
index          version  params  size bytes  build ms  peak memory MB
-------------  -------  ------  ----------  --------  --------------
binary_search  1.0.0    -                0     0.000             5.2
my_index       1.0.0    -            2,048     0.006             5.3

Fingerprint of 2 of 2 results of the experiment:
2a0b731ec7bf61ac78ebaeae0dd9b29ba675cf881133455545c69de5395379ec

Queries are independent: an index finishes one query before it starts the next.
A range time covers finding both ends of the range. It covers no scan of the keys between them.
Times are per query, over the measured passes. Counters are averages per query, from separate runs.
Peak memory is that of the whole process, including the keys and the query sets.
```

How to read it:

- **outcome:** `passed` means that every answer of every pass was correct.
- **median ns, min ns, max ns:** nanoseconds per query over 5 measured passes, after one warm-up pass.
- **key_comparisons:** the average number of times a query was compared with a stored key. Binary search on 65,536 keys always makes 17. A range query searches for both ends, so it makes 34. A range that ends at the largest 64-bit key needs one search only, which is why the average is a little lower.
- **Fingerprint:** the same code in every run that gives the same answers and counters, also on another machine. [Fingerprints](fingerprint.md) says what goes into it.
- **size bytes, build ms, peak memory MB:** what the index costs. `size bytes` is the number your class returns.

IndexLab compiles each index twice. The timed variant has no counter code, so counting never slows the measured time.

## 6. See a wrong answer

IndexLab compares every answer with the correct one. Save this file as `broken_index.cpp`:

```cpp
// A broken index: when a key occurs more than once, it returns the last
// position of the key instead of the first.
#include <indexlab/plugin.h>

template <class Counters>
class BrokenIndex {
 public:
  BrokenIndex(std::span<const uint64_t> keys, const indexlab::Params&) : keys_(keys) {}

  uint64_t lower_bound(uint64_t key, Counters& counters) const {
    uint64_t position = indexlab::lower_bound(keys_.data(), keys_.size(), key, counters);
    while (position + 1 < keys_.size() && keys_[position + 1] == key) {
      counters.key_comparison();
      ++position;
    }
    return position;
  }

  uint64_t size_in_bytes() const { return 0; }

 private:
  std::span<const uint64_t> keys_;
};

INDEXLAB_REGISTER(BrokenIndex, "broken_index", "1.0.0")
```

Add these lines to the end of `experiment.toml`:

```toml
[[index]]
name = "broken_index"
sources = ["broken_index.cpp"]
```

Run the experiment again:

```bash
indexlab run experiment.toml
```

The table still shows binary search and `my_index`. The row of `broken_index` shows `wrong_answer` with one query that failed, and no numbers:

```text
query set  index          version  params  outcome       median ns  min ns  max ns  key_comparisons  details
-          broken_index   1.0.0    -       wrong_answer          -       -       -                -  point_20k query 95 (key 18446744073709551615): expected position 65476, got position 65535
```

A wrong answer is a result, so the command still ends with exit code 0.

Other failures work the same way. The index gets one row with its outcome and the reason, and IndexLab goes on with the next one:

| Outcome | Meaning |
|---|---|
| `wrong_answer` | One answer was wrong. |
| `crashed` | The index crashed, ended the process or returned an unexpected error. |
| `timed_out` | One process ran longer than `timeout_seconds`. |
| `build_failed` | The index did not compile or load, or its name is not the one in the experiment. The full compiler output is in `logs/`. |
| `not_run` | `invalid_param` or `unsupported_keys`: the index rejected its input. `out_of_memory`: it needed more than its limit. `low_memory`: the machine had too little memory available. `dataset_unavailable` or `query_set_unavailable`: a data file is missing or changed. |

A mistake in the experiment file itself, such as a source file that does not exist, stops the run before anything is measured.

## 7. Bring your own index

Change `my_index.cpp`, or add an `[[index]]` entry for each new index.

**Counters.** Call `counters.key_comparison()` each time your code compares the query with a stored key, separators included. `indexlab::lower_bound(keys, count, key, counters)` searches a sorted array and counts for you. Do not use `std::lower_bound`: IndexLab cannot see its comparisons.

**Counters of your own.** Declare their names, and raise them by their place in the list. The table shows them with the index name as prefix, for example `my_index_probes`. An index can have up to 16.

```cpp
static constexpr std::array<const char*, 1> counter_names = {"probes"};
// in lower_bound:
counters.add(0);
```

**Range queries.** IndexLab calls `lower_bound` for both ends. To answer ranges in another way, add this member. It returns the position of the first match and the position after the last match.

```cpp
indexlab_positions range(uint64_t low, uint64_t high, Counters& counters) const;
```

**Nodes.** If your index has nodes, say what a node is, and call `counters.node_access()` at each visit. The counter is only shown when `node_info` exists.

```cpp
indexlab::NodeInfo node_info() const { return {"a block of 256 keys", 2048}; }
```

**Parameters.** Read them in the constructor with `params.get_u64("block_size", 256)` or `params.get_string("mode", "fast")`. Each table in `params` is one configuration, with its own rows. A parameter that the constructor does not read ends in `not_run`. To reject a value, throw `indexlab::InvalidParam("why")`. To reject a dataset, throw `indexlab::UnsupportedKeys("why")`.

```toml
[[index]]
name = "my_index"
sources = ["my_index.cpp"]
params = [{ block_size = 64 }, { block_size = 1024 }]
```

**A second baseline.** IndexLab also ships a B+tree with its own copy of the keys. Measure it with small and large nodes, so that its node size does not decide the comparison. `node_bytes` is a power of two from 64 to 65536, and 256 by default.

```toml
[[index]]
name = "btree"
params = [{ node_bytes = 256 }, { node_bytes = 4096 }]
```

**No counters.** To measure time only, write a plain class instead of a template, leave out the `Counters&` arguments, and register it with `INDEXLAB_REGISTER_UNCOUNTED(MyIndex, "my_index", "1.0.0")`. Then add `counters = false` to its `[[index]]` entry.

**Other languages.** An index can be any shared library that exports the C interface in `indexlab/abi.h`. Give the command that builds it, and state the compiler and flags for the table:

```toml
[[index]]
name = "my_c_index"
sources = ["my_c_index.c"]
build_command = ["cc", "-O3", "-shared", "-fPIC", "-I{include}", "-DVARIANT_{variant}", "my_c_index.c", "-o", "{output}"]
compiler = "gcc 13.3"
compiler_flags = "-O3"
```

IndexLab runs the command in the folder of the experiment, once for each variant. It replaces `{variant}` with `timed` or `counted`, `{output}` with the file to write, and `{include}` with the folder that holds `indexlab/abi.h`. The command runs without a shell. With `counters = false` it runs for `timed` only.

**Several files.** List every `.cpp` file in `sources`. Put headers in a folder of their own and list it, as in `include_dirs = ["include"]`. IndexLab records a checksum of the sources and of every file in those folders. It does not record a header outside them. The folder must not contain the experiment file, so `"."` is not allowed.

**Rules.** Finish one query before you start the next. Start no threads in a lookup. Use no more memory than the limit: 40 bytes per key and at least 1 GB, for the keys, the queries and the index together.

## 8. Settings and files

An optional `[run]` section changes how IndexLab measures. These are the defaults, and `compiler` and `cpu` are examples:

```toml
[run]
repeats = 5            # measured passes
warmup_passes = 1
timeout_seconds = 1800 # for each process
compiler = "clang++"   # default: c++
cpu = 2                # default: the last core this process may use
```

IndexLab compiles every index of a run with the same compiler and flags, and prints both. An index with its own `build_command` is the exception: the table prints the compiler and flags you state for it, and its time also reflects that difference. Compare times only within one run.

Each run creates a folder `runs/<experiment>-<UTC time>/` where you started the command:

| Path | Holds |
|---|---|
| `summary.json` | Everything in the table |
| `results/` | One file per process, with the time of each pass, the pinned core and the versions and checksums of all inputs |
| `logs/` | Compiler commands, and what each index printed |
| `experiment.toml`, `jobs/`, `plugins/` | What was run |

Compiled indexes are kept in `~/.local/share/indexlab`. Set `INDEXLAB_HOME` to use another folder.

`indexlab build experiment.toml` only compiles, which is a quick check for compiler errors.
