#include "generate.h"

#include <algorithm>
#include <stdexcept>

#include "random.h"

namespace indexlab::native {

std::vector<uint64_t> small_dataset(uint64_t seed) {
  constexpr uint64_t kCount = 65'536;
  constexpr uint64_t kDistinctRepeated = 500;
  Xoshiro256StarStar random(seed);
  // Shifting by 0 to 31 bits crowds the keys towards the low end, as in real data.
  const auto draw_key = [&] {
    const uint64_t shift = random.next() >> 59;
    return random.next() >> shift;
  };

  std::vector<uint64_t> keys = {0};
  keys.insert(keys.end(), 60, UINT64_MAX);
  keys.insert(keys.end(), 150, draw_key());  // more matches than any query set allows
  for (uint64_t i = 0; i < kDistinctRepeated; ++i) {
    const uint64_t copies = 2 + random.below(19);
    keys.insert(keys.end(), copies, draw_key());
  }
  while (keys.size() < kCount) keys.push_back(draw_key());
  std::sort(keys.begin(), keys.end());
  return keys;
}

namespace {

// Whether the key at `position` occurs more than `limit` times. Walks at most
// `limit` steps in total.
bool occurs_more_than(std::span<const uint64_t> keys, uint64_t position, uint64_t limit) {
  uint64_t first = position;
  uint64_t last = position;
  while (last - first < limit) {
    if (first > 0 && keys[first - 1] == keys[position]) {
      --first;
    } else if (last + 1 < keys.size() && keys[last + 1] == keys[position]) {
      ++last;
    } else {
      return false;
    }
  }
  return true;
}

}  // namespace

QuerySet generate_query_set(std::span<const uint64_t> keys, const QuerySetSpec& spec) {
  if (spec.range_width == 0 || spec.range_width > keys.size() || spec.max_matches == 0) {
    throw std::invalid_argument("range width or match limit does not fit the dataset");
  }
  const uint64_t starts = keys.size() - spec.range_width + 1;
  const auto usable = [&](uint64_t position) {
    return (position == 0 || keys[position - 1] != keys[position]) &&
           !occurs_more_than(keys, position, spec.max_matches) &&
           !occurs_more_than(keys, position + spec.range_width - 1, spec.max_matches);
  };
  // Without this check, a dataset with no usable key would draw for ever.
  uint64_t probe = 0;
  while (spec.count > 0 && probe < starts && !usable(probe)) ++probe;
  if (probe == starts) throw std::invalid_argument("no key of the dataset can be queried");

  QuerySet set{spec.kind, spec.count, {}, {}, {}};
  set.queries.reserve(spec.count * set.words_per_query());
  set.answers.reserve(spec.count * set.words_per_query());
  Xoshiro256StarStar random(spec.seed);
  while (set.answers.size() < spec.count * set.words_per_query()) {
    const uint64_t begin = random.below(starts);
    if (!usable(begin)) continue;
    set.queries.push_back(keys[begin]);
    set.answers.push_back(begin);
    if (spec.kind == QueryKind::kRange) {
      uint64_t last = begin + spec.range_width - 1;
      while (last + 1 < keys.size() && keys[last + 1] == keys[last]) ++last;
      set.queries.push_back(keys[last]);
      set.answers.push_back(last + 1);
    }
  }
  return set;
}

}  // namespace indexlab::native
