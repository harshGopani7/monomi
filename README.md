# MONOMI: Encrypted Database Query Engine

> **Run real analytical SQL queries on an untrusted database without ever handing over your decryption keys.**

---

### The Problem It Solves

Imagine storing sensitive enterprise data—like customer orders, financial revenue, or healthcare records—in a cloud database. 

Standard database encryption (like TDE) protects data on disk, but the database server still holds the keys in memory to run queries. If an attacker compromises the server or an untrusted cloud provider inspects memory, your data is exposed.

**Homomorphic encryption** allows math on encrypted data, but historically it has suffered from two major blockers in real-world databases:
1. **Additive encryption only adds:** It cannot compute formulas that multiply multiple columns in the same row (like `price * (1 - discount)`).
2. **Unsupported SQL clauses:** The database cannot evaluate clauses like `HAVING SUM(...) > 1000` because comparing sums requires knowing plaintext numbers.

### The MONOMI Approach

MONOMI makes encrypted databases practical for analytical queries (OLAP) using two straightforward techniques:

1. **Per-Row Precomputations:** Formulas multiplying columns together (e.g., `extendedprice * (1 - discount)`) are calculated *before* encryption and stored as their own encrypted column. When you query the formula, the engine automatically routes the query to that precomputed column.
2. **Split Client/Server Execution:** The database server does the heavy lifting it can do blindfolded (filtering, joining, and homomorphically summing encrypted numbers). The client then decrypts only the aggregated summary rows and finishes any remaining filters (like `HAVING`) and sorting locally.

---

## How It Works in 4 Steps

```
1. You write normal SQL:
   SELECT l_partkey, SUM(l_extendedprice * (1 - l_discount)) AS revenue
   FROM lineitem
   GROUP BY l_partkey
   HAVING revenue > 3000;
              │
              ▼
2. Client Interceptor rewrites the query:
   - Detects the multiplication and targets the precomputed column `l_net_revenue`
   - Strips out the `HAVING` clause to run later
   - Sends RemoteSQL to PostgreSQL:
     "SELECT l_partkey, PAILLIER_SUM(l_net_revenue) AS revenue FROM lineitem_enc GROUP BY l_partkey"
              │
              ▼
3. Server executes on encrypted ciphertexts:
   - Groups by deterministically encrypted keys
   - Multiplies Paillier ciphertexts together (homomorphic addition)
   - Returns encrypted buckets to client (zero plaintext revealed)
              │
              ▼
4. Client decrypts and finalizes:
   - Decrypts part numbers and revenue totals
   - Filters out rows with revenue <= 3000 (HAVING)
   - Displays clean plaintext results to you
```

---

## Quickstart

### Prerequisites
* Python 3.10+
* Required packages:
  ```powershell
  pip install pycryptodome sqlglot
  ```

### 1. Run the Visual Demo
See all 5 core features in action (Group By, Range filters, Encrypted Joins, Split Execution, and Schema Designer):
```powershell
$env:PYTHONPATH="."
python monomi_engine/demo.py
```

### 2. Open the Interactive SQL Shell
Query encrypted data like you would with `psql` or `sqlite3`:
```powershell
$env:PYTHONPATH="."
python monomi_engine/cli.py
```
Try running:
```sql
SELECT o_orderstatus, SUM(o_totalprice) AS total FROM orders GROUP BY o_orderstatus;
SELECT l_partkey, SUM(l_extendedprice * (1 - l_discount)) AS rev FROM lineitem WHERE l_quantity < 20 GROUP BY l_partkey;
```

### 3. Run the Automated Tests
Verify all 14 tests across cryptography, AST planning, joins, and range filters:
```powershell
$env:PYTHONPATH="."
python -m unittest discover monomi_engine/tests
```

---

## Project Structure

```
monomi/
├── monomi_engine/
│   ├── client/
│   │   ├── planner.py         # Query interceptor, AST rewriter & split execution coordinator
│   │   └── designer.py        # Automatic schema analyzer for recommended precomputed columns
│   ├── crypto/
│   │   ├── paillier.py        # Paillier additive homomorphic encryption
│   │   ├── deterministic.py   # Deterministic AES encryption for equality & GROUP BY
│   │   └── ope.py             # Order-Preserving Encryption for range pushdown (<, >, BETWEEN)
│   ├── server/
│   │   ├── db_server.py       # Server database wrapper with PAILLIER_SUM UDF
│   │   ├── schema_migration.py# Encrypted TPC-H schema & data loader
│   │   └── udf_paillier.cpp   # C++ UDF implementation reference
│   ├── cli.py                 # Interactive SQL shell
│   └── demo.py                # Visual walk-through of the engine
└── tests/                     # 14 unit and integration tests
```

---

## Supported SQL Features on Encrypted Data

| SQL Feature | Handled By | How It Works |
| :--- | :--- | :--- |
| `WHERE col = 'val'` | Server | Value encrypted deterministically (DET); server matches exact ciphertexts |
| `WHERE col < 20` | Server | Column encrypted with Order-Preserving Encryption (OPE); server filters directly |
| `GROUP BY col` | Server | Uses deterministic encryption so matching keys group into the same bucket |
| `SUM(col)` | Server | Uses Paillier Homomorphic Encryption (`PAILLIER_SUM` UDF) |
| `SUM(colA * (1 - colB))` | Server | Automatically routed to precomputed encrypted column |
| `JOIN ON tableA.key = tableB.key` | Server | Equi-joins executed on deterministic ciphertext keys |
| `HAVING SUM(...) > val` | Client | Evaluated locally on decrypted intermediate summaries |
| `ORDER BY` | Client | Performed locally after decrypting the result set |
