import time
from monomi_engine.crypto.paillier import generate_paillier_keypair
from monomi_engine.crypto.deterministic import DeterministicCipher
from monomi_engine.crypto.ope import LinearOPE
from monomi_engine.server.db_server import MonomiDatabaseServer
from monomi_engine.server.schema_migration import populate_synthetic_data
from monomi_engine.client.planner import MonomiClientPlanner
from monomi_engine.client.designer import PrecomputationDesigner

def print_header(title):
    print("\n" + "=" * 70)
    print(f" {title}")
    print("=" * 70)

def main():
    print_header("MONOMI ENCRYPTED DATABASE ENGINE: FULL SYSTEM DEMO")

    # Step 1: Crypto Setup
    print("[1] Initializing Cryptographic Schemes...")
    t0 = time.time()
    pub, priv = generate_paillier_keypair(bits=512)
    det = DeterministicCipher(b"MONOMI_DEMO_SECRET_KEY_2026_ABCD")
    ope = LinearOPE()
    print(f"    - Paillier 512-bit keypair generated (elapsed: {time.time()-t0:.3f}s)")
    print("    - Deterministic AES-CBC cipher active for equality & grouping")
    print("    - Order-Preserving Linear OPE cipher active for range predicates")

    # Step 2: Database and Schema
    print("\n[2] Bootstrapping Database Server & Loading Encrypted TPC-H Data...")
    server = MonomiDatabaseServer(db_path=":memory:", pub_key=pub)
    populate_synthetic_data(server, pub, det, ope)
    print("    - Materialized tables: orders_enc, lineitem_enc")
    print("    - Registered server UDF: PAILLIER_SUM()")

    # Step 3: Planner Setup
    planner = MonomiClientPlanner(pub, priv, det, server, ope)
    designer = PrecomputationDesigner()

    # Step 4: Demo Queries
    demo_queries = [
        (
            "Demo 1: Group By on Encrypted Keys (TPC-H Query 1 Variant)",
            "SELECT o_orderstatus, SUM(o_totalprice) AS total_amount FROM orders GROUP BY o_orderstatus;"
        ),
        (
            "Demo 2: Range Pushdown with OPE (TPC-H Query 6 Variant)",
            "SELECT SUM(l_extendedprice * (1 - l_discount)) AS discounted_rev FROM lineitem WHERE l_quantity < 20;"
        ),
        (
            "Demo 3: Cross-Table Equi-Join on Deterministic Keys",
            """SELECT l_partkey, SUM(l_extendedprice * (1 - l_discount)) AS part_rev
FROM orders
JOIN lineitem ON orders.o_orderkey = lineitem.l_orderkey
WHERE orders.o_orderstatus = 'F'
GROUP BY l_partkey
ORDER BY part_rev DESC;"""
        ),
        (
            "Demo 4: Complex Aggregation with Local HAVING Evaluation (TPC-H Query 11)",
            """SELECT l_partkey, SUM(l_extendedprice * (1 - l_discount)) AS total_val
FROM lineitem
GROUP BY l_partkey
HAVING total_val > 3000
ORDER BY total_val DESC;"""
        )
    ]

    for title, sql in demo_queries:
        print_header(title)
        print("Standard Plaintext SQL Query:")
        print("  " + sql.strip().replace("\n", "\n  "))
        print("\nExecuting Split-Execution Pipeline...")
        t_start = time.time()
        results = planner.plan_and_execute(sql)
        t_dur = (time.time() - t_start) * 1000

        print(f"Server-Side Execution + Decryption took: {t_dur:.2f} ms")
        print("\nDecrypted Result Set:")
        if results:
            headers = list(results[0].keys())
            widths = {h: max(len(h), max(len(str(r[h])) for r in results)) for h in headers}
            header_line = " | ".join(h.ljust(widths[h]) for h in headers)
            sep_line = "-+-".join("-" * widths[h] for h in headers)
            print("  " + header_line)
            print("  " + sep_line)
            for r in results:
                print("  " + " | ".join(str(r[h]).ljust(widths[h]) for h in headers))
            print(f"  ({len(results)} rows)")
        else:
            print("  (0 rows)")

    # Step 5: Automated Precomputation Designer Demo
    print_header("Demo 5: Automated Precomputation Designer")
    print("Analyzing query workload to recommend materialized columns...")
    workload = [q[1] for q in demo_queries]
    recommendations = designer.analyze_workload(workload)
    for rec in recommendations:
        print(f"  - Detected non-AHE expression: {rec['expression']}")
        print(f"    Recommended materialized column: {rec['table']}.{rec['column_name']} ({rec['encryption_type']})")
    ddls = designer.generate_alter_table_ddl(recommendations)
    print("\nGenerated Server Migration DDLs:")
    for ddl in ddls:
        print(f"  SQL> {ddl}")

    print("\n" + "=" * 70)
    print(" ALL MONOMI CAPABILITIES DEMONSTRATED SUCCESSFULLY!")
    print("=" * 70 + "\n")

if __name__ == '__main__':
    main()

