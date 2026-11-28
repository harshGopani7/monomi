import unittest
from monomi_engine.crypto.paillier import generate_paillier_keypair
from monomi_engine.crypto.deterministic import DeterministicCipher
from monomi_engine.server.db_server import MonomiDatabaseServer
from monomi_engine.server.schema_migration import populate_synthetic_data
from monomi_engine.client.planner import MonomiClientPlanner

class TestTPCHAdvancedSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pub, cls.priv = generate_paillier_keypair(bits=256)
        cls.det = DeterministicCipher(b"ADVANCED_TEST_KEY_1234567890ABC")
        cls.server = MonomiDatabaseServer(db_path=":memory:", pub_key=cls.pub)
        populate_synthetic_data(cls.server, cls.pub, cls.det)
        cls.planner = MonomiClientPlanner(cls.pub, cls.priv, cls.det, cls.server)

    def test_tpch_q6_gross_cost(self):
        # Query utilizing l_gross_cost precomputation: SUM(l_extendedprice * (1 - l_discount) * (1 + l_tax))
        # Lineitems:
        # 1: 945
        # 2: 2700
        # 3: 420
        # 4: 3049
        # 5: 4725
        # 6: 3672
        # Sum = 945 + 2700 + 420 + 3050 + 4725 + 3672 = 15512
        sql = "SELECT SUM(l_extendedprice * (1 - l_discount) * (1 + l_tax)) AS gross_cost FROM lineitem;"
        res = self.planner.plan_and_execute(sql)
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]["gross_cost"], 15512)

    def test_multi_key_aggregation(self):
        # Multi-key grouping on deterministically encrypted keys
        sql = "SELECT l_partkey, l_suppkey, SUM(l_quantity) AS total_qty FROM lineitem GROUP BY l_partkey, l_suppkey;"
        res = self.planner.plan_and_execute(sql)
        # Verify non-empty and grouped
        self.assertGreaterEqual(len(res), 3)
        for r in res:
            self.assertIn("l_partkey", r)
            self.assertIn("l_suppkey", r)
            self.assertIn("total_qty", r)
            self.assertIsInstance(r["total_qty"], int)

if __name__ == '__main__':
    unittest.main()
