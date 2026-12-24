// Binary search over the sorted keys of the runner. It stores nothing of its own.
#include <indexlab/plugin.h>

template <class Counters>
class BinarySearch {
 public:
  BinarySearch(std::span<const uint64_t> keys, const indexlab::Params&) : keys_(keys) {}

  uint64_t lower_bound(uint64_t key, Counters& counters) const {
    return indexlab::lower_bound(keys_.data(), keys_.size(), key, counters);
  }

  uint64_t size_in_bytes() const { return 0; }

 private:
  std::span<const uint64_t> keys_;
};

INDEXLAB_REGISTER(BinarySearch, "binary_search", "1.0.0")
