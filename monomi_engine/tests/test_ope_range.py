import unittest
from monomi_engine.crypto.paillier import generate_paillier_keypair
from monomi_engine.crypto.deterministic import DeterministicCipher
from monomi_engine.crypto.ope import LinearOPE
from monomi_engine.server.db_server import MonomiDatabaseServer
from monomi_engine.server.schema_migration import populate_synthetic_data
from monomi_engine.client.planner import MonomiClientPlanner

class TestOPERangeQueries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pub, cls.priv = generate_paillier_keypair(bits=256)
        cls.det = DeterministicCipher(b"OPE_TEST_KEY_1234567890ABCDEF12")
        cls.ope = LinearOPE()
        cls.server = MonomiDatabaseServer(db_path=":memory:", pub_key=cls.pub)
        populate_synthetic_data(cls.server, cls.pub, cls.det, cls.ope)
        cls.planner = MonomiClientPlanner(cls.pub, cls.priv, cls.det, cls.server, cls.ope)

    def test_ope_crypto_ordering(self):
        v1 = 15
        v2 = 25
        e1 = self.ope.encrypt(v1)
        e2 = self.ope.encrypt(v2)
        self.assertLess(e1, e2)
        self.assertEqual(self.ope.decrypt(e1), v1)
        self.assertEqual(self.ope.decrypt(e2), v2)

    def test_range_query_pushdown(self):
        # TPC-H Query 6 range condition: WHERE l_quantity < 20
        # Lineitem quantities:
        # row 1: 10 (< 20) -> net_rev = 900
        # row 2: 20 (not < 20)
        # row 3: 5  (< 20) -> net_rev = 400
        # row 4: 15 (< 20) -> net_rev = 2850
        # row 5: 25 (not < 20)
        # row 6: 30 (not < 20)
        # Total expected net_revenue = 900 + 400 + 2850 = 4150
        sql = "SELECT SUM(l_extendedprice * (1 - l_discount)) AS filtered_rev FROM lineitem WHERE l_quantity < 20;"
        res = self.planner.plan_and_execute(sql)
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]["filtered_rev"], 4150)

if __name__ == '__main__':
    unittest.main()

