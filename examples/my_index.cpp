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
