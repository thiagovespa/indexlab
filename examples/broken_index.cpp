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
