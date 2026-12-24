// Binary search that exposes the measurement: it reports the cores it may use from
// inside a lookup, waits in each lookup, and has a known size, build time and memory.
#include <indexlab/plugin.h>

#include <sched.h>

#include <chrono>
#include <fstream>
#include <thread>

template <class Counters>
class Probe {
 public:
  Probe(std::span<const uint64_t> keys, const indexlab::Params& params)
      : keys_(keys),
        cores_file_(params.get_string("cores_file", "")),
        wait_ns_(params.get_u64("wait_ns", 0)),
        memory_(params.get_u64("allocate_bytes", 0), char{1}) {
    std::this_thread::sleep_for(std::chrono::milliseconds(params.get_u64("build_ms", 0)));
  }

  uint64_t lower_bound(uint64_t key, Counters& counters) const {
    if (!cores_file_.empty()) {
      cpu_set_t set;
      sched_getaffinity(0, sizeof set, &set);
      std::ofstream file(cores_file_);
      for (int cpu = 0; cpu < CPU_SETSIZE; ++cpu) {
        if (CPU_ISSET(cpu, &set)) file << cpu << '\n';
      }
      cores_file_.clear();
    }
    if (wait_ns_ > 0) {
      const auto end = std::chrono::steady_clock::now() + std::chrono::nanoseconds(wait_ns_);
      while (std::chrono::steady_clock::now() < end) {
      }
    }
    return indexlab::lower_bound(keys_.data(), keys_.size(), key, counters);
  }

  uint64_t size_in_bytes() const { return 123'456'789; }

 private:
  std::span<const uint64_t> keys_;
  mutable std::string cores_file_;
  uint64_t wait_ns_;
  std::vector<char> memory_;
};

INDEXLAB_REGISTER(Probe, "probe", "1.0.0")
