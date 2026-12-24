/* Binary search in C that uses only the ABI. The build command sets NAME and VARIANT_*,
 * and can break one thing at a time. */
#include <indexlab/abi.h>

#include <stdlib.h>

#ifndef ABI_VERSION
#define ABI_VERSION INDEXLAB_ABI_VERSION
#endif
#ifndef REPORTED_NAME
#define REPORTED_NAME NAME
#endif
#ifndef COUNTER
#define COUNTER "key_comparisons"
#endif
#if defined(VARIANT_counted) && !defined(WRONG_VARIANT)
#define VARIANT INDEXLAB_VARIANT_COUNTED
#else
#define VARIANT INDEXLAB_VARIANT_TIMED
#endif

struct indexlab_index {
  indexlab_keys_u64 data;
  uint64_t comparisons;
};

static uint64_t search(indexlab_index *index, uint64_t key) {
  uint64_t begin = 0, end = index->data.count;
  while (begin < end) {
    const uint64_t middle = begin + (end - begin) / 2;
#ifdef VARIANT_counted
    ++index->comparisons;
#endif
    if (index->data.keys[middle] < key) begin = middle + 1; else end = middle;
  }
  return begin;
}

static indexlab_status point_batch(indexlab_index *index, const uint64_t *queries, uint64_t count,
                                   uint64_t *positions) {
  for (uint64_t i = 0; i < count; ++i) positions[i] = search(index, queries[i]);
  return INDEXLAB_OK;
}

static indexlab_status range_batch(indexlab_index *index, const indexlab_range_u64 *queries,
                                   uint64_t count, indexlab_positions *positions) {
  for (uint64_t i = 0; i < count; ++i) {
    positions[i].begin = search(index, queries[i].low);
    positions[i].end = queries[i].high == UINT64_MAX ? index->data.count
                                                     : search(index, queries[i].high + 1);
  }
  return INDEXLAB_OK;
}

#ifdef MISSING_SYMBOL
extern int nobody_defines_this(void);
#endif

static indexlab_status create(const void *dataset, const indexlab_param *params,
                              uint64_t param_count, indexlab_index **out) {
  (void)params;
#ifdef MISSING_SYMBOL
  if (nobody_defines_this()) return INDEXLAB_ERR_INTERNAL;
#endif
  if (param_count > 0) return INDEXLAB_ERR_INVALID_PARAM;
  *out = calloc(1, sizeof **out);
  if (*out == NULL) return INDEXLAB_ERR_OUT_OF_MEMORY;
  (*out)->data = *(const indexlab_keys_u64 *)dataset;
  return INDEXLAB_OK;
}

static void destroy(indexlab_index *index) { free(index); }
static uint64_t size_in_bytes(const indexlab_index *index) { (void)index; return 0; }
static void node_info(const indexlab_index *index, const char **description, uint64_t *bytes) {
  (void)index;
  *description = NULL;
  *bytes = 0;
}
static void counters_reset(indexlab_index *index) { index->comparisons = 0; }
static void counters_read(const indexlab_index *index, uint64_t *values) {
#ifdef VARIANT_counted
  values[0] = index->comparisons;
#else
  (void)index;
  (void)values;
#endif
}
static const char *last_error(void) { return "this index takes no parameters"; }

const indexlab_plugin *indexlab_plugin_get(void) {
  static const char *const names[] = {COUNTER};
  static const indexlab_one_dim_u64_table table = {point_batch, range_batch};
  static const indexlab_plugin plugin = {
      ABI_VERSION, VARIANT, INDEXLAB_FAMILY_ONE_DIM_U64,
#ifdef VARIANT_counted
      1,
#else
      0,
#endif
      REPORTED_NAME, "0.3", names, &table, create, destroy, size_in_bytes, node_info,
      counters_reset, counters_read, last_error};
  return &plugin;
}
