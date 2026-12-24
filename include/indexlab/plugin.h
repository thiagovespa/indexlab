// The IndexLab plugin SDK: write an index as a C++20 class, and INDEXLAB_REGISTER
// turns it into a plugin that exports the C ABI of abi.h.
//
//   template <class Counters>
//   class MyIndex {
//    public:
//     MyIndex(std::span<const uint64_t> keys, const indexlab::Params& params);
//     uint64_t lower_bound(uint64_t key, Counters& counters) const;
//     uint64_t size_in_bytes() const;
//   };
//   INDEXLAB_REGISTER(MyIndex, "my_index", "1.0.0")
//
// Optional members:
//   indexlab_positions range(uint64_t low, uint64_t high, Counters& counters) const;
//   indexlab::NodeInfo node_info() const;                  // turns on node_accesses
//   static constexpr std::array<const char*, N> counter_names;  // raised with add(slot)
//
// An index without counters is a plain class, registered with INDEXLAB_REGISTER_UNCOUNTED.
#ifndef INDEXLAB_PLUGIN_H
#define INDEXLAB_PLUGIN_H

#include <indexlab/abi.h>

#include <array>
#include <charconv>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <exception>
#include <new>
#include <span>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

namespace indexlab {

class InvalidParam : public std::runtime_error {
 public:
  using std::runtime_error::runtime_error;
};

class UnsupportedKeys : public std::runtime_error {
 public:
  using std::runtime_error::runtime_error;
};

struct NodeInfo {
  const char* description;
  uint64_t bytes;
};

inline constexpr size_t kMaxExtraCounters = 16;

// The parameters of one index configuration. The SDK rejects every parameter
// that the constructor of the index did not read.
class Params {
 public:
  Params(const indexlab_param* params, uint64_t count)
      : params_(params, params + count), read_(count, false) {}

  // Accepts decimal digits only: no sign, no spaces, no suffix.
  uint64_t get_u64(std::string_view name, uint64_t default_value) const {
    const char* text = find(name);
    if (text == nullptr) return default_value;
    const std::string_view view(text);
    uint64_t value = 0;
    const auto [end, error] = std::from_chars(view.data(), view.data() + view.size(), value);
    if (error != std::errc() || end != view.data() + view.size()) {
      throw InvalidParam("parameter '" + std::string(name) +
                         "' is not an unsigned 64-bit integer: '" + text + "'");
    }
    return value;
  }

  std::string get_string(std::string_view name, std::string_view default_value) const {
    const char* text = find(name);
    return text == nullptr ? std::string(default_value) : std::string(text);
  }

  void reject_unread() const {
    for (size_t i = 0; i < params_.size(); ++i) {
      if (!read_[i]) {
        throw InvalidParam("unknown parameter '" + std::string(params_[i].name) + "'");
      }
    }
  }

 private:
  const char* find(std::string_view name) const {
    for (size_t i = 0; i < params_.size(); ++i) {
      if (name == params_[i].name) {
        read_[i] = true;
        return params_[i].value;
      }
    }
    return nullptr;
  }

  std::vector<indexlab_param> params_;
  mutable std::vector<bool> read_;
};

// First position whose key is >= query, or count when there is none.
// Makes ceil(log2(count)) + 1 comparisons for every query, and none when count is 0.
template <class Counters>
inline uint64_t lower_bound(const uint64_t* keys, uint64_t count, uint64_t query,
                            Counters& counters) {
  if (count == 0) return 0;
  const uint64_t* base = keys;
  while (count > 1) {
    const uint64_t half = count / 2;
    counters.key_comparison();
    base += base[half - 1] < query ? half : 0;
    count -= half;
  }
  counters.key_comparison();
  return static_cast<uint64_t>(base - keys) + (*base < query ? 1 : 0);
}

namespace detail {

// Gives a class without counters the shape the adapter expects.
template <class Index>
struct Uncounted {
  // Loose on purpose, as in Adapter.
  static constexpr bool kHasRange = requires(Index& index) {
    index.range(uint64_t{}, uint64_t{});
  } || requires { &Index::range; };
  static constexpr bool kHasNodeInfo = requires(Index& index) { index.node_info(); } ||
                                       requires { &Index::node_info; };

  template <class Counters>
  class WithCounters {
   public:
    WithCounters(std::span<const uint64_t> keys, const Params& params) : index_(keys, params) {}
    uint64_t lower_bound(uint64_t key, Counters&) const { return index_.lower_bound(key); }
    uint64_t size_in_bytes() const { return index_.size_in_bytes(); }
    indexlab_positions range(uint64_t low, uint64_t high, Counters&) const
      requires(kHasRange)
    {
      return index_.range(low, high);
    }
    NodeInfo node_info() const
      requires(kHasNodeInfo)
    {
      return index_.node_info();
    }

