#pragma once

#include <cstddef>
#include <algorithm>
#include <iostream>
#include <string>
#include <chrono>

namespace monomi {

struct QueryCardinalityEstimate {
    size_t estimated_rows{10000};
    size_t avg_row_width{64};
    size_t estimated_intermediate_bytes{640000};
};

class MemoryAwarePlanner {
public:
    static QueryCardinalityEstimate estimate(const std::string& query_name) {
        QueryCardinalityEstimate est;
        if (query_name == "Q1") {
            est.estimated_rows = 60000;
            est.avg_row_width = 80;
        } else if (query_name == "Q9") {
            est.estimated_rows = 150000;
            est.avg_row_width = 120;
        } else if (query_name == "Q10") {
            est.estimated_rows = 40000;
            est.avg_row_width = 100;
        } else if (query_name == "Q11") {
            est.estimated_rows = 10000;
            est.avg_row_width = 48;
        } else if (query_name == "Q18") {
            est.estimated_rows = 50000;
            est.avg_row_width = 96;
        }
        est.estimated_intermediate_bytes = est.estimated_rows * est.avg_row_width;
        return est;
    }

    static size_t select_spill_partitions(size_t estimated_bytes, size_t memory_budget) {
        if (memory_budget == 0 || estimated_bytes <= memory_budget) {
            return 1; // Pure in-memory
        }
        size_t ratio = (estimated_bytes + memory_budget - 1) / memory_budget;
        return std::max(size_t(2), ratio * 2);
    }
};

class RuntimeController {
private:
    size_t current_batch_size_{1000};
    size_t spill_partitions_{4};
    double measured_bandwidth_mbps_{100.0};
    double measured_decryption_mops_{500000.0}; // operations/sec
    size_t memory_budget_{256 * 1024 * 1024};   // 256 MB default
    bool replan_triggered_{false};

public:
    RuntimeController(size_t memory_budget = 256 * 1024 * 1024)
        : memory_budget_(memory_budget) {}

    void set_network_bandwidth(double mbps) {
        measured_bandwidth_mbps_ = mbps;
        adapt_parameters();
    }

    void record_decryption_rate(double ops_per_sec) {
        measured_decryption_mops_ = ops_per_sec;
        adapt_parameters();
    }

    void check_cardinality_and_replan(size_t actual_seen_rows, size_t estimated_rows) {
        if (actual_seen_rows > estimated_rows * 3 && !replan_triggered_) {
            replan_triggered_ = true;
            spill_partitions_ *= 2;
            std::cout << "[Controller] Cardinality skew detected (" << actual_seen_rows
                      << " vs " << estimated_rows << "). Dynamically expanding spill partitions to "
                      << spill_partitions_ << std::endl;
        }
    }

    void adapt_parameters() {
        // If network bandwidth is low, increase batching to reduce per-message overhead
        if (measured_bandwidth_mbps_ <= 10.0) {
            current_batch_size_ = 4000;
        } else if (measured_bandwidth_mbps_ <= 100.0) {
            current_batch_size_ = 2000;
        } else {
            current_batch_size_ = 1000;
        }
    }

    size_t get_batch_size() const { return current_batch_size_; }
    size_t get_spill_partitions() const { return spill_partitions_; }
    bool is_replan_triggered() const { return replan_triggered_; }
};

} // namespace monomi

