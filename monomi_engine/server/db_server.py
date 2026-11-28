import sqlite3
import json
from monomi_engine.crypto.paillier import PaillierPublicKey

class PaillierSumAggregate:
    """
    SQLite aggregate function implementing PAILLIER_SUM(ciphertext).
    Homomorphically multiplies all incoming ciphertexts modulo n^2.
    """
    def __init__(self, n_sq_hex: str):
        self.n_sq = int(n_sq_hex, 16)
        self.accumulator = 1  # E(0) neutral element in multiplication is 1

    def step(self, value):
        if value is None:
            return
        c = int(str(value), 16) if isinstance(value, str) else int(value)
        self.accumulator = (self.accumulator * c) % self.n_sq

    def finalize(self):
        return hex(self.accumulator)


class MonomiDatabaseServer:
    def __init__(self, db_path: str = ":memory:", pub_key: PaillierPublicKey = None):
        self.db_path = db_path
        self.pub_key = pub_key
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self._register_udfs()

    def _register_udfs(self):
        # Register PAILLIER_SUM aggregate
        # We wrap it with a factory that injects self.pub_key.n_sq
        n_sq_hex = hex(self.pub_key.n_sq) if self.pub_key else "0x1"
        
        class BoundPaillierSum:
            def __init__(self):
                self.agg = PaillierSumAggregate(n_sq_hex)

            def step(self, value):
                self.agg.step(value)

            def finalize(self):
                return self.agg.finalize()

        self.conn.create_aggregate("PAILLIER_SUM", 1, BoundPaillierSum)

        # Register deterministic equality helper if needed
        self.conn.create_function("DET_EQUALS", 2, lambda a, b: 1 if a == b else 0)

    def execute(self, query: str, params=()):
        cursor = self.conn.cursor()
        cursor.execute(query, params)
        if cursor.description:
            cols = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
            return [dict(zip(cols, row)) for row in rows]
        self.conn.commit()
        return []

    def close(self):
        self.conn.close()