   private:
    Index index_;
  };
};

#ifdef INDEXLAB_COUNTED

class Counters {
 public:
  explicit Counters(size_t extra_count) : extra_count_(extra_count) {}

  void key_comparison(uint64_t n = 1) { key_comparisons_ += n; }
  void node_access(uint64_t n = 1) { node_accesses_ += n; }
  void add(size_t slot, uint64_t n = 1) {
    if (slot >= extra_count_) throw std::out_of_range("counter slot is not in counter_names");
    extra_[slot] += n;
  }

  void reset() { *this = Counters(extra_count_); }
  uint64_t key_comparisons() const { return key_comparisons_; }
  uint64_t node_accesses() const { return node_accesses_; }
  uint64_t extra(size_t slot) const { return extra_[slot]; }

 private:
  size_t extra_count_;
  uint64_t key_comparisons_ = 0;
  uint64_t node_accesses_ = 0;
  std::array<uint64_t, kMaxExtraCounters> extra_{};
};

#else

// The timed variant: every call compiles to nothing (INV-2).
class Counters {
 public:
  explicit Counters(size_t) {}
  void key_comparison(uint64_t = 1) {}
  void node_access(uint64_t = 1) {}
  void add(size_t, uint64_t = 1) {}
};

#endif

inline char last_error[1024] = "";

// Runs a call and turns every exception into a status. No exception crosses the ABI.
template <class Call>
indexlab_status guard(Call&& call) noexcept {
  const auto fail = [](indexlab_status status, const char* text) {
    std::snprintf(last_error, sizeof last_error, "%s", text);
    return status;
  };
  try {
    call();
    return INDEXLAB_OK;
  } catch (const InvalidParam& error) {
    return fail(INDEXLAB_ERR_INVALID_PARAM, error.what());
  } catch (const UnsupportedKeys& error) {
    return fail(INDEXLAB_ERR_UNSUPPORTED_KEYS, error.what());
  } catch (const std::bad_alloc&) {
    return fail(INDEXLAB_ERR_OUT_OF_MEMORY, "out of memory");
  } catch (const std::exception& error) {
    return fail(INDEXLAB_ERR_INTERNAL, error.what());
  } catch (...) {
    return fail(INDEXLAB_ERR_INTERNAL, "unknown exception");
  }
}

template <template <class> class IndexTemplate>
class Adapter {
  using Index = IndexTemplate<Counters>;

  // Loose on purpose: a member that exists with a wrong signature fails to compile
  // where it is used, instead of being ignored here.
  static constexpr bool kHasRange = requires(Index& index, Counters& counters) {
    index.range(uint64_t{}, uint64_t{}, counters);
  } || requires { &Index::range; };
  static constexpr bool kHasNodeInfo = requires(Index& index) { index.node_info(); } ||
                                       requires { &Index::node_info; };
  static constexpr size_t kExtraCounters = [] {
    if constexpr (requires { Index::counter_names; }) {
      return Index::counter_names.size();
    } else {
      return size_t{0};
    }
  }();
  static_assert(kExtraCounters <= kMaxExtraCounters, "an index declares at most 16 counters");

  struct Instance {
    Instance(std::span<const uint64_t> keys, const Params& params)
        : keys(keys), index(keys, params), counters(kExtraCounters) {}
    std::span<const uint64_t> keys;
    Index index;
    Counters counters;
  };

  static Instance* from(indexlab_index* handle) { return reinterpret_cast<Instance*>(handle); }
  static const Instance* from(const indexlab_index* handle) {
    return reinterpret_cast<const Instance*>(handle);
  }

  static indexlab_positions range(const Instance& instance, const indexlab_range_u64& query,
                                  Counters& counters) {
    if constexpr (kHasRange) {
      return instance.index.range(query.low, query.high, counters);
    } else {
      const uint64_t begin = instance.index.lower_bound(query.low, counters);
      const uint64_t end = query.high == UINT64_MAX
                               ? instance.keys.size()
                               : instance.index.lower_bound(query.high + 1, counters);
      return {begin, end};
    }
  }

  static indexlab_status point_batch(indexlab_index* handle, const uint64_t* queries,
                                     uint64_t count, uint64_t* positions) {
    return guard([&] {
      Instance& instance = *from(handle);
      for (uint64_t i = 0; i < count; ++i) {
        positions[i] = instance.index.lower_bound(queries[i], instance.counters);
      }
    });
  }

  static indexlab_status range_batch(indexlab_index* handle, const indexlab_range_u64* queries,
                                     uint64_t count, indexlab_positions* positions) {
    return guard([&] {
      Instance& instance = *from(handle);
      for (uint64_t i = 0; i < count; ++i) {
        positions[i] = range(instance, queries[i], instance.counters);
      }
    });
  }

