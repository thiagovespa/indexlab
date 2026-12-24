// Usage:
//   generator small-dataset SEED OUT
//   generator query-set KEYS point|range COUNT SEED MAX_MATCHES RANGE_WIDTH OUT
#include <charconv>
#include <cstdio>
#include <exception>
#include <fstream>
#include <string>
#include <string_view>
#include <vector>

#include "../common/sha256.h"
#include "generate.h"

namespace {

using namespace indexlab::native;

uint64_t number(std::string_view text) {
  uint64_t value = 0;
  const auto [end, error] = std::from_chars(text.data(), text.data() + text.size(), value);
  if (error != std::errc() || end != text.data() + text.size()) {
    throw std::invalid_argument("not an unsigned 64-bit integer: " + std::string(text));
  }
  return value;
}

void write_keys(const std::string& path, const std::vector<uint64_t>& keys) {
  std::ofstream file(path, std::ios::binary | std::ios::trunc);
  const uint64_t count = keys.size();
  file.write(reinterpret_cast<const char*>(&count), sizeof count);
  file.write(reinterpret_cast<const char*>(keys.data()),
             static_cast<std::streamsize>(count * sizeof(uint64_t)));
  file.close();
  if (!file) throw std::runtime_error("cannot write key file " + path);
}

int run(const std::vector<std::string>& args) {
  if (args.size() == 3 && args[0] == "small-dataset") {
    write_keys(args[2], small_dataset(number(args[1])));
    return 0;
  }
  if (args.size() == 8 && args[0] == "query-set" && (args[2] == "point" || args[2] == "range")) {
    const KeyFile file(args[1]);
    const QuerySetSpec spec{args[2] == "point" ? QueryKind::kPoint : QueryKind::kRange,
                            number(args[3]), number(args[4]), number(args[5]), number(args[6])};
    QuerySet set = generate_query_set(file.keys(), spec);
    Sha256 hash;
    hash.update(file.file_words().data(), file.file_words().size_bytes());
    set.dataset_sha256 = hash.digest();
    set.write(args[7]);
    return 0;
  }
  std::fprintf(stderr,
               "usage: generator small-dataset SEED OUT\n"
               "       generator query-set KEYS point|range COUNT SEED MAX_MATCHES RANGE_WIDTH OUT\n");
  return 2;
}

}  // namespace

int main(int argc, char** argv) {
  try {
    return run({argv + 1, argv + argc});
  } catch (const std::exception& error) {
    std::fprintf(stderr, "generator: %s\n", error.what());
    return 1;
  }
}
