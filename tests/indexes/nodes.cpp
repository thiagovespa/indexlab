// Uses every optional member of the SDK. A range visits one node and finds both
// ends with one search and a walk.
#include <indexlab/plugin.h>

#include <nodes_config.h>

template <class Counters>
class Nodes {
 public:
  Nodes(std::span<const uint64_t> keys, const indexlab::Params&) : keys_(keys) {}

  uint64_t lower_bound(uint64_t key, Counters& counters) const {
    counters.node_access();
    return indexlab::lower_bound(keys_.data(), keys_.size(), key, counters);
  }

  indexlab_positions range(uint64_t low, uint64_t high, Counters& counters) const {
    const uint64_t begin = lower_bound(low, counters);
    uint64_t end = begin;
    while (end < keys_.size() && keys_[end] <= high) ++end;
    return {begin, end};
  }

  indexlab::NodeInfo node_info() const { return {"the whole array", kNodeBytes}; }
  uint64_t size_in_bytes() const { return 0; }

 private:
  std::span<const uint64_t> keys_;
};

INDEXLAB_REGISTER(Nodes, "nodes", "2.1.0")
