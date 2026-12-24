// The measurement process: one index configuration, one dataset, one variant.
// Usage: runner JOB. It writes the process result named in the job and exits with 0
// when the index passed or gave a wrong answer. Any other end leaves no result.
#include <dlfcn.h>
#include <sched.h>

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <exception>
#include <filesystem>
#include <fstream>
#include <optional>
#include <span>
#include <stdexcept>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include <indexlab/abi.h>
#include <nlohmann/json.hpp>

#include "../common/files.h"
#include "../common/sha256.h"

namespace {

using indexlab::native::KeyFile;
using indexlab::native::QueryKind;
using indexlab::native::QuerySet;
using nlohmann::json;

uint64_t now_ns() {
  const auto now = std::chrono::steady_clock::now().time_since_epoch();
  return static_cast<uint64_t>(std::chrono::duration_cast<std::chrono::nanoseconds>(now).count());
}

void pin_to(int cpu) {
  cpu_set_t set;
  CPU_ZERO(&set);
  if (cpu < 0 || cpu >= CPU_SETSIZE) throw std::runtime_error("no such core: " + std::to_string(cpu));
  CPU_SET(cpu, &set);
  if (sched_setaffinity(0, sizeof set, &set) != 0) {
    throw std::runtime_error("cannot pin to core " + std::to_string(cpu));
  }
}

// Peak resident memory of this process. getrusage would also carry the peak of the
// Python process that started this one, because Linux keeps it across exec.
uint64_t peak_rss_bytes() {
  std::ifstream status("/proc/self/status");
  std::string word;
  while (status >> word) {
    uint64_t kibibytes = 0;
    if (word == "VmHWM:" && status >> kibibytes) return kibibytes * 1024;
  }
  throw std::runtime_error("no VmHWM in /proc/self/status");
}

const indexlab_plugin* load_plugin(const std::string& path, const std::string& name,
                                   uint32_t variant) {
  void* library = dlopen(path.c_str(), RTLD_NOW | RTLD_LOCAL);
  if (library == nullptr) throw std::runtime_error(std::string("cannot load plugin: ") + dlerror());
  const auto get = reinterpret_cast<decltype(&indexlab_plugin_get)>(
      dlsym(library, "indexlab_plugin_get"));
  if (get == nullptr) throw std::runtime_error("plugin does not export indexlab_plugin_get");
  const indexlab_plugin& plugin = *get();
  if (plugin.abi_version != INDEXLAB_ABI_VERSION) {
    throw std::runtime_error("plugin has ABI version " + std::to_string(plugin.abi_version) +
                             ", expected " + std::to_string(INDEXLAB_ABI_VERSION));
  }
  if (plugin.family != INDEXLAB_FAMILY_ONE_DIM_U64) throw std::runtime_error("unknown index family");
  if (plugin.variant != variant) throw std::runtime_error("plugin is not the requested variant");
  if (plugin.name != name) {
    throw std::runtime_error("plugin is named '" + std::string(plugin.name) +
                             "', but the experiment names it '" + name + "'");
  }
  return &plugin;
}

// The index under test, built from the keys of the runner.
class LoadedIndex {
 public:
  LoadedIndex(const indexlab_plugin& plugin, std::span<const uint64_t> keys, const json& params)
      : plugin_(plugin) {
    const indexlab_keys_u64 dataset{keys.data(), keys.size()};
    std::vector<std::pair<std::string, std::string>> texts;
    for (const json& param : params) texts.emplace_back(param.at("name"), param.at("value"));
    std::vector<indexlab_param> list;
    for (const auto& [name, value] : texts) list.push_back({name.c_str(), value.c_str()});

    const uint64_t start = now_ns();
    const indexlab_status status = plugin.create(&dataset, list.data(), list.size(), &handle_);
    build_ns_ = now_ns() - start;
    check(status, "create");
  }
  ~LoadedIndex() {
    if (handle_ != nullptr) plugin_.destroy(handle_);
  }
  LoadedIndex(const LoadedIndex&) = delete;
  LoadedIndex& operator=(const LoadedIndex&) = delete;

