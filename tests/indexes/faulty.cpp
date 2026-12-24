// Binary search that goes wrong in one way, chosen by the parameter `fault`.
#include <indexlab/plugin.h>

#include <cstring>

namespace {

template <class Counters>
class Faulty {
 public:
  Faulty(std::span<const uint64_t> keys, const indexlab::Params& params)
      : keys_(keys),
        fault_(params.get_string("fault", "")),
        key_(params.get_u64("key", 0)),
        first_wrong_(params.get_u64("first_wrong_lookup", UINT64_MAX)),
        last_wrong_(params.get_u64("last_wrong_lookup", UINT64_MAX)) {}

  uint64_t lower_bound(uint64_t key, Counters& counters) const {
    const uint64_t position = indexlab::lower_bound(keys_.data(), keys_.size(), key, counters);
    const uint64_t lookup = lookups_++;
    bool wrong = false;
    if (fault_ == "pass") wrong = lookup >= first_wrong_ && lookup <= last_wrong_;
    if (fault_ == "query") wrong = key == key_;
#ifdef INDEXLAB_COUNTED
    if (fault_ == "counted") wrong = true;
#endif
    return wrong ? position + 1 : position;
  }

  uint64_t size_in_bytes() const { return 0; }

 private:
  std::span<const uint64_t> keys_;
  std::string fault_;
  uint64_t key_;
  uint64_t first_wrong_;
  uint64_t last_wrong_;
  mutable uint64_t lookups_ = 0;
};

// Wraps the generated table, because the SDK itself always writes every answer.
indexlab_one_dim_u64_table original;
bool silent = false;
uint64_t batches = 0;

indexlab_status (*original_create)(const void*, const indexlab_param*, uint64_t, indexlab_index**);

indexlab_status create(const void* dataset, const indexlab_param* params, uint64_t count,
                       indexlab_index** out) {
  for (uint64_t i = 0; i < count; ++i) {
    if (std::strcmp(params[i].value, "silent") == 0) silent = true;
  }
  return original_create(dataset, params, count, out);
}

indexlab_status point_batch(indexlab_index* index, const uint64_t* queries, uint64_t count,
                            uint64_t* positions) {
  if (silent && batches++ > 0) return INDEXLAB_OK;
  return original.point_batch(index, queries, count, positions);
}

}  // namespace

extern "C" const indexlab_plugin* indexlab_plugin_get(void) {
  static indexlab_plugin plugin =
      indexlab::detail::Adapter<Faulty>::describe("faulty", "1.0.0");
  static indexlab_one_dim_u64_table table;
  original = *static_cast<const indexlab_one_dim_u64_table*>(plugin.family_table);
  table = {point_batch, original.range_batch};
  original_create = plugin.create;
  plugin.create = create;
  plugin.family_table = &table;
  return &plugin;
}
