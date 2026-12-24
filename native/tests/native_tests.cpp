#define DOCTEST_CONFIG_IMPLEMENT_WITH_MAIN
#include <doctest/doctest.h>

#define INDEXLAB_COUNTED
#include <indexlab/plugin.h>

#include <algorithm>
#include <map>
#include <string>
#include <vector>

#include "../common/sha256.h"
#include "../generators/generate.h"
#include "../generators/random.h"

using namespace indexlab::native;

TEST_CASE("SplitMix64 matches the authors' C code") {
  SplitMix64 random(1234567);
  for (const uint64_t expected :
       {6457827717110365317u, 3203168211198807973u, 9817491932198370423u, 4593380528125082431u,
        16408922859458223821u}) {
    CHECK(random.next() == expected);
  }
}

TEST_CASE("xoshiro256** matches the authors' C code") {
  Xoshiro256StarStar random({1, 2, 3, 4});
  for (const uint64_t expected :
       {uint64_t{11520}, uint64_t{0}, uint64_t{1509978240}, uint64_t{1215971899390074240},
        uint64_t{1216172134540287360}, uint64_t{607988272756665600}, uint64_t{16172922978634559625u},
        uint64_t{8476171486693032832}, uint64_t{10595114339597558777u},
        uint64_t{2904607092377533576}}) {
    CHECK(random.next() == expected);
  }
}

TEST_CASE("SHA-256 matches the FIPS 180-4 examples") {
  const auto hash = [](const std::string& text) { return sha256_hex(text.data(), text.size()); };
  CHECK(hash("") == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
  CHECK(hash("abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
  CHECK(hash("abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq") ==
        "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1");
  CHECK(hash(std::string(1'000'000, 'a')) ==
        "cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0");
}

TEST_CASE("lower_bound finds the first match with a fixed number of comparisons") {
  // count -> ceil(log2(count)) + 1, worked out by hand.
  const std::map<uint64_t, uint64_t> comparisons = {{0, 0}, {1, 1},  {2, 2},  {3, 3},
                                                    {4, 3}, {5, 4},  {8, 4},  {9, 5},
                                                    {30, 6}, {256, 9}, {257, 10}, {65536, 17}};
  for (const auto& [count, expected] : comparisons) {
    std::vector<uint64_t> keys(count);
    for (uint64_t i = 0; i < count; ++i) keys[i] = 10 + i / 3 * 2;  // triples of even keys
    for (uint64_t query = 9; query < 14 + count; ++query) {
      indexlab::detail::Counters counters(0);
      const uint64_t position = indexlab::lower_bound(keys.data(), count, query, counters);
      const auto truth = std::ranges::find_if(keys, [&](uint64_t key) { return key >= query; });
      REQUIRE(position == static_cast<uint64_t>(truth - keys.begin()));
      REQUIRE(counters.key_comparisons() == expected);
    }
  }
}

TEST_CASE("Params takes decimal digits only and reports what nobody read") {
  const indexlab_param list[] = {{"good", "18446744073709551615"}, {"plus", "+5"},
                                 {"space", " 5"},  {"minus", "-5"}, {"suffix", "5k"},
                                 {"real", "5.0"},  {"hex", "0x5"},  {"empty", ""},
                                 {"big", "18446744073709551616"}};
  const indexlab::Params params(list, std::size(list));
  CHECK(params.get_u64("good", 1) == UINT64_MAX);
  CHECK(params.get_u64("absent", 7) == 7);
  CHECK(params.get_string("plus", "") == "+5");
  CHECK(params.get_string("absent", "text") == "text");
  for (const char* name : {"plus", "space", "minus", "suffix", "real", "hex", "empty"}) {
    CHECK_THROWS_AS(params.get_u64(name, 1), indexlab::InvalidParam);
  }
  CHECK_THROWS_WITH(params.reject_unread(), "unknown parameter 'big'");
  CHECK_THROWS_AS(params.get_u64("big", 1), indexlab::InvalidParam);
  CHECK_NOTHROW(params.reject_unread());
}

TEST_CASE("query sets skip crowded keys and carry the ground truth") {
  // 0 0 1 2 2 2 2 3 4 5 5
  const std::vector<uint64_t> keys = {0, 0, 1, 2, 2, 2, 2, 3, 4, 5, 5};
  const auto count = [&](uint64_t key) { return std::ranges::count(keys, key); };

  const QuerySet points = generate_query_set(keys, {QueryKind::kPoint, 2000, 1, 3, 1});
  std::map<uint64_t, int> seen;
  for (uint64_t i = 0; i < points.count; ++i) {
    ++seen[points.queries[i]];
    CHECK(points.answers[i] ==
          static_cast<uint64_t>(std::ranges::find(keys, points.queries[i]) - keys.begin()));
  }
  // Every distinct key but the crowded 2, each about 400 times in 2,000.
  CHECK(seen.size() == 5);
  CHECK_FALSE(seen.contains(2));
  for (const auto& [key, times] : seen) CHECK((times > 300 && times < 500));

  const QuerySet ranges = generate_query_set(keys, {QueryKind::kRange, 500, 1, 3, 3});
  for (uint64_t i = 0; i < ranges.count; ++i) {
    const uint64_t low = ranges.queries[2 * i];
    const uint64_t high = ranges.queries[2 * i + 1];
    CHECK((count(low) <= 3 && count(high) <= 3));
    CHECK(ranges.answers[2 * i] ==
          static_cast<uint64_t>(std::ranges::count_if(keys, [&](auto k) { return k < low; })));
    CHECK(ranges.answers[2 * i + 1] ==
          static_cast<uint64_t>(std::ranges::count_if(keys, [&](auto k) { return k <= high; })));
  }
  CHECK_THROWS(generate_query_set(keys, {QueryKind::kPoint, 1, 1, 3, 12}));
  const std::vector<uint64_t> crowded(8, 5);
  CHECK_THROWS(generate_query_set(crowded, {QueryKind::kPoint, 1, 1, 3, 1}));
}
