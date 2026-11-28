class LinearOPE:
    """
    Order-Preserving Encryption (OPE) prototype for range queries (<, <=, >, >=, BETWEEN).
    In a full production MONOMI engine, Boldyreva et al. (mOPE / OPE) or order-revealing
    encryption (ORE) is employed.
    Here we implement an affine order-preserving mapping with secret pseudo-random key parameters:
        c = slope * plaintext + offset
    Preserves strict numerical ordering:
        m1 < m2 <=> OPE(m1) < OPE(m2)
    allowing range filters (e.g. l_quantity < 20) to be evaluated directly by the server.
    """
    def __init__(self, slope: int = 1009, offset: int = 4253):
        self.slope = slope
        self.offset = offset

    def encrypt(self, plain_val: int) -> int:
        return self.slope * int(plain_val) + self.offset

    def decrypt(self, cipher_val: int) -> int:
        return (int(cipher_val) - self.offset) // self.slope

