// The original PGM-index, untouched. The parameter `window_search` chooses the search in the
// predicted window: `std`, as its documentation shows, or `sdk`, as the instrumented one does.
#include "pgm_lookup.h"

class PgmOriginal {
 public:
  PgmOriginal(std::span<const uint64_t> keys, const indexlab::Params& params)
      : index_(keys, params), sdk_search_(params.get_string("window_search", "std") == "sdk") {}

  uint64_t lower_bound(uint64_t key) const {
    return index_.lower_bound(key, [this, key](const auto& index, std::span<const uint64_t> keys) {
      const pgm::ApproxPos window = index.search(key);
      trial::NoCounters none;
      return trial::search_window(
          keys, key, window.lo, window.hi, none, [&](uint64_t low, uint64_t high) {
            const uint64_t* data = keys.data();
            if (sdk_search_) return low + indexlab::lower_bound(data + low, high - low, key, none);
            return static_cast<uint64_t>(std::lower_bound(data + low, data + high, key) - data);
          });
    });
  }

  uint64_t size_in_bytes() const { return index_.size_in_bytes(); }

 private:
  trial::AnyEpsilon<trial::Original> index_;
  bool sdk_search_;
};

INDEXLAB_REGISTER_UNCOUNTED(PgmOriginal, "pgm_original", "0.0.1")
