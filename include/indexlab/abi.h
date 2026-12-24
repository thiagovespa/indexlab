#ifndef INDEXLAB_ABI_H
#define INDEXLAB_ABI_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

#define INDEXLAB_ABI_VERSION 1u

typedef int32_t indexlab_status;
#define INDEXLAB_OK 0
#define INDEXLAB_ERR_INVALID_PARAM 1    /* unknown name or bad value */
#define INDEXLAB_ERR_UNSUPPORTED_KEYS 2 /* a key the index cannot hold */
#define INDEXLAB_ERR_OUT_OF_MEMORY 3
#define INDEXLAB_ERR_INTERNAL 4         /* any other failure */

#define INDEXLAB_VARIANT_TIMED 0u
#define INDEXLAB_VARIANT_COUNTED 1u

#define INDEXLAB_FAMILY_ONE_DIM_U64 1u

typedef struct indexlab_index indexlab_index; /* opaque, owned by the plugin */

typedef struct { const char *name; const char *value; } indexlab_param;

/* Dataset of the one-dimensional family. Sorted, may hold duplicates. */
typedef struct { const uint64_t *keys; uint64_t count; } indexlab_keys_u64;

typedef struct { uint64_t low; uint64_t high; } indexlab_range_u64;    /* both included */
typedef struct { uint64_t begin; uint64_t end; } indexlab_positions;   /* end excluded */

typedef struct {
  indexlab_status (*point_batch)(indexlab_index *index, const uint64_t *queries,
                                 uint64_t count, uint64_t *positions);
  indexlab_status (*range_batch)(indexlab_index *index, const indexlab_range_u64 *queries,
                                 uint64_t count, indexlab_positions *positions);
} indexlab_one_dim_u64_table;

typedef struct {
  uint32_t abi_version;
  uint32_t variant;
  uint32_t family;
  uint32_t counter_count;             /* 0 in the timed variant */
  const char *name;
  const char *version;
  const char *const *counter_names;   /* counter_count entries */
  const void *family_table;           /* indexlab_one_dim_u64_table for family 1 */

  /* dataset points to indexlab_keys_u64 for family 1, valid until destroy. */
  indexlab_status (*create)(const void *dataset, const indexlab_param *params,
                            uint64_t param_count, indexlab_index **out);
  void (*destroy)(indexlab_index *index);
  uint64_t (*size_in_bytes)(const indexlab_index *index);
  /* NULL description when the index has no nodes. */
  void (*node_info)(const indexlab_index *index, const char **description, uint64_t *bytes);
  void (*counters_reset)(indexlab_index *index);
  void (*counters_read)(const indexlab_index *index, uint64_t *values);
  const char *(*last_error)(void);    /* text for the last failed call */
} indexlab_plugin;

/* The only symbol a plugin exports. No pointer in the table is NULL. */
const indexlab_plugin *indexlab_plugin_get(void);

#ifdef __cplusplus
}
#endif
#endif
