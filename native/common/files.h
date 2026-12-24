// The two binary files IndexLab reads: the key file (SOSD layout) and the query
// set file. Both are little-endian, as is the only supported platform.
#pragma once

#include <indexlab/abi.h>

#include <fcntl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

#include <array>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <span>
#include <stdexcept>
#include <string>
#include <vector>

namespace indexlab::native {

static_assert(sizeof(indexlab_range_u64) == 16 && sizeof(indexlab_positions) == 16);

// A key file mapped read-only: a count, then that many sorted keys.
class KeyFile {
 public:
  explicit KeyFile(const std::string& path) {
    const int file = open(path.c_str(), O_RDONLY | O_CLOEXEC);
    struct stat info {};
    if (file < 0 || fstat(file, &info) != 0) {
      if (file >= 0) close(file);
      throw std::runtime_error("cannot open key file " + path);
    }
    size_ = static_cast<size_t>(info.st_size);
    // Populated up front, so no page fault on the keys lands in a measured interval.
    void* data = size_ < sizeof(uint64_t)
                     ? MAP_FAILED
                     : mmap(nullptr, size_, PROT_READ, MAP_SHARED | MAP_POPULATE, file, 0);
    close(file);
    if (data == MAP_FAILED) throw std::runtime_error("cannot map key file " + path);
    words_ = static_cast<const uint64_t*>(data);
    if (size_ % sizeof(uint64_t) != 0 || words_[0] != size_ / sizeof(uint64_t) - 1) {
      munmap(data, size_);
      throw std::runtime_error("size of key file does not match its count: " + path);
    }
  }
  ~KeyFile() { munmap(const_cast<uint64_t*>(words_), size_); }
  KeyFile(const KeyFile&) = delete;
  KeyFile& operator=(const KeyFile&) = delete;

  std::span<const uint64_t> keys() const { return {words_ + 1, words_[0]}; }
  std::span<const uint64_t> file_words() const { return {words_, words_[0] + 1}; }

 private:
  const uint64_t* words_ = nullptr;
  size_t size_ = 0;
};

enum class QueryKind : uint64_t { kPoint = 1, kRange = 2 };

// Queries and their ground truth, in words. A point query is a key and its answer
// a position. A range query is low then high, and its answer begin then end.
struct QuerySet {
  static constexpr char kMagic[9] = "ILQSET01";

  struct Header {
    char magic[8];
    uint64_t kind;
    uint64_t count;
    std::array<uint8_t, 32> dataset_sha256;
  };
  static_assert(sizeof(Header) == 56);

  QueryKind kind;
  uint64_t count;
  std::array<uint8_t, 32> dataset_sha256;
  std::vector<uint64_t> queries;
  std::vector<uint64_t> answers;

  uint64_t words_per_query() const { return kind == QueryKind::kPoint ? 1 : 2; }

  void write(const std::string& path) const {
    Header header{{}, static_cast<uint64_t>(kind), count, dataset_sha256};
    std::memcpy(header.magic, kMagic, sizeof header.magic);
    std::ofstream file(path, std::ios::binary | std::ios::trunc);
    file.write(reinterpret_cast<const char*>(&header), sizeof header);
    for (const auto* words : {&queries, &answers}) {
      file.write(reinterpret_cast<const char*>(words->data()),
                 static_cast<std::streamsize>(words->size() * sizeof(uint64_t)));
    }
    file.close();
    if (!file) throw std::runtime_error("cannot write query set " + path);
  }

  static QuerySet read(const std::string& path) {
    std::ifstream file(path, std::ios::binary | std::ios::ate);
    if (!file) throw std::runtime_error("cannot open query set " + path);
    const uint64_t size = static_cast<uint64_t>(file.tellg());
    file.seekg(0);
    Header header{};
    file.read(reinterpret_cast<char*>(&header), sizeof header);
    if (!file || std::memcmp(header.magic, kMagic, sizeof header.magic) != 0 ||
        (header.kind != 1 && header.kind != 2)) {
      throw std::runtime_error("not a query set file: " + path);
    }
    // Two sections (queries, answers) of `kind` words per query.
    const uint64_t bytes_per_query = 2 * header.kind * sizeof(uint64_t);
    const uint64_t body = size - sizeof header;
    if (body % bytes_per_query != 0 || body / bytes_per_query != header.count) {
      throw std::runtime_error("size of query set does not match its count: " + path);
    }
    QuerySet set{static_cast<QueryKind>(header.kind), header.count, header.dataset_sha256, {}, {}};
    for (auto* words : {&set.queries, &set.answers}) {
      words->resize(header.count * header.kind);
      file.read(reinterpret_cast<char*>(words->data()),
                static_cast<std::streamsize>(words->size() * sizeof(uint64_t)));
    }
    if (!file) throw std::runtime_error("cannot read query set " + path);
    return set;
  }
};

}  // namespace indexlab::native
