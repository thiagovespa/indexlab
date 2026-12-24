// A plain class without counters, with its own range query and node statement.
#include <indexlab/plugin.h>

#include <algorithm>

class NoCounters {
 public:
  NoCounters(std::span<const uint64_t> keys, const indexlab::Params&) : keys_(keys) {}

  uint64_t lower_bound(uint64_t key) const {
    return static_cast<uint64_t>(std::ranges::lower_bound(keys_, key) - keys_.begin());
  }
  indexlab_positions range(uint64_t low, uint64_t high) const {
    const auto end = std::ranges::upper_bound(keys_, high);
    return {lower_bound(low), static_cast<uint64_t>(end - keys_.begin())};
  }
  indexlab::NodeInfo node_info() const { return {"the whole array", 524288}; }
  uint64_t size_in_bytes() const { return 0; }

 private:
  std::span<const uint64_t> keys_;
};

INDEXLAB_REGISTER_UNCOUNTED(NoCounters, "uncounted", "1.0.0")
