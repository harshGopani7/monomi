from monomi_engine.crypto.paillier import PaillierPublicKey
from monomi_engine.crypto.deterministic import DeterministicCipher
from monomi_engine.crypto.ope import LinearOPE
from monomi_engine.server.db_server import MonomiDatabaseServer

SCHEMA_ENCRYPTED_ORDERS = """
CREATE TABLE IF NOT EXISTS orders_enc (
    o_orderkey TEXT PRIMARY KEY,       -- DET encrypted
    o_custkey TEXT,                    -- DET encrypted
    o_orderstatus TEXT,                -- DET encrypted
    o_totalprice TEXT,                 -- Paillier encrypted (hex)
    o_orderdate TEXT                   -- DET encrypted
);
"""

SCHEMA_ENCRYPTED_LINEITEM = """
CREATE TABLE IF NOT EXISTS lineitem_enc (
    l_orderkey TEXT,                   -- DET encrypted
    l_partkey TEXT,                    -- DET encrypted
    l_suppkey TEXT,                    -- DET encrypted
    l_linenumber INTEGER,              -- Plaintext integer
    l_quantity TEXT,                   -- Paillier encrypted (hex)
    l_quantity_ope INTEGER,            -- Order-Preserving Encrypted (for server-side range queries)
    l_extendedprice TEXT,              -- Paillier encrypted (hex)
    l_discount REAL,                   -- Plaintext scalar factor (e.g., 0.10)
    l_tax REAL,                        -- Plaintext scalar factor (e.g., 0.05)
    -- Per-row Precomputed Columns (Phase 3 Optimization)
    l_net_revenue TEXT,                -- Paillier encrypted: extendedprice * (1 - discount)
    l_gross_cost TEXT                  -- Paillier encrypted: extendedprice * (1 - discount) * (1 + tax)
);
"""

def setup_encrypted_schema(server: MonomiDatabaseServer):
    server.execute(SCHEMA_ENCRYPTED_ORDERS)
    server.execute(SCHEMA_ENCRYPTED_LINEITEM)

def populate_synthetic_data(server: MonomiDatabaseServer, pub_key: PaillierPublicKey, det_cipher: DeterministicCipher, ope_cipher: LinearOPE = None):
    setup_encrypted_schema(server)
    if ope_cipher is None:
        ope_cipher = LinearOPE()

    # 1. Populate Orders
    raw_orders = [
        (1, 101, 'F', 15000, '2026-01-01'),
        (2, 102, 'O', 22000, '2026-01-02'),
        (3, 101, 'F', 35000, '2026-01-03'),
        (4, 103, 'P', 8000,  '2026-01-04'),
        (5, 102, 'F', 12000, '2026-01-05'),
    ]

    for o_key, c_key, status, price, o_date in raw_orders:
        enc_o_key = det_cipher.encrypt(o_key)
        enc_c_key = det_cipher.encrypt(c_key)
        enc_status = det_cipher.encrypt(status)
        enc_price = hex(pub_key.encrypt(price))
        enc_date = det_cipher.encrypt(o_date)

        server.execute(
            "INSERT INTO orders_enc VALUES (?, ?, ?, ?, ?)",
            (enc_o_key, enc_c_key, enc_status, enc_price, enc_date)
        )

    # 2. Populate Lineitem with precomputation and OPE
    # (ord_key, part_key, supp_key, line_num, qty, ext_price, disc, tax)
    raw_lineitems = [
        (1, 1001, 501, 1, 10, 1000, 0.10, 0.05), # net: 900, gross: 945
        (1, 1002, 502, 2, 20, 2500, 0.00, 0.08), # net: 2500, gross: 2700
        (2, 1001, 501, 1, 5,  500,  0.20, 0.05), # net: 400, gross: 420
        (3, 1003, 503, 1, 15, 3000, 0.05, 0.07), # net: 2850, gross: 3050
        (3, 1001, 501, 2, 25, 5000, 0.10, 0.05), # net: 4500, gross: 4725
        (5, 1002, 502, 1, 30, 4000, 0.15, 0.08), # net: 3400, gross: 3672
    ]

    for ord_key, part_key, supp_key, line_num, qty, ext_price, disc, tax in raw_lineitems:
        enc_ord = det_cipher.encrypt(ord_key)
        enc_part = det_cipher.encrypt(part_key)
        enc_supp = det_cipher.encrypt(supp_key)
        enc_qty = hex(pub_key.encrypt(qty))
        ope_qty = ope_cipher.encrypt(qty)
        enc_ext_price = hex(pub_key.encrypt(ext_price))

        # Materialize precomputed values:
        net_val = int(round(ext_price * (1.0 - disc)))
        gross_val = int(round(ext_price * (1.0 - disc) * (1.0 + tax)))
        enc_net = hex(pub_key.encrypt(net_val))
        enc_gross = hex(pub_key.encrypt(gross_val))

        server.execute(
            "INSERT INTO lineitem_enc VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (enc_ord, enc_part, enc_supp, line_num, enc_qty, ope_qty, enc_ext_price, disc, tax, enc_net, enc_gross)
        )
