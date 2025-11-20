
import os
from dataclasses import dataclass
from typing import ClassVar

from cryptography.hazmat.primitives.asymmetric import ed25519
from cryptography.hazmat.primitives import serialization


_ALPHABET = b"123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def _b58_encode(data: bytes) -> str:
    # Minimal base58 implementation so we do not need extra dependencies.
    n = int.from_bytes(data, "big")
    out = bytearray()
    while n > 0:
        n, rem = divmod(n, 58)
        out.append(_ALPHABET[rem])
    # Preserve leading zeros as "1".
    for b in data:
        if b == 0:
            out.append(_ALPHABET[0])
        else:
            break
    return bytes(reversed(out)).decode("ascii")


@dataclass
class SolanaSigner:
    """
    Small helper around an ed25519 keypair compatible with Solana.

    The private key is stored as raw bytes in a file on disk. The public
    key is exposed as a base58 string that can be reused in on chain
    config or for debugging with common Solana tooling.
    """

    private_key: ed25519.Ed25519PrivateKey
    path: str

    DEFAULT_KEY_PATH: ClassVar[str] = os.path.join(
        os.path.expanduser("~"), ".demech", "robot.key"
    )

    @staticmethod
    def from_file(path: str | None = None) -> "SolanaSigner":
        if path is None or path == "":
            path = SolanaSigner.DEFAULT_KEY_PATH

        os.makedirs(os.path.dirname(path), exist_ok=True)

        if os.path.exists(path):
            with open(path, "rb") as f:
                raw = f.read()
            private = ed25519.Ed25519PrivateKey.from_private_bytes(raw)
        else:
            private = ed25519.Ed25519PrivateKey.generate()
            raw = private.private_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PrivateFormat.Raw,
                encryption_algorithm=serialization.NoEncryption(),
            )
            with open(path, "wb") as f:
                f.write(raw)

        return SolanaSigner(private_key=private, path=path)

    def pubkey(self) -> str:
        """
        Return the public key in base58 encoding, like a Solana address.
        """
        public = self.private_key.public_key()
        pub_bytes = public.public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        return _b58_encode(pub_bytes)
