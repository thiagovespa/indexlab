// The instrumented PGM-index: the structure of the original, and a search with counters.
#include "pgm_lookup.h"

#include <array>

template <class Counters>
class Pgm {
 public:
  // Windows that missed the answer and had to grow.
  static constexpr std::array<const char*, 1> counter_names = {"window_misses"};

  Pgm(std::span<const uint64_t> keys, const indexlab::Params& params) : index_(keys, params) {}

  uint64_t lower_bound(uint64_t key, Counters& counters) const {
    return index_.lower_bound(key, [&](const auto& index, std::span<const uint64_t> keys) {
      const pgm::ApproxPos window = index.search(key, counters);
      return trial::search_window(
          keys, key, window.lo, window.hi, counters, [&](uint64_t low, uint64_t high) {
            return low + indexlab::lower_bound(keys.data() + low, high - low, key, counters);
          });
    });
  }

  indexlab::NodeInfo node_info() const { return {"one segment, whose line is followed", 16}; }
  uint64_t size_in_bytes() const { return index_.size_in_bytes(); }

 private:
  trial::AnyEpsilon<trial::Instrumented> index_;
};

INDEXLAB_REGISTER(Pgm, "pgm", "0.0.1")
