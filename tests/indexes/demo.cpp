// Binary search with a counter of its own: two probes per lookup.
#include <indexlab/plugin.h>

template <class Counters>
class Demo {
 public:
  static constexpr std::array<const char*, 1> counter_names = {"probes"};

  Demo(std::span<const uint64_t> keys, const indexlab::Params&) : keys_(keys) {}

  uint64_t lower_bound(uint64_t key, Counters& counters) const {
    counters.add(0, 2);
    uint64_t begin = 0;
    uint64_t end = keys_.size();
    while (begin < end) {
      counters.key_comparison();
      const uint64_t middle = begin + (end - begin) / 2;
      if (keys_[middle] < key) {
        begin = middle + 1;
      } else {
        end = middle;
      }
    }
    return begin;
  }

  uint64_t size_in_bytes() const { return 0; }

 private:
  std::span<const uint64_t> keys_;
};

INDEXLAB_REGISTER(Demo, "demo", "1.0.0")
