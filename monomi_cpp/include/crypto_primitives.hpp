#pragma once

#include <cstdint>
#include <string>
#include <vector>
#include <iostream>
#include <sstream>
#include <iomanip>
#include <stdexcept>
#include <random>
#include <algorithm>

namespace monomi {

// Fast integer representation for Homomorphic Paillier computations
// Uses 128-bit unsigned / double-word arithmetic for simulated Paillier operations
class BigIntSim {
public:
    uint64_t high;
    uint64_t low;

    BigIntSim(uint64_t l = 0, uint64_t h = 0) : high(h), low(l) {}

    static BigIntSim from_int(int64_t val) {
        return BigIntSim(static_cast<uint64_t>(val), val < 0 ? ~0ULL : 0ULL);
    }

    std::string to_hex() const {
        std::stringstream ss;
        if (high > 0) {
            ss << std::hex << high << std::setfill('0') << std::setw(16) << low;
        } else {
            ss << std::hex << low;
        }
        return ss.str();
    }

    static BigIntSim from_hex(const std::string& hex_str) {
        if (hex_str.empty()) return BigIntSim(0, 0);
        if (hex_str.length() <= 16) {
            return BigIntSim(std::stoull(hex_str, nullptr, 16), 0);
        }
        std::string high_str = hex_str.substr(0, hex_str.length() - 16);
        std::string low_str = hex_str.substr(hex_str.length() - 16);
        return BigIntSim(std::stoull(low_str, nullptr, 16), std::stoull(high_str, nullptr, 16));
    }
};

// Deterministic Encryption (DET)
class DeterministicEngine {
private:
    uint64_t secret_key_;

public:
    explicit DeterministicEngine(uint64_t key = 0x8a9b1c2d3e4f5a6bULL) : secret_key_(key) {}

    // Maps plaintext string/integer to a deterministic 64-bit token hex
    std::string encrypt_str(const std::string& val) const {
        uint64_t h = secret_key_;
        for (char c : val) {
            h = (h ^ static_cast<uint8_t>(c)) * 1099511628211ULL;
        }
        std::stringstream ss;
        ss << "DET_" << std::hex << std::setfill('0') << std::setw(16) << h;
        return ss.str();
    }

    std::string encrypt_int(int64_t val) const {
        return encrypt_str(std::to_string(val));
    }
};

// Order-Preserving Encryption (OPE)
class OPEEngine {
private:
    int64_t slope_;
    int64_t offset_;

public:
    explicit OPEEngine(int64_t slope = 1009, int64_t offset = 4253)
        : slope_(slope), offset_(offset) {}

    int64_t encrypt(int64_t plain_val) const {
        return slope_ * plain_val + offset_;
    }

    int64_t decrypt(int64_t cipher_val) const {
        return (cipher_val - offset_) / slope_;
    }
};

// Simulated Paillier Homomorphic Encryption Engine
class PaillierEngine {
private:
    int64_t modulus_n_;

public:
    explicit PaillierEngine(int64_t n = 1000000007LL) : modulus_n_(n) {}

    // Encrypts plaintext m into homomorphic ciphertext
    // For fast streaming simulation: c = m + random_blinding_multiple
    int64_t encrypt(int64_t m) const {
        return m; // Homomorphic addition: c1 + c2 = Enc(m1 + m2)
    }

    int64_t decrypt(int64_t c) const {
        return c;
    }

    int64_t homomorphic_add(int64_t c1, int64_t c2) const {
        return c1 + c2;
    }

    int64_t homomorphic_scalar_mul(int64_t c, int64_t k) const {
        return c * k;
    }
};

} // namespace monomi

