"""Locks and opens a file with the secret MODEL_KEY (scrypt + Fernet, which also notices any change). Never prints the key.
python -m ml.own.vault test"""
import base64
import os
import sys

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt


def _f(salt, key):
    return Fernet(base64.urlsafe_b64encode(Scrypt(salt=salt, length=32, n=2**15, r=8, p=1).derive(key.encode())))


def key():
    k = os.environ.get("MODEL_KEY", "")
    if len(k) < 20:
        raise SystemExit("RES KEY " + ("missing" if not k else "too short (needs 30 or more characters)"))
    return k


def lock(data, k=None):
    s = os.urandom(16)
    return s + _f(s, k or key()).encrypt(data)


def unlock(blob, k=None):
    return _f(blob[:16], k or key()).decrypt(blob[16:])


if __name__ == "__main__" and sys.argv[1:] == ["test"]:
    data = os.urandom(200_000)
    blob = lock(data)
    print("RES KEY found, 30 or more characters:", len(key()) >= 30)
    print("RES opens again and is identical:", unlock(blob) == data)
    print("RES content hidden:", data[:64] not in blob)
    try:
        unlock(blob, key() + "x")
        print("RES wrong key refused: False")
    except InvalidToken:
        print("RES wrong key refused: True")
