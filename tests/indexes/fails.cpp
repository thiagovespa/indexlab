// Binary search that ends in the way the parameter `fault` names.
#include <indexlab/plugin.h>

#include <unistd.h>

#include <algorithm>
#include <csignal>
#include <cstdlib>
#include <fstream>

struct Node {
  Node* previous;
  char data[248];
};

template <class Counters>
class Fails {
 public:
  Fails(std::span<const uint64_t> keys, const indexlab::Params& params)
      : keys_(keys),
        fault_(params.get_string("fault", "")),
        pid_file_(params.get_string("pid_file", "")) {
    if (fault_ == "largest_key" && keys.back() == UINT64_MAX) {
      throw indexlab::UnsupportedKeys("cannot hold the largest 64-bit key");
    }
    if (fault_ == "leak") {
      // Nobody frees these nodes when the constructor fails.
      for (;;) last_node_ = new Node{last_node_, {}};
    }
    memory_.resize(params.get_u64("allocate_bytes", 0), char{1});
  }

  ~Fails() {
    if (fault_ == "destroy") std::abort();
  }

  uint64_t lower_bound(uint64_t key, Counters& counters) const {
    if (fault_ == "crash") std::raise(SIGSEGV);
    if (fault_ == "killed") std::raise(SIGKILL);
    if (fault_ == "real_time_signal") std::raise(SIGRTMIN + 1);
    if (fault_ == "orphan") {
      const pid_t child = fork();
      if (child == 0) for (;;) pause();
      std::ofstream(pid_file_) << child << std::endl;
      std::abort();
    }
    if (fault_ == "exit_0") std::exit(0);
    if (fault_ == "exit_3") std::exit(3);
    if (fault_ == "internal") throw std::runtime_error("lost my way\nin the \xff tree");
#ifndef INDEXLAB_COUNTED
    if (fault_ == "timed_crash") std::raise(SIGSEGV);
#endif
    if (fault_ == "hang") {
      fork();
      std::ofstream(pid_file_, std::ios::app) << getpid() << std::endl;
      for (;;) pause();
    }
    return indexlab::lower_bound(keys_.data(), keys_.size(), key, counters);
  }

  uint64_t size_in_bytes() const { return memory_.size(); }

 private:
  std::span<const uint64_t> keys_;
  std::string fault_;
  std::string pid_file_;
  std::vector<char> memory_;
  Node* last_node_ = nullptr;
};

INDEXLAB_REGISTER(Fails, "fails", "3.2.1")
