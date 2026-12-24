// Fixed random number algorithms, so the same seed gives the same file everywhere.
// Both follow the public-domain definitions at https://prng.di.unimi.it.
#pragma once

#include <array>
#include <bit>
#include <cstdint>

namespace indexlab::native {

class SplitMix64 {
 public:
  explicit SplitMix64(uint64_t seed) : state_(seed) {}
  uint64_t next() {
    uint64_t z = (state_ += 0x9e3779b97f4a7c15);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9;
    z = (z ^ (z >> 27)) * 0x94d049bb133111eb;
    return z ^ (z >> 31);
  }

 private:
  uint64_t state_;
};

class Xoshiro256StarStar {
 public:
  explicit Xoshiro256StarStar(const std::array<uint64_t, 4>& state) : s_(state) {}
  explicit Xoshiro256StarStar(uint64_t seed) {
    SplitMix64 seeder(seed);
    for (uint64_t& word : s_) word = seeder.next();
  }

  uint64_t next() {
    const uint64_t result = std::rotl(s_[1] * 5, 7) * 9;
    const uint64_t t = s_[1] << 17;
    s_[2] ^= s_[0];
    s_[3] ^= s_[1];
    s_[1] ^= s_[2];
    s_[0] ^= s_[3];
    s_[2] ^= t;
    s_[3] = std::rotl(s_[3], 45);
    return result;
  }

  // Maps one draw to [0, bound).
  uint64_t below(uint64_t bound) {
    return static_cast<uint64_t>((static_cast<unsigned __int128>(next()) * bound) >> 64);
  }

 private:
  std::array<uint64_t, 4> s_;
};

}  // namespace indexlab::native
