import os, secrets
from dataclasses import dataclass

@dataclass
class SolanaSigner:
    secret: bytes

    @staticmethod
    def from_file(path: str):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if not os.path.exists(path):
            key = secrets.token_bytes(64)
            with open(path, "wb") as f:
                f.write(key)
        with open(path, "rb") as f:
            key = f.read()
        return SolanaSigner(secret=key)

    def pubkey(self) -> str:
        return "RobotPubkey" + str(abs(hash(self.secret)) % 1000000)
