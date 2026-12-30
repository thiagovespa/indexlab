// tool keys clustered|uniform COUNT SEED OUT   writes a key file for the trial
// tool check KEYS                              compares both searches, window by window
// tool recover KEYS                            answers from windows moved away on purpose
// tool linear COUNT                            windows of evenly spaced keys, held in no memory
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <fstream>
#include <random>
#include <ranges>
#include <string>
#include <vector>

#include "pgm_lookup.h"

using Keys = std::vector<uint64_t>;

static Keys make(const std::string& kind, uint64_t count, uint64_t seed) {
  std::mt19937_64 random(seed);
  Keys keys;
  keys.reserve(count);
  if (kind == "uniform") {
    for (uint64_t i = 0; i < count; ++i) keys.push_back(random() >> 1);
    std::sort(keys.begin(), keys.end());
    return keys;
  }
  // Bursts: the typical gap changes every few thousand keys, 10% of the keys repeat, and
  // about one run in 100,000 is far longer than every epsilon.
  uint64_t key = 1'000'000;
  double typical = 1;
  uint64_t burst = 0;
  while (keys.size() < count) {
    if (burst-- == 0) {
      burst = 1 + random() % 8192;
      typical = std::exp2(static_cast<double>(random() % 24));
    }
    const double u = (static_cast<double>(random() >> 11) + 1) * 0x1p-53;
    key += 1 + static_cast<uint64_t>(-std::log(u) * typical);
    uint64_t copies = 1;
    if (random() % 10 == 0) copies += random() % 8;
    if (random() % 100'000 == 0) copies = 3000;
    while (copies-- > 0 && keys.size() < count) keys.push_back(key);
  }
  return keys;
}

template <size_t Epsilon>
static bool check(const Keys& keys) {
  const trial::Original<Epsilon> original(keys.begin(), keys.end());
  const trial::Instrumented<Epsilon> instrumented(keys.begin(), keys.end());
  trial::NoCounters none;
  uint64_t queries = 0, different = 0, missed = 0;
  const auto ask = [&](uint64_t key, uint64_t answer) {
    const auto a = original.search(key);
    const auto b = instrumented.search(key, none);
    ++queries;
    different += a.pos != b.pos || a.lo != b.lo || a.hi != b.hi;
    missed += answer < a.lo || answer > a.hi;
  };
  for (uint64_t i = 0; i < keys.size(); ++i) {
    if (i > 0 && keys[i] == keys[i - 1]) continue;
    ask(keys[i], i);
    if (i > 0 && keys[i] - keys[i - 1] > 1) {  // keys that are absent
      ask(keys[i] - 1, i);
      ask(keys[i - 1] + 1, i);
      ask(keys[i - 1] + (keys[i] - keys[i - 1]) / 2, i);
    }
  }
  std::printf("epsilon %3zu: %llu windows, %llu differ, %llu miss the answer, %zu segments, %zu levels\n",
              Epsilon, (unsigned long long)queries, (unsigned long long)different,
              (unsigned long long)missed, original.segments_count(), original.height());
  return different == 0;
}

template <size_t Epsilon>
static void linear(uint64_t count) {
  const auto keys = std::views::iota(uint64_t{0}, count) |
                    std::views::transform([](uint64_t i) { return i * 3; });
  const trial::Original<Epsilon> index(keys.begin(), keys.end());
  uint64_t missed = 0, asked = 0;
  for (uint64_t i = 0; i < count; i += 101, ++asked) {
    const auto window = index.search(i * 3);
    missed += i < window.lo || i > window.hi;
  }
  std::printf("epsilon %3zu: %llu of %llu windows miss, %zu segments\n", Epsilon,
              (unsigned long long)missed, (unsigned long long)asked, index.segments_count());
}

struct CountMisses : trial::NoCounters {
  uint64_t misses = 0;
  void add(size_t, uint64_t n = 1) { misses += n; }
};

static bool recover(const Keys& keys) {
  std::mt19937_64 random(1);
  CountMisses counters;
  uint64_t wrong = 0;
  const uint64_t queries = 2'000'000;
  for (uint64_t i = 0; i < queries; ++i) {
    const uint64_t key = keys[random() % keys.size()] + random() % 3 - 1;
    const uint64_t answer = std::lower_bound(keys.begin(), keys.end(), key) - keys.begin();
    const uint64_t low = random() % (keys.size() + 1);  // anywhere, and sometimes empty
    const uint64_t high = std::min<uint64_t>(keys.size(), low + random() % 200);
    wrong += answer != trial::search_window(keys, key, low, high, counters, [&](uint64_t a, uint64_t b) {
      return a + indexlab::lower_bound(keys.data() + a, b - a, key, counters);
    });
  }
  std::printf("%llu queries, %llu wrong answers, %llu misses recovered\n", (unsigned long long)queries,
              (unsigned long long)wrong, (unsigned long long)counters.misses);
  return wrong == 0;
}

int main(int argc, char** argv) {
  const std::vector<std::string> args(argv + 1, argv + argc);
  if (args.size() == 5 && args[0] == "keys") {
    const Keys keys = make(args[1], std::stoull(args[2]), std::stoull(args[3]));
    std::ofstream file(args[4], std::ios::binary);
    const uint64_t count = keys.size();
    file.write(reinterpret_cast<const char*>(&count), 8);
    file.write(reinterpret_cast<const char*>(keys.data()), static_cast<std::streamsize>(count * 8));
    return file.good() ? 0 : 1;
  }
  if (args.size() == 2 && (args[0] == "check" || args[0] == "recover")) {
    std::ifstream file(args[1], std::ios::binary);
    uint64_t count = 0;
    file.read(reinterpret_cast<char*>(&count), 8);
    Keys keys(count);
    file.read(reinterpret_cast<char*>(keys.data()), static_cast<std::streamsize>(count * 8));
    if (!file) return 1;
    while (!keys.empty() && keys.back() == UINT64_MAX) keys.pop_back();
    if (args[0] == "recover") return recover(keys) ? 0 : 1;
    const bool same[] = {check<16>(keys), check<64>(keys), check<256>(keys)};
    return same[0] && same[1] && same[2] ? 0 : 1;
  }
  if (args.size() == 2 && args[0] == "linear") {
    linear<16>(std::stoull(args[1]));
    linear<64>(std::stoull(args[1]));
    linear<256>(std::stoull(args[1]));
    return 0;
  }
  return 2;
}
