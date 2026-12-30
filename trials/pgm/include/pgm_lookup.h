// Shared by the two PGM-index plugins of this trial: the choice of epsilon, the search in
// the predicted window, and what happens when that window misses the answer.
#ifndef TRIAL_PGM_LOOKUP_H
#define TRIAL_PGM_LOOKUP_H

#include <indexlab/plugin.h>

#include <algorithm>
#include <cstdint>
#include <memory>
#include <span>
#include <string>
#include <variant>

#include "pgm/pgm_index.hpp"

namespace trial {

// Stands in for Counters where nothing is counted.
struct NoCounters {
  void key_comparison(uint64_t = 1) {}
  void node_access(uint64_t = 1) {}
  void add(size_t, uint64_t = 1) {}
};

template <size_t Epsilon>
using Original = pgm::PGMIndex<uint64_t, Epsilon>;

// The original index with its own builder and its own segments. Only the search is
// written again, line by line, with counters. The original is not edited.
template <size_t Epsilon>
class Instrumented : public Original<Epsilon> {
  using Base = Original<Epsilon>;
  static constexpr size_t kEpsilonRecursive = 4;  // the default of the original

 public:
  using Base::Base;

  template <class Counters>
  pgm::ApproxPos search(uint64_t key, Counters& counters) const {
    counters.key_comparison();
    const uint64_t k = std::max(this->first_key, key);
    auto it = this->segments.begin() + *(this->levels_offsets.end() - 2);
    counters.node_access();
    for (int level = static_cast<int>(this->height()) - 2; level >= 0; --level) {
      const auto level_begin = this->segments.begin() + this->levels_offsets[level];
      const size_t pos = std::min<size_t>((*it)(k), std::next(it)->intercept);
      it = level_begin + PGM_SUB_EPS(pos, kEpsilonRecursive + 1);
      counters.key_comparison();
      for (; std::next(it)->key <= k; ++it) counters.key_comparison();
      counters.node_access();
    }
    const size_t pos = std::min<size_t>((*it)(k), std::next(it)->intercept);
    return {pos, PGM_SUB_EPS(pos, Epsilon), PGM_ADD_EPS(pos, Epsilon, this->n)};
  }
};

// Turns a predicted window into the first position whose key is >= `key`. `find(low, high)`
// searches one window. When the answer is outside, the window doubles until it is inside.
template <class Counters, class Find>
uint64_t search_window(std::span<const uint64_t> keys, uint64_t key, uint64_t low, uint64_t high,
                       Counters& counters, Find&& find) {
  uint64_t step = std::max<uint64_t>(high - low, 1);
  while (true) {
    const uint64_t found = find(low, high);
    if (found == low && low > 0) {
      counters.key_comparison();
      if (keys[low - 1] >= key) {
        counters.add(0);
        high = low;
        low = low > step ? low - step : 0;
        step *= 2;
        continue;
      }
    }
    if (found == high && high < keys.size()) {
      counters.key_comparison();
      if (keys[high] < key) {
        counters.add(0);
        low = high;
        high = std::min<uint64_t>(keys.size(), high + step);
        step *= 2;
        continue;
      }
    }
    return found;
  }
}

// Holds the index for the epsilon of the experiment. The original takes epsilon as a
// template parameter, so only the values listed here exist.
template <template <size_t> class Index>
class AnyEpsilon {
 public:
  AnyEpsilon(std::span<const uint64_t> keys, const indexlab::Params& params) {
    // The original reserves the largest 64-bit key, so those keys stay out of the index.
    indexed_ = keys.first(static_cast<size_t>(
        std::lower_bound(keys.begin(), keys.end(), UINT64_MAX) - keys.begin()));
    const uint64_t epsilon = params.get_u64("epsilon", 64);
    switch (epsilon) {
      case 16: index_.template emplace<Index<16>>(indexed_.begin(), indexed_.end()); break;
      case 64: index_.template emplace<Index<64>>(indexed_.begin(), indexed_.end()); break;
      case 256: index_.template emplace<Index<256>>(indexed_.begin(), indexed_.end()); break;
      default:
        throw indexlab::InvalidParam("epsilon must be 16, 64 or 256, not " +
                                     std::to_string(epsilon));
    }
  }

  // Calls `lookup(index, indexed keys)`, except where the answer needs no index.
  template <class Lookup>
  uint64_t lower_bound(uint64_t key, Lookup&& lookup) const {
    if (key == UINT64_MAX || indexed_.empty()) return indexed_.size();
    if (const auto* index = std::get_if<Index<64>>(&index_)) return lookup(*index, indexed_);
    if (const auto* index = std::get_if<Index<16>>(&index_)) return lookup(*index, indexed_);
    return lookup(*std::get_if<Index<256>>(&index_), indexed_);
  }

  uint64_t size_in_bytes() const {
    return std::visit([](const auto& index) -> uint64_t { return index.size_in_bytes(); }, index_);
  }

 private:
  std::span<const uint64_t> indexed_;
  std::variant<Index<64>, Index<16>, Index<256>> index_;
};

}  // namespace trial

#endif
