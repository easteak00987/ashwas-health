import pytest
from cryptography.exceptions import InvalidTag
from app.db.snapshot import encrypt, decrypt


def test_snapshot_authentication():
    key = bytes(range(32))
    data = b"private test data"
    blob = encrypt(data, key)
    assert blob != encrypt(data, key)
    assert decrypt(blob, key) == data
    with pytest.raises(InvalidTag):
        decrypt(blob, bytes(32))
    with pytest.raises(InvalidTag):
        decrypt(blob[:-1] + bytes([blob[-1] ^ 1]), key)
