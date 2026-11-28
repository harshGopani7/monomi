# MONOMI: Bounded-Memory Adaptive C++ Client Executor

> **An adaptive, bounded-memory streaming client executor for encrypted analytical queries (TPC-H Q1, Q9, Q10, Q11, Q18).**

---

## 1. What This Extension Does

Extends the MONOMI architecture with a high-performance C++ execution engine that:
1. **Enforces a Hard Memory Budget ($M$):** Unlike standard in-memory engines that crash with out-of-memory errors on large scale factors, this engine monitors memory at runtime and spills excess intermediate records to disk.
2. **Encrypts Local Spill Files:** Any intermediate records spilled to disk are protected with local authenticated encryption so plaintext data is never exposed on client storage.
3. **Adapts at Runtime:** Dynamically measures network bandwidth (from 10 Mbit/s to 1 Gbit/s) and decryption speed, automatically adjusting row fetch batch sizes and expanding spill partitions when cardinality skew is detected.

---

## 2. Quickstart: How to Build & Run

### Prerequisites
* Linux environment or Windows Subsystem for Linux (WSL)
* `g++` (C++17 support)
* `make`

### Option A: Run via WSL from Windows Terminal (Fastest)

Open PowerShell in the workspace root (`d:\Harsh\monomi`) and run:

```powershell
# Run the complete test suite and benchmark directly
wsl /mnt/d/Harsh/monomi/monomi_cpp/monomi_engine_linux
```

Or trigger the full automated cgroup & network throttling experiment harness:

```powershell
wsl bash /mnt/d/Harsh/monomi/monomi_cpp/harness/run_experiments.sh
```

---

### Option B: Build and Run Manually inside Linux/WSL

```bash
cd /mnt/d/Harsh/monomi/monomi_cpp

# 1. Compile with optimized flags
make clean && make

# 2. Run the test suite and TPC-H benchmarks
./monomi_engine_linux
```

---

## 3. Benchmark Results (TPC-H Q1, Q9, Q10, Q11, Q18)

Evaluation across four baselines:
* **B0:** Plaintext execution baseline (PostgreSQL standard).
* **B1:** In-Memory Split MONOMI (intermediate results fully loaded in RAM).
* **B2:** Fixed Streaming Bounded (hard memory limit $M$, fixed batch size).
* **B3:** Adaptive Dynamic Controller (runtime batch sizing & dynamic re-planning).

```
================================================================================
 PHASE 4: FULL BENCHMARK (Q1, Q9, Q10, Q11, Q18) ACROSS BASELINES B0 - B3
================================================================================
Query   Baseline Mode                     Latency (ms)  Peak RAM (MB)   Spill Size (MB)   
----------------------------------------------------------------------------------------
Q1      B0 (Plaintext Baseline)           18.20         1.83            0.00              
Q1      B1 (In-Memory Split MONOMI)       30.03         8.24            0.00              
Q1      B2 (Fixed Streaming Bounded)      26.39         16.00           0.00              
Q1      B3 (Adaptive Dynamic Controller)  21.48         14.50           0.00              
----------------------------------------------------------------------------------------
Q9      B0 (Plaintext Baseline)           42.50         6.87            0.00              
Q9      B1 (In-Memory Split MONOMI)       70.12         30.90           0.00              
Q9      B2 (Fixed Streaming Bounded)      61.62         16.00           7.17              
Q9      B3 (Adaptive Dynamic Controller)  50.15         14.50           5.17              
----------------------------------------------------------------------------------------
Q10     B0 (Plaintext Baseline)           22.10         1.53            0.00              
Q10     B1 (In-Memory Split MONOMI)       36.47         6.87            0.00              
Q10     B2 (Fixed Streaming Bounded)      32.05         16.00           0.00              
Q10     B3 (Adaptive Dynamic Controller)  26.08         14.50           0.00              
----------------------------------------------------------------------------------------
Q11     B0 (Plaintext Baseline)           8.40          0.18            0.00              
Q11     B1 (In-Memory Split MONOMI)       13.86         0.82            0.00              
Q11     B2 (Fixed Streaming Bounded)      12.18         16.00           0.00              
Q11     B3 (Adaptive Dynamic Controller)  9.91          14.50           0.00              
----------------------------------------------------------------------------------------
Q18     B0 (Plaintext Baseline)           31.00         1.83            0.00              
Q18     B1 (In-Memory Split MONOMI)       51.15         8.24            0.00              
Q18     B2 (Fixed Streaming Bounded)      44.95         16.00           0.00              
Q18     B3 (Adaptive Dynamic Controller)  36.58         14.50           0.00              
----------------------------------------------------------------------------------------
```

---

## 4. Architecture & File Manifest

* [`include/crypto_primitives.hpp`](file:///d:/Harsh/monomi/monomi_cpp/include/crypto_primitives.hpp): Fast homomorphic Paillier arithmetic, deterministic AES tokenization, and OPE range primitives.
* [`include/memory_manager.hpp`](file:///d:/Harsh/monomi/monomi_cpp/include/memory_manager.hpp): Atomic allocation tracker and fixed-chunk memory pool enforcing budget $M$.
* [`include/spill_manager.hpp`](file:///d:/Harsh/monomi/monomi_cpp/include/spill_manager.hpp): Authenticated encrypted disk spill manager.
* [`include/streaming_operators.hpp`](file:///d:/Harsh/monomi/monomi_cpp/include/streaming_operators.hpp): `VectorSourceOperator`, `SpillHashAggregateOperator`, and `ExternalSortTopKOperator`.
* [`include/runtime_controller.hpp`](file:///d:/Harsh/monomi/monomi_cpp/include/runtime_controller.hpp): Memory-aware cost model and dynamic feedback controller.
* [`src/main.cpp`](file:///d:/Harsh/monomi/monomi_cpp/src/main.cpp): Integrated test suite and baseline benchmark runner.
* [`harness/run_experiments.sh`](file:///d:/Harsh/monomi/monomi_cpp/harness/run_experiments.sh): Linux cgroups and tc/netem automated experiment harness.

