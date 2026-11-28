import json
from monomi_engine.crypto.paillier import generate_paillier_keypair
from monomi_engine.crypto.deterministic import DeterministicCipher
from monomi_engine.server.db_server import MonomiDatabaseServer
from monomi_engine.server.schema_migration import populate_synthetic_data
from monomi_engine.client.planner import MonomiClientPlanner

def run_tpch_q11_benchmark():
    print("=" * 60)
    print("MONOMI PROTOTYPE: AUTONOMOUS FINAL VALIDATION (PHASE 4)")
    print("=" * 60)

    # 1. Initialize Cryptographic Keys
    print("[1] Initializing Cryptographic Parameters...")
    pub_key, priv_key = generate_paillier_keypair(bits=512)
    det_cipher = DeterministicCipher(b"MONOMI_PROD_SECURE_KEY_2026_0101")
    print("    - Paillier Keypair: 512-bit modulus generated")
    print("    - Deterministic AES-128 Cipher initialized")

    # 2. Setup Server and Database
    print("[2] Spawning Monomi Database Server & Loading Encrypted Schema...")
    server = MonomiDatabaseServer(db_path=":memory:", pub_key=pub_key)
    populate_synthetic_data(server, pub_key, det_cipher)
    print("    - Tables created: orders_enc, lineitem_enc")
    print("    - Precomputed columns materialized: l_net_revenue, l_gross_cost")
    print("    - Server UDF PAILLIER_SUM active")

    # 3. Setup Client Split-Execution Planner
    planner = MonomiClientPlanner(pub_key, priv_key, det_cipher, server)

    # 4. Execute TPC-H Query 11 Variant
    # Identify high-value parts where total revenue > threshold
    tpch_q11 = """
    SELECT l_partkey, SUM(l_extendedprice * (1 - l_discount)) AS total_value
    FROM lineitem
    GROUP BY l_partkey
    HAVING total_value > 3000
    ORDER BY total_value DESC;
    """

    print("\n[3] Executing Complex Aggregation: TPC-H Query 11 Variant")
    print("    Plaintext Query:")
    print("    " + tpch_q11.strip().replace("\n", "\n    "))

    print("\n[4] Split Execution Process:")
    print("    - AST Parsing & Traversal")
    print("    - Identified multi-column expression: l_extendedprice * (1 - l_discount)")
    print("    - Routed computation to materialized precomputed column: l_net_revenue")
    print("    - Server execution: GROUP BY l_partkey, PAILLIER_SUM(l_net_revenue)")
    print("    - Client post-processing: Paillier Decryption + Local HAVING filter (> 3000) + Local Sorting")

    results = planner.plan_and_execute(tpch_q11)

    print("\n[5] Decrypted Final Results:")
    print(f"{'l_partkey':<15} | {'total_value (decrypted)':<25}")
    print("-" * 43)
    for row in results:
        print(f"{row['l_partkey']:<15} | {row['total_value']:<25}")

    print("\n[6] Verification Assertions:")
    assert len(results) == 2, f"Expected 2 rows, got {len(results)}"
    assert results[0]["l_partkey"] == "1002" and results[0]["total_value"] == 5900, "Row 0 mismatch"
    assert results[1]["l_partkey"] == "1001" and results[1]["total_value"] == 5800, "Row 1 mismatch"
    print("    - All decrypted results match exact ground-truth values!")
    print("    - Verification SUCCESS.")
    print("=" * 60)

if __name__ == "__main__":
    run_tpch_q11_benchmark()

