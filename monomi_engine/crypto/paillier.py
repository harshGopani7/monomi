import math
import secrets
from Crypto.Util import number

class PaillierPublicKey:
    def __init__(self, n: int, g: int = None):
        self.n = n
        self.n_sq = n * n
        self.g = g if g is not None else (n + 1)

    def encrypt(self, m: int, r: int = None) -> int:
        """
        Encrypts an integer message m.
        c = (g^m * r^n) mod n^2
        With g = n + 1: (1 + n)^m mod n^2 = (1 + m*n) mod n^2.
        """
        if m < 0:
            m = m % self.n
        if r is None:
            while True:
                r = secrets.randbelow(self.n - 1) + 1
                if math.gcd(r, self.n) == 1:
                    break
        gm = (1 + (m % self.n) * self.n) % self.n_sq
        rn = pow(r, self.n, self.n_sq)
        return (gm * rn) % self.n_sq

    def add(self, c1: int, c2: int) -> int:
        """Homomorphic addition: E(m1) * E(m2) mod n^2 = E(m1 + m2)"""
        return (c1 * c2) % self.n_sq

    def mul_scalar(self, c: int, k: int) -> int:
        """Homomorphic scalar multiplication: E(m)^k mod n^2 = E(k * m)"""
        if k < 0:
            k = k % self.n
        return pow(c, k, self.n_sq)


class PaillierPrivateKey:
    def __init__(self, p: int, q: int, pub_key: PaillierPublicKey = None):
        self.p = p
        self.q = q
        self.n = p * q
        self.n_sq = self.n * self.n
        self.lambda_val = math.lcm(p - 1, q - 1)
        # L(u) = (u - 1) // n
        # u = g^lambda mod n^2 = (1 + n)^lambda mod n^2 = 1 + lambda * n mod n^2
        # L(u) = lambda
        # mu = lambda^(-1) mod n
        self.mu = pow(self.lambda_val, -1, self.n)
        if pub_key is None:
            self.pub_key = PaillierPublicKey(self.n, self.n + 1)
        else:
            self.pub_key = pub_key

    def decrypt(self, c: int) -> int:
        """
        Decrypts ciphertext c.
        m = L(c^lambda mod n^2) * mu mod n
        Handles signed integers using two's complement-like boundary (n // 2).
        """
        u = pow(c, self.lambda_val, self.n_sq)
        l_u = (u - 1) // self.n
        m = (l_u * self.mu) % self.n
        if m > self.n // 2:
            m = m - self.n
        return m


def generate_paillier_keypair(bits: int = 512):
    p = number.getPrime(bits // 2)
    q = number.getPrime(bits // 2)
    while p == q:
        q = number.getPrime(bits // 2)
    pub = PaillierPublicKey(p * q, p * q + 1)
    priv = PaillierPrivateKey(p, q, pub)
    return pub, priv

