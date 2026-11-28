#pragma once

#include <cstddef>
#include <cstdlib>
#include <atomic>
#include <vector>
#include <stdexcept>
#include <iostream>

namespace monomi {

// Memory tracker to monitor and bound memory usage (budget M)
class MemoryTracker {
private:
    std::atomic<size_t> current_bytes_{0};
    std::atomic<size_t> peak_bytes_{0};
    size_t budget_bytes_{0};

    MemoryTracker() = default;

public:
    static MemoryTracker& instance() {
        static MemoryTracker inst;
        return inst;
    }

    void set_budget(size_t bytes) {
        budget_bytes_ = bytes;
    }

    size_t get_budget() const {
        return budget_bytes_;
    }

    bool track_alloc(size_t bytes) {
        size_t cur = current_bytes_.fetch_add(bytes) + bytes;
        size_t p = peak_bytes_.load();
        while (cur > p && !peak_bytes_.compare_exchange_weak(p, cur)) {}

        if (budget_bytes_ > 0 && cur > budget_bytes_) {
            return false; // Out of memory budget
        }
        return true;
    }

    void track_free(size_t bytes) {
        current_bytes_.fetch_sub(bytes);
    }

    size_t current_usage() const {
        return current_bytes_.load();
    }

    size_t peak_usage() const {
        return peak_bytes_.load();
    }

    void reset() {
        current_bytes_ = 0;
        peak_bytes_ = 0;
    }
};

// Custom fixed-chunk Memory Pool for bounded allocation
class FixedChunkPool {
private:
    size_t chunk_size_;
    size_t capacity_;
    std::vector<char*> free_chunks_;
    std::vector<char*> blocks_;

public:
    FixedChunkPool(size_t chunk_size, size_t initial_chunks = 1024)
        : chunk_size_(chunk_size), capacity_(0) {
        allocate_block(initial_chunks);
    }

    ~FixedChunkPool() {
        for (char* b : blocks_) {
            free(b);
        }
    }

    void allocate_block(size_t num_chunks) {
        size_t total_sz = chunk_size_ * num_chunks;
        if (!MemoryTracker::instance().track_alloc(total_sz)) {
            throw std::runtime_error("Memory budget exceeded while expanding FixedChunkPool");
        }
        char* block = static_cast<char*>(malloc(total_sz));
        blocks_.push_back(block);
        for (size_t i = 0; i < num_chunks; ++i) {
            free_chunks_.push_back(block + (i * chunk_size_));
        }
        capacity_ += num_chunks;
    }

    void* allocate() {
        if (free_chunks_.empty()) {
            allocate_block(capacity_ > 0 ? capacity_ : 512);
        }
        char* ptr = free_chunks_.back();
        free_chunks_.pop_back();
        return ptr;
    }

    void deallocate(void* ptr) {
        free_chunks_.push_back(static_cast<char*>(ptr));
    }
};

} // namespace monomi

