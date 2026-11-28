import unittest
from monomi_engine.crypto.paillier import generate_paillier_keypair
from monomi_engine.crypto.deterministic import DeterministicCipher
from monomi_engine.crypto.ope import LinearOPE
from monomi_engine.server.db_server import MonomiDatabaseServer
from monomi_engine.server.schema_migration import populate_synthetic_data
from monomi_engine.client.planner import MonomiClientPlanner

class TestEncryptedJoins(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pub, cls.priv = generate_paillier_keypair(bits=256)
        cls.det = DeterministicCipher(b"JOIN_TEST_KEY_1234567890ABCDEF12")
        cls.ope = LinearOPE()
        cls.server = MonomiDatabaseServer(db_path=":memory:", pub_key=cls.pub)
        populate_synthetic_data(cls.server, cls.pub, cls.det, cls.ope)
        cls.planner = MonomiClientPlanner(cls.pub, cls.priv, cls.det, cls.server, cls.ope)

    def test_encrypted_equi_join(self):
        # Join orders and lineitem on deterministic keys (o_orderkey = l_orderkey)
        # Filter on orders: o_orderstatus = 'F' (orders 1, 3, 5)
        # Lineitems for order 1:
        #   - 1001: 900
        #   - 1002: 2500
        # Lineitems for order 3:
        #   - 1003: 2850
        #   - 1001: 4500
        # Lineitems for order 5:
        #   - 1002: 3400
        # Grouped by partkey:
        # 1001: 900 + 4500 = 5400
        # 1002: 2500 + 3400 = 5900
        # 1003: 2850
        sql = """
        SELECT l_partkey, SUM(l_extendedprice * (1 - l_discount)) AS part_rev
        FROM orders
        JOIN lineitem ON orders.o_orderkey = lineitem.l_orderkey
        WHERE orders.o_orderstatus = 'F'
        GROUP BY l_partkey
        ORDER BY part_rev DESC;
        """
        res = self.planner.plan_and_execute(sql)
        self.assertEqual(len(res), 3)
        self.assertEqual(res[0]["l_partkey"], "1002")
        self.assertEqual(res[0]["part_rev"], 5900)
        self.assertEqual(res[1]["l_partkey"], "1001")
        self.assertEqual(res[1]["part_rev"], 5400)
        self.assertEqual(res[2]["l_partkey"], "1003")
        self.assertEqual(res[2]["part_rev"], 2850)

if __name__ == '__main__':
    unittest.main()