  static indexlab_status create(const void* dataset, const indexlab_param* params,
                                uint64_t param_count, indexlab_index** out) {
    return guard([&] {
      const auto& keys = *static_cast<const indexlab_keys_u64*>(dataset);
      const Params parsed(params, param_count);
      auto* instance = new Instance(std::span<const uint64_t>(keys.keys, keys.count), parsed);
      try {
        parsed.reject_unread();
      } catch (...) {
        delete instance;
        throw;
      }
      *out = reinterpret_cast<indexlab_index*>(instance);
    });
  }

  static void destroy(indexlab_index* handle) { delete from(handle); }

  static uint64_t size_in_bytes(const indexlab_index* handle) {
    return from(handle)->index.size_in_bytes();
  }

  static void node_info(const indexlab_index* handle, const char** description,
                        uint64_t* bytes) {
    *description = nullptr;
    *bytes = 0;
    if constexpr (kHasNodeInfo) {
      const NodeInfo info = from(handle)->index.node_info();
      *description = info.description;
      *bytes = info.bytes;
    }
  }

  static const char* last_error_text() { return last_error; }

#ifdef INDEXLAB_COUNTED
  static constexpr size_t kCounterCount = 1 + (kHasNodeInfo ? 1 : 0) + kExtraCounters;

  static const char* const* counter_names(const char* index_name) {
    static std::array<std::string, kCounterCount> names;
    static std::array<const char*, kCounterCount> pointers;
    size_t next = 0;
    names[next++] = "key_comparisons";
    if constexpr (kHasNodeInfo) names[next++] = "node_accesses";
    if constexpr (kExtraCounters > 0) {
      for (const char* name : Index::counter_names) {
        names[next++] = std::string(index_name) + "_" + name;
      }
    }
    for (size_t i = 0; i < kCounterCount; ++i) pointers[i] = names[i].c_str();
    return pointers.data();
  }

  static void counters_reset(indexlab_index* handle) { from(handle)->counters.reset(); }

  static void counters_read(const indexlab_index* handle, uint64_t* values) {
    const Counters& counters = from(handle)->counters;
    *values++ = counters.key_comparisons();
    if constexpr (kHasNodeInfo) *values++ = counters.node_accesses();
    for (size_t slot = 0; slot < kExtraCounters; ++slot) *values++ = counters.extra(slot);
  }
#else
  static constexpr size_t kCounterCount = 0;

  static const char* const* counter_names(const char*) {
    static const char* const none[1] = {nullptr};
    return none;
  }
  static void counters_reset(indexlab_index*) {}
  static void counters_read(const indexlab_index*, uint64_t*) {}
#endif

 public:
  static indexlab_plugin describe(const char* name, const char* version) {
    static const indexlab_one_dim_u64_table table = {point_batch, range_batch};
    indexlab_plugin plugin{};
    plugin.abi_version = INDEXLAB_ABI_VERSION;
#ifdef INDEXLAB_COUNTED
    plugin.variant = INDEXLAB_VARIANT_COUNTED;
#else
    plugin.variant = INDEXLAB_VARIANT_TIMED;
#endif
    plugin.family = INDEXLAB_FAMILY_ONE_DIM_U64;
    plugin.counter_count = kCounterCount;
    plugin.name = name;
    plugin.version = version;
    plugin.counter_names = counter_names(name);
    plugin.family_table = &table;
    plugin.create = create;
    plugin.destroy = destroy;
    plugin.size_in_bytes = size_in_bytes;
    plugin.node_info = node_info;
    plugin.counters_reset = counters_reset;
    plugin.counters_read = counters_read;
    plugin.last_error = last_error_text;
    return plugin;
  }
};

}  // namespace detail
}  // namespace indexlab

// Class is a class template over Counters. name equals the index name in the experiment.
#define INDEXLAB_REGISTER(Class, name, version)                       \
  extern "C" const indexlab_plugin* indexlab_plugin_get(void) {       \
    static const indexlab_plugin plugin =                             \
        ::indexlab::detail::Adapter<Class>::describe(name, version);  \
    return &plugin;                                                   \
  }

// Class is not a template, and its methods take no Counters. The experiment sets
// counters = false for this index, so only the timed variant is built.
#ifdef INDEXLAB_COUNTED
#define INDEXLAB_REGISTER_UNCOUNTED(Class, name, version) \
  static_assert(false, "an index without counters needs `counters = false` in the experiment");
#else
#define INDEXLAB_REGISTER_UNCOUNTED(Class, name, version) \
  INDEXLAB_REGISTER(::indexlab::detail::Uncounted<Class>::template WithCounters, name, version)
#endif

#endif