  uint64_t build_ns() const { return build_ns_; }
  uint64_t size_in_bytes() const { return plugin_.size_in_bytes(handle_); }

  std::optional<json> node() const {
    const char* description = nullptr;
    uint64_t bytes = 0;
    plugin_.node_info(handle_, &description, &bytes);
    if (description == nullptr) return std::nullopt;
    return json{{"description", description}, {"bytes", bytes}};
  }

  // Answers the whole query set in one call and returns the time of that call (AD-18).
  uint64_t pass(const QuerySet& set, std::vector<uint64_t>& answers) {
    const auto& table = *static_cast<const indexlab_one_dim_u64_table*>(plugin_.family_table);
    indexlab_status status = INDEXLAB_OK;
    uint64_t start = 0;
    uint64_t stop = 0;
    if (set.kind == QueryKind::kPoint) {
      start = now_ns();
      status = table.point_batch(handle_, set.queries.data(), set.count, answers.data());
      stop = now_ns();
    } else {
      const auto* queries = reinterpret_cast<const indexlab_range_u64*>(set.queries.data());
      auto* positions = reinterpret_cast<indexlab_positions*>(answers.data());
      start = now_ns();
      status = table.range_batch(handle_, queries, set.count, positions);
      stop = now_ns();
    }
    check(status, "a query batch");
    return stop - start;
  }

  void reset_counters() { plugin_.counters_reset(handle_); }

  json counters() const {
    std::vector<uint64_t> values(plugin_.counter_count);
    plugin_.counters_read(handle_, values.data());
    json named = json::object();
    for (size_t i = 0; i < values.size(); ++i) named[plugin_.counter_names[i]] = values[i];
    return named;
  }

 private:
  void check(indexlab_status status, std::string_view call) const {
    if (status != INDEXLAB_OK) {
      throw std::runtime_error("index returned error " + std::to_string(status) + " from " +
                               std::string(call) + ": " + plugin_.last_error());
    }
  }

