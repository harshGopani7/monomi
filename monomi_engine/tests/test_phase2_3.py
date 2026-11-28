import unittest
from monomi_engine.crypto.paillier import generate_paillier_keypair
from monomi_engine.crypto.deterministic import DeterministicCipher
from monomi_engine.server.db_server import MonomiDatabaseServer
from monomi_engine.server.schema_migration import populate_synthetic_data
from monomi_engine.client.planner import MonomiClientPlanner

class TestPhase2And3Planner(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pub, cls.priv = generate_paillier_keypair(bits=256)
        cls.det = DeterministicCipher(b"PHASE2_TEST_KEY_1234567890ABCDEF")
        cls.server = MonomiDatabaseServer(db_path=":memory:", pub_key=cls.pub)
        populate_synthetic_data(cls.server, cls.pub, cls.det)
        cls.planner = MonomiClientPlanner(cls.pub, cls.priv, cls.det, cls.server)

    def test_query_where_sum(self):
        # Query 1A: WHERE o_orderstatus = 'F'
        sql = "SELECT SUM(o_totalprice) AS total FROM orders WHERE o_orderstatus = 'F';"
        res = self.planner.plan_and_execute(sql)
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]["total"], 62000)

    def test_query_group_by(self):
        # Query 1B: GROUP BY o_orderstatus
        sql = "SELECT o_orderstatus, SUM(o_totalprice) AS status_total FROM orders GROUP BY o_orderstatus;"
        res = self.planner.plan_and_execute(sql)
        # Expected:
        # F: 15000 + 35000 + 12000 = 62000
        # O: 22000
        # P: 8000
        res_dict = {r["o_orderstatus"]: r["status_total"] for r in res}
        self.assertEqual(res_dict["F"], 62000)
        self.assertEqual(res_dict["O"], 22000)
        self.assertEqual(res_dict["P"], 8000)

    def test_phase3_precomputation_rewrite(self):
        # Tier 2 Query: Revenue with discount -> SUM(l_extendedprice * (1 - l_discount))
        # Partkeys in lineitem:
        # 1001: 900 (ord 1) + 400 (ord 2) + 4500 (ord 3) = 5800
        # 1002: 2500 (ord 1) + 3400 (ord 5) = 5900
        # 1003: 2850 (ord 3) = 2850
        sql = "SELECT l_partkey, SUM(l_extendedprice * (1 - l_discount)) AS revenue FROM lineitem GROUP BY l_partkey ORDER BY revenue DESC;"
        res = self.planner.plan_and_execute(sql)
        self.assertEqual(len(res), 3)
        self.assertEqual(res[0]["l_partkey"], "1002")
        self.assertEqual(res[0]["revenue"], 5900)
        self.assertEqual(res[1]["l_partkey"], "1001")
        self.assertEqual(res[1]["revenue"], 5800)
        self.assertEqual(res[2]["l_partkey"], "1003")
        self.assertEqual(res[2]["revenue"], 2850)

    def test_phase2_having_split_execution(self):
        # Query with HAVING filter evaluated locally on client
        sql = "SELECT l_partkey, SUM(l_extendedprice * (1 - l_discount)) AS revenue FROM lineitem GROUP BY l_partkey HAVING revenue > 3000 ORDER BY revenue DESC;"
        res = self.planner.plan_and_execute(sql)
        self.assertEqual(len(res), 2)
        self.assertEqual(res[0]["l_partkey"], "1002")
        self.assertEqual(res[0]["revenue"], 5900)
        self.assertEqual(res[1]["l_partkey"], "1001")
        self.assertEqual(res[1]["revenue"], 5800)

if __name__ == '__main__':
    unittest.main()

