#pragma once

#include <cstdint>
#include <span>
#include <vector>

#include "../common/files.h"

namespace indexlab::native {

// The 65,536 keys of the dataset `small_65536`, sorted.
std::vector<uint64_t> small_dataset(uint64_t seed);

struct QuerySetSpec {
  QueryKind kind;
  uint64_t count;
  uint64_t seed;
  uint64_t max_matches;
  uint64_t range_width;  // keys from low to high position, both included; 1 for points
};

// Draws queries that start at the first match of a key, so every distinct key is
// equally likely, and records the drawn position as the ground truth. It searches
// nothing, so it shares no code with any index. dataset_sha256 is left to the caller.
QuerySet generate_query_set(std::span<const uint64_t> keys, const QuerySetSpec& spec);

}  // namespace indexlab::native