  const indexlab_plugin& plugin_;
  indexlab_index* handle_ = nullptr;
  uint64_t build_ns_ = 0;
};

// The first query whose answer differs from the ground truth.
std::optional<json> first_failure(const std::string& name, const QuerySet& set,
                                  const std::vector<uint64_t>& answers) {
  const auto [expected, actual] = std::ranges::mismatch(set.answers, answers);
  if (expected == set.answers.end()) return std::nullopt;
  const uint64_t words = set.words_per_query();
  const uint64_t index = static_cast<uint64_t>(expected - set.answers.begin()) / words;
  const auto slice = [&](const std::vector<uint64_t>& values) {
    const auto first = values.begin() + static_cast<std::ptrdiff_t>(index * words);
    return std::vector<uint64_t>(first, first + static_cast<std::ptrdiff_t>(words));
  };
  return json{{"query_set", name},
              {"query_index", index},
              {"query", slice(set.queries)},
              {"expected", slice(set.answers)},
              {"actual", slice(answers)}};
}

struct Outcome {
  json query_sets = json::array();
  std::optional<json> failing_query;
};

Outcome measure(LoadedIndex& index, const std::vector<std::pair<std::string, QuerySet>>& sets,
                bool counted, uint64_t warmup_passes, uint64_t repeats) {
  Outcome outcome;
  for (const auto& [name, set] : sets) {
    std::vector<uint64_t> answers(set.answers.size());
    std::vector<uint64_t> pass_ns;
    json counters;
    for (uint64_t pass = 0; pass < warmup_passes + repeats; ++pass) {
      // No position is this large, so a query the index skips cannot pass (AD-19).
      std::ranges::fill(answers, UINT64_MAX);
      if (counted) index.reset_counters();
      const uint64_t elapsed = index.pass(set, answers);
      if (counted) counters = index.counters();
      if (pass >= warmup_passes) pass_ns.push_back(elapsed);
      outcome.failing_query = first_failure(name, set, answers);
      if (outcome.failing_query) return outcome;
    }
    json result = {
        {"name", name},
        {"count", set.count},
        {"answers_sha256",
         indexlab::native::sha256_hex(answers.data(), answers.size() * sizeof(uint64_t))}};
    if (counted) {
      result["counters"] = counters;
    } else {
      result["pass_ns"] = pass_ns;
    }
    outcome.query_sets.push_back(result);
  }
  return outcome;
}

void write_result(const std::string& path, const json& result) {
  const std::string temporary = path + ".tmp";
  std::ofstream file(temporary, std::ios::trunc);
  file << result.dump(2) << '\n';
  file.close();
  if (!file) throw std::runtime_error("cannot write " + temporary);
  std::filesystem::rename(temporary, path);
}

void run(const std::string& job_path) {
  std::ifstream job_file(job_path);
  const json job = json::parse(job_file);
  if (job.at("schema_version") != 1) throw std::runtime_error("unknown job schema version");
  const bool counted = job.at("variant") == "counted";
  const uint64_t warmup_passes = job.at("warmup_passes");
  const uint64_t repeats = job.at("repeats");
  if (repeats == 0) throw std::runtime_error("a job needs at least one measured pass");
  if (counted && (warmup_passes != 0 || repeats != 1)) {
    throw std::runtime_error("a counted process makes one pass");
  }

  const KeyFile keys(job.at("dataset_path"));
  std::vector<std::pair<std::string, QuerySet>> sets;
  const std::string dataset_sha256 = job.at("dataset_sha256");
  for (const json& entry : job.at("query_sets")) {
    const std::string path = entry.at("path");
    QuerySet set = QuerySet::read(path);
    if (indexlab::native::to_hex(set.dataset_sha256) != dataset_sha256) {
      throw std::runtime_error("query set belongs to another dataset: " + path);
    }
    sets.emplace_back(entry.at("name"), std::move(set));
  }
  const int cpu = job.at("cpu");
  pin_to(cpu);

  const indexlab_plugin& plugin =
      *load_plugin(job.at("plugin_path"), job.at("index").at("name"),
                   counted ? INDEXLAB_VARIANT_COUNTED : INDEXLAB_VARIANT_TIMED);

  json result = {{"schema_version", 1},
                 {"variant", job.at("variant")},
                 {"index", job.at("index")},
                 {"cpu", cpu},
                 {"warmup_passes", warmup_passes},
                 {"origin", job.at("origin")}};
  result["index"]["version"] = plugin.version;
  {
    LoadedIndex index(plugin, keys.keys(), job.at("params"));
    if (const auto node = index.node()) result["node"] = *node;
    Outcome outcome = measure(index, sets, counted, warmup_passes, repeats);
    if (outcome.failing_query) {
      result["outcome"] = "wrong_answer";
      result["failing_query"] = *outcome.failing_query;
    } else {
      result["outcome"] = "passed";
      result["size_in_bytes"] = index.size_in_bytes();
      if (!counted) result["build_ns"] = index.build_ns();
      result["peak_rss_bytes"] = peak_rss_bytes();
      result["query_sets"] = outcome.query_sets;
    }
  }
  write_result(job.at("result_path"), result);
}

}  // namespace

int main(int argc, char** argv) {
  if (argc != 2) {
    std::fprintf(stderr, "usage: runner JOB\n");
    return 2;
  }
  try {
    run(argv[1]);
    return 0;
  } catch (const std::exception& error) {
    // What the index printed comes first in the log, and the reason last.
    std::fflush(stdout);
    std::fprintf(stderr, "runner: %s\n", error.what());
    return 1;
  }
}
