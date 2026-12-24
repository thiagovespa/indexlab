// Binary search that adds a random number to a counter in the first lookup only,
// so point lookups differ between two runs and range queries do not.
#include <indexlab/plugin.h>

#include <random>

template <class Counters>
class Unstable {
 public:
  static constexpr std::array<const char*, 1> counter_names = {"noise"};

  Unstable(std::span<const uint64_t> keys, const indexlab::Params&) : keys_(keys) {}

  uint64_t lower_bound(uint64_t key, Counters& counters) const {
    if (!started_) {
      started_ = true;
      counters.add(0, std::random_device{}());
    }
    return indexlab::lower_bound(keys_.data(), keys_.size(), key, counters);
  }

  uint64_t size_in_bytes() const { return 0; }

 private:
  std::span<const uint64_t> keys_;
  mutable bool started_ = false;
};

INDEXLAB_REGISTER(Unstable, "unstable", "1.0.0")
