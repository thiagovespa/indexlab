// A static B+tree, bulk-loaded from the sorted keys. Its leaves hold their own copy of
// every key, so a lookup never reads the keys of the runner.
//
// Every node takes `node_bytes`, seen here as W = node_bytes / 8 words:
//   leaf   key count | position of its first key | up to W - 2 keys
//   inner  key count | up to W/2 - 1 separators  | up to W/2 child pointers
// A separator is the largest key of the child to its left.
#include <indexlab/plugin.h>

#include <algorithm>
#include <bit>
#include <memory>
#include <new>
#include <vector>

template <class Counters>
class BTree {
  static_assert(sizeof(uint64_t*) == sizeof(uint64_t));

 public:
  BTree(std::span<const uint64_t> keys, const indexlab::Params& params)
      : node_bytes_(params.get_u64("node_bytes", 256)), child_slot_(node_bytes_ / 16) {
    if (!std::has_single_bit(node_bytes_) || node_bytes_ < 64 || node_bytes_ > 65'536) {
      throw indexlab::InvalidParam("node_bytes must be a power of two from 64 to 65536, not " +
                                   std::to_string(node_bytes_));
    }
    const uint64_t words = node_bytes_ / sizeof(uint64_t);
    const uint64_t leaf_keys = words - 2;
    const uint64_t children = words / 2;

    // Without keys the tree is one empty leaf.
    uint64_t level_nodes = std::max<uint64_t>(1, divide_up(keys.size(), leaf_keys));
    node_count_ = level_nodes;
    for (uint64_t nodes = level_nodes; nodes > 1; ++inner_levels_) {
      nodes = divide_up(nodes, children);
      node_count_ += nodes;
    }

    const std::align_val_t alignment{node_bytes_};
    nodes_ = {static_cast<uint64_t*>(::operator new(node_count_ * node_bytes_, alignment)),
              Free{alignment}};

    // Each level is filled from left to right, so only its last node may be partly full.
    std::vector<uint64_t> largest(level_nodes);  // of each node in the level just built
    uint64_t* node = nodes_.get();
    for (uint64_t i = 0; i < level_nodes; ++i, node += words) {
      const uint64_t first = i * leaf_keys;
      const uint64_t count = std::min<uint64_t>(leaf_keys, keys.size() - first);
      node[0] = count;
      node[1] = first;
      std::copy_n(keys.data() + first, count, node + 2);
      if (count > 0) largest[i] = node[1 + count];
    }
    const uint64_t* below = nodes_.get();
    for (uint64_t level = 0; level < inner_levels_; ++level) {
      const uint64_t child_count = level_nodes;
      level_nodes = divide_up(child_count, children);
      for (uint64_t i = 0; i < level_nodes; ++i, node += words) {
        const uint64_t first = i * children;
        const uint64_t count = std::min(children, child_count - first);
        node[0] = count - 1;
        std::copy_n(largest.data() + first, count - 1, node + 1);
        for (uint64_t c = 0; c < count; ++c, below += words) {
          node[child_slot_ + c] = reinterpret_cast<uint64_t>(below);
        }
        largest[i] = largest[first + count - 1];
      }
    }
    root_ = node - words;
  }

  uint64_t lower_bound(uint64_t key, Counters& counters) const {
    const uint64_t* node = root_;
    for (uint64_t level = 0; level < inner_levels_; ++level) {
      counters.node_access();
      // The first child whose largest key is not smaller than `key` holds the first match.
      const uint64_t child = indexlab::lower_bound(node + 1, node[0], key, counters);
      node = reinterpret_cast<const uint64_t*>(node[child_slot_ + child]);
    }
    counters.node_access();
    return node[1] + indexlab::lower_bound(node + 2, node[0], key, counters);
  }

  indexlab::NodeInfo node_info() const { return {"one leaf or inner node of the tree", node_bytes_}; }
  uint64_t size_in_bytes() const { return node_count_ * node_bytes_; }

 private:
  struct Free {
    std::align_val_t alignment{};
    void operator()(uint64_t* nodes) const { ::operator delete(nodes, alignment); }
  };

  static uint64_t divide_up(uint64_t a, uint64_t b) { return (a + b - 1) / b; }

  uint64_t node_bytes_;
  uint64_t child_slot_;  // where the child pointers of an inner node start
  uint64_t inner_levels_ = 0;
  uint64_t node_count_ = 0;
  std::unique_ptr<uint64_t[], Free> nodes_;  // leaves first, the root last
  const uint64_t* root_ = nullptr;
};

INDEXLAB_REGISTER(BTree, "btree", "1.0.0")
