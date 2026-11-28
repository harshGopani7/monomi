import unittest
from monomi_engine.crypto.paillier import generate_paillier_keypair
from monomi_engine.crypto.deterministic import DeterministicCipher
from monomi_engine.server.db_server import MonomiDatabaseServer
from monomi_engine.server.schema_migration import populate_synthetic_data

class TestPhase1CryptoAndSchema(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pub, cls.priv = generate_paillier_keypair(bits=256)
        cls.det = DeterministicCipher(b"PHASE1_TEST_KEY_1234567890ABCDEF")
        cls.server = MonomiDatabaseServer(db_path=":memory:", pub_key=cls.pub)
        populate_synthetic_data(cls.server, cls.pub, cls.det)

    def test_paillier_homomorphic_addition(self):
        c1 = self.pub.encrypt(42)
        c2 = self.pub.encrypt(58)
        c_sum = self.pub.add(c1, c2)
        self.assertEqual(self.priv.decrypt(c_sum), 100)

    def test_deterministic_cipher(self):
        val = "O"
        enc1 = self.det.encrypt(val)
        enc2 = self.det.encrypt(val)
        self.assertEqual(enc1, enc2)
        self.assertEqual(self.det.decrypt(enc1), val)

    def test_server_paillier_sum_udf(self):
        # Query totalprice sum for status 'F': orders 1 (15000), 3 (35000), 5 (12000) -> 62000
        enc_f = self.det.encrypt('F')
        res = self.server.execute(
            f"SELECT PAILLIER_SUM(o_totalprice) AS total_enc FROM orders_enc WHERE o_orderstatus = '{enc_f}'"
        )
        self.assertEqual(len(res), 1)
        total_enc_hex = res[0]["total_enc"]
        total_decrypted = self.priv.decrypt(int(total_enc_hex, 16))
        self.assertEqual(total_decrypted, 62000)

if __name__ == '__main__':
    unittest.main()

