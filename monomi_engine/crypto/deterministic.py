import hmac
import hashlib
from Crypto.Cipher import AES

class DeterministicCipher:
    """
    Deterministic encryption scheme (DET) for equality and grouping.
    Uses AES-ECB or AES-CBC with a fixed IV derived from HMAC of plaintext,
    or AES-SIV (Synthetic IV) / keyed HMAC-PRF for tokenization.
    Here we implement AES-128-CBC with IV = HMAC-SHA256(key_iv, plaintext)[:16],
    producing identical ciphertexts for identical plaintexts under the same key.
    """
    def __init__(self, key: bytes = None):
        if key is None:
            self.key = b"MONOMI_DET_KEY_0123456789ABCDEF"
        else:
            self.key = key
        self.mac_key = hashlib.sha256(self.key + b":mac").digest()
        self.enc_key = hashlib.sha256(self.key + b":enc").digest()[:16]

    def _pad(self, data: bytes) -> bytes:
        pad_len = 16 - (len(data) % 16)
        return data + bytes([pad_len] * pad_len)

    def _unpad(self, data: bytes) -> bytes:
        pad_len = data[-1]
        return data[:-pad_len]

    def encrypt(self, val) -> str:
        if val is None:
            return "NULL"
        val_str = str(val)
        val_bytes = val_str.encode("utf-8")
        iv = hmac.new(self.mac_key, val_bytes, hashlib.sha256).digest()[:16]
        cipher = AES.new(self.enc_key, AES.MODE_CBC, iv)
        padded = self._pad(val_bytes)
        ct = cipher.encrypt(padded)
        return (iv + ct).hex()

    def decrypt(self, ct_hex: str) -> str:
        if ct_hex == "NULL" or not ct_hex:
            return None
        ct_bytes = bytes.fromhex(ct_hex)
        iv = ct_bytes[:16]
        ct = ct_bytes[16:]
        cipher = AES.new(self.enc_key, AES.MODE_CBC, iv)
        padded = cipher.decrypt(ct)
        val_bytes = self._unpad(padded)
        return val_bytes.decode("utf-8")

