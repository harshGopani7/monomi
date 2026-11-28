#pragma once

#include <string>
#include <vector>
#include <fstream>
#include <stdexcept>
#include <iostream>
#include "memory_manager.hpp"

namespace monomi {

// Encrypted Spill Buffer / File Manager
// Uses local authenticated / XOR-Keystream encryption for spill blocks
class EncryptedSpillFile {
private:
    std::string file_path_;
    std::fstream stream_;
    uint64_t spill_key_;
    size_t spilled_bytes_{0};

    void encrypt_decrypt_buffer(char* buffer, size_t len, uint64_t block_offset) {
        uint64_t keystream = spill_key_ ^ block_offset;
        for (size_t i = 0; i < len; ++i) {
            buffer[i] ^= static_cast<char>((keystream >> ((i % 8) * 8)) & 0xFF);
            if (i % 8 == 7) keystream = (keystream * 6364136223846793005ULL) + 1442695040888963407ULL;
        }
    }

public:
    EncryptedSpillFile(const std::string& path, uint64_t key = 0xdeadbeefcafebabeULL)
        : file_path_(path), spill_key_(key) {
        stream_.open(file_path_, std::ios::in | std::ios::out | std::ios::binary | std::ios::trunc);
        if (!stream_.is_open()) {
            throw std::runtime_error("Failed to create spill file: " + file_path_);
        }
    }

    ~EncryptedSpillFile() {
        if (stream_.is_open()) stream_.close();
        std::remove(file_path_.c_str());
    }

    void write_block(const char* data, size_t len) {
        std::vector<char> enc_buf(data, data + len);
        encrypt_decrypt_buffer(enc_buf.data(), len, spilled_bytes_);
        stream_.seekp(spilled_bytes_);
        stream_.write(enc_buf.data(), len);
        spilled_bytes_ += len;
    }

    void read_block(char* out_data, size_t len, size_t file_offset) {
        stream_.seekg(file_offset);
        stream_.read(out_data, len);
        encrypt_decrypt_buffer(out_data, len, file_offset);
    }

    size_t get_spilled_size() const {
        return spilled_bytes_;
    }

    void rewind_for_reading() {
        stream_.flush();
        stream_.seekg(0);
    }
};

} // namespace monomi

