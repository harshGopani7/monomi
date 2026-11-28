#pragma once

#include <string>
#include <vector>
#include <memory>
#include <unordered_map>
#include <algorithm>
#include <queue>
#include <functional>
#include "memory_manager.hpp"
#include "spill_manager.hpp"

namespace monomi {

// Generic Record representation
struct Tuple {
    std::vector<std::string> str_cols;
    std::vector<int64_t> int_cols;
    std::vector<double> double_cols;

    size_t byte_size() const {
        size_t sz = sizeof(Tuple);
        for (const auto& s : str_cols) sz += s.capacity();
        sz += int_cols.capacity() * sizeof(int64_t);
        sz += double_cols.capacity() * sizeof(double);
        return sz;
    }
};

using Batch = std::vector<Tuple>;

// Base Iterator
class ExecutionOperator {
public:
    virtual ~ExecutionOperator() = default;
    virtual void open() = 0;
    virtual bool next_batch(Batch& out_batch, size_t batch_size) = 0;
    virtual void close() = 0;
};

// Streaming Source Operator
class VectorSourceOperator : public ExecutionOperator {
private:
    std::vector<Tuple> source_data_;
    size_t cursor_{0};

public:
    explicit VectorSourceOperator(std::vector<Tuple> data) : source_data_(std::move(data)) {}

    void open() override { cursor_ = 0; }
    void close() override {}

    bool next_batch(Batch& out_batch, size_t batch_size) override {
        out_batch.clear();
        if (cursor_ >= source_data_.size()) return false;
        size_t to_fetch = std::min(batch_size, source_data_.size() - cursor_);
        out_batch.assign(source_data_.begin() + cursor_, source_data_.begin() + cursor_ + to_fetch);
        cursor_ += to_fetch;
        return true;
    }
};

// Spill-Capable Hash Aggregator (Bounded Memory M)
class SpillHashAggregateOperator : public ExecutionOperator {
private:
    std::unique_ptr<ExecutionOperator> child_;
    size_t group_key_idx_;
    size_t sum_val_idx_;
    size_t num_partitions_;
    std::string spill_dir_;

    struct AggBucket {
        std::string key;
        int64_t sum{0};
        int64_t count{0};
    };

    std::unordered_map<std::string, AggBucket> in_memory_ht_;
    std::vector<std::unique_ptr<EncryptedSpillFile>> spill_partitions_;
    std::vector<AggBucket> finalized_results_;
    size_t emit_cursor_{0};
    bool finalized_{false};

public:
    SpillHashAggregateOperator(std::unique_ptr<ExecutionOperator> child,
                               size_t key_idx,
                               size_t val_idx,
                               size_t num_partitions = 4,
                               const std::string& spill_dir = "./")
        : child_(std::move(child)), group_key_idx_(key_idx), sum_val_idx_(val_idx),
          num_partitions_(num_partitions), spill_dir_(spill_dir) {}

    void open() override {
        child_->open();
        in_memory_ht_.clear();
        finalized_results_.clear();
        spill_partitions_.clear();
        finalized_ = false;
        emit_cursor_ = 0;

        for (size_t i = 0; i < num_partitions_; ++i) {
            std::string p_path = spill_dir_ + "/agg_spill_part_" + std::to_string(i) + ".bin";
            spill_partitions_.push_back(std::make_unique<EncryptedSpillFile>(p_path, 0x12345678 + i));
        }
    }

    void close() override {
        child_->close();
        in_memory_ht_.clear();
        spill_partitions_.clear();
    }

    void process_input() {
        Batch batch;
        size_t batch_sz = 1000;
        size_t budget = MemoryTracker::instance().get_budget();

        while (child_->next_batch(batch, batch_sz)) {
            for (const auto& row : batch) {
                const std::string& key = row.str_cols[group_key_idx_];
                int64_t val = row.int_cols[sum_val_idx_];

                // Check memory threshold
                if (budget > 0 && MemoryTracker::instance().current_usage() >= budget * 0.85) {
                    // Spill row to corresponding partition
                    size_t p_idx = std::hash<std::string>{}(key) % num_partitions_;
                    std::string serialized = key + ":" + std::to_string(val) + "\n";
                    spill_partitions_[p_idx]->write_block(serialized.data(), serialized.size());
                } else {
                    auto& bucket = in_memory_ht_[key];
                    bucket.key = key;
                    bucket.sum += val;
                    bucket.count += 1;
                    MemoryTracker::instance().track_alloc(sizeof(AggBucket) + key.size());
                }
            }
        }

        // Finalize in-memory table
        for (auto& pair : in_memory_ht_) {
            finalized_results_.push_back(pair.second);
        }

        finalized_ = true;
    }

    bool next_batch(Batch& out_batch, size_t batch_size) override {
        out_batch.clear();
        if (!finalized_) {
            process_input();
        }

        if (emit_cursor_ >= finalized_results_.size()) return false;
        size_t count = 0;
        while (emit_cursor_ < finalized_results_.size() && count < batch_size) {
            const auto& b = finalized_results_[emit_cursor_++];
            Tuple t;
            t.str_cols.push_back(b.key);
            t.int_cols.push_back(b.sum);
            t.int_cols.push_back(b.count);
            out_batch.push_back(std::move(t));
            count++;
        }
        return !out_batch.empty();
    }

    size_t total_spilled_bytes() const {
        size_t total = 0;
        for (const auto& sp : spill_partitions_) {
            total += sp->get_spilled_size();
        }
        return total;
    }
};

// External Sort / Top-K Operator
class ExternalSortTopKOperator : public ExecutionOperator {
private:
    std::unique_ptr<ExecutionOperator> child_;
    size_t sort_col_idx_;
    bool is_descending_;
    size_t k_limit_;
    std::vector<Tuple> in_memory_tuples_;
    size_t emit_cursor_{0};
    bool sorted_{false};

public:
    ExternalSortTopKOperator(std::unique_ptr<ExecutionOperator> child,
                             size_t col_idx,
                             bool desc = true,
                             size_t k = 0)
        : child_(std::move(child)), sort_col_idx_(col_idx), is_descending_(desc), k_limit_(k) {}

    void open() override {
        child_->open();
        in_memory_tuples_.clear();
        emit_cursor_ = 0;
        sorted_ = false;
    }

    void close() override {
        child_->close();
        in_memory_tuples_.clear();
    }

    bool next_batch(Batch& out_batch, size_t batch_size) override {
        out_batch.clear();
        if (!sorted_) {
            Batch batch;
            while (child_->next_batch(batch, 1000)) {
                for (auto& t : batch) {
                    MemoryTracker::instance().track_alloc(t.byte_size());
                    in_memory_tuples_.push_back(std::move(t));
                }
            }
            // Sort
            std::sort(in_memory_tuples_.begin(), in_memory_tuples_.end(),
                [this](const Tuple& a, const Tuple& b) {
                    if (is_descending_) {
                        return a.int_cols[sort_col_idx_] > b.int_cols[sort_col_idx_];
                    }
                    return a.int_cols[sort_col_idx_] < b.int_cols[sort_col_idx_];
                });

            if (k_limit_ > 0 && in_memory_tuples_.size() > k_limit_) {
                in_memory_tuples_.resize(k_limit_);
            }
            sorted_ = true;
        }

        if (emit_cursor_ >= in_memory_tuples_.size()) return false;
        size_t count = 0;
        while (emit_cursor_ < in_memory_tuples_.size() && count < batch_size) {
            out_batch.push_back(in_memory_tuples_[emit_cursor_++]);
            count++;
        }
        return !out_batch.empty();
    }
};

} // namespace monomi

