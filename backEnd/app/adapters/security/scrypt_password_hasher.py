"""PasswordHasherPort backed by the standard library's scrypt (memory-hard KDF)."""

import base64
import hashlib
import hmac
import secrets

_ALGORITHM = "scrypt"


def _b64encode(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


class ScryptPasswordHasher:
    """Hashes as `scrypt$n$r$p$salt_b64$hash_b64` with a random 16-byte salt per password."""

    def __init__(self, n: int = 2**14, r: int = 8, p: int = 1, dklen: int = 32) -> None:
        self._n = n
        self._r = r
        self._p = p
        self._dklen = dklen

    @staticmethod
    def _derive(password: str, salt: bytes, n: int, r: int, p: int, dklen: int) -> bytes:
        return hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=n,
            r=r,
            p=p,
            dklen=dklen,
            maxmem=256 * n * r,
        )

    def hash(self, password: str) -> str:
        salt = secrets.token_bytes(16)
        digest = self._derive(password, salt, self._n, self._r, self._p, self._dklen)
        params = [str(self._n), str(self._r), str(self._p)]
        return "$".join([_ALGORITHM, *params, _b64encode(salt), _b64encode(digest)])

    def verify(self, password: str, hashed: str) -> bool:
        try:
            algorithm, n, r, p, salt_b64, digest_b64 = hashed.split("$")
            if algorithm != _ALGORITHM:
                return False
            salt = base64.b64decode(salt_b64, validate=True)
            expected = base64.b64decode(digest_b64, validate=True)
            # A shorter digest would still match (scrypt output is prefix-stable), so a
            # truncated hash must never verify.
            if len(expected) != self._dklen or len(salt) < 16:
                return False
            candidate = self._derive(password, salt, int(n), int(r), int(p), len(expected))
        except (ValueError, TypeError):
            return False
        return hmac.compare_digest(candidate, expected)
