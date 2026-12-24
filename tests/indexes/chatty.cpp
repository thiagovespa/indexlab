// Prints to standard output, then rejects its input with a message of two lines.
#include <indexlab/plugin.h>

template <class Counters>
class Chatty {
 public:
  Chatty(std::span<const uint64_t>, const indexlab::Params&) {
    std::printf("building\n");
    throw indexlab::InvalidParam("first\nsecond");
  }
  uint64_t lower_bound(uint64_t, Counters&) const { return 0; }
  uint64_t size_in_bytes() const { return 0; }
};

INDEXLAB_REGISTER(Chatty, "chatty", "1.0.0")
