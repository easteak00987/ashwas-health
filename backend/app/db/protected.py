"""Authenticated field encryption. Equality-searchable identifiers use AES-SIV."""
import base64
import json
import os
from contextvars import ContextVar
from functools import lru_cache

from cryptography.hazmat.primitives.ciphers.aead import AESSIV
from sqlalchemy import JSON, Text, TypeDecorator

demo_scope = ContextVar("demo_scope", default=None)


@lru_cache(maxsize=1)
def cipher():
    key = os.getenv("ASHWAS_FIELD_KEY", "")
    if not key:
        raise RuntimeError("ASHWAS_FIELD_KEY required for PostgreSQL")
    return AESSIV(base64.b64decode(key, validate=True))


class Protected(TypeDecorator):
    impl = Text
    cache_ok = True

    def __init__(self, label, searchable=False, structured=False):
        super().__init__()
        self.label = label
        self.searchable = searchable
        self.structured = structured

    def load_dialect_impl(self, dialect):
        return dialect.type_descriptor(JSON() if self.structured else Text())

    def process_bind_param(self, value, dialect):
        if value is None or dialect.name == "sqlite":
            return value
        nonce = b"" if self.searchable else os.urandom(16)
        raw = json.dumps(value, ensure_ascii=False, allow_nan=False).encode()
        result = cipher().encrypt(raw, [self.label.encode(), nonce])
        return "enc1:" + base64.b64encode(nonce + result).decode()

    def process_result_value(self, value, dialect):
        if value is None or dialect.name == "sqlite":
            return value
        if not isinstance(value, str) or not value.startswith("enc1:"):
            raise ValueError("Unmigrated protected field")
        data = base64.b64decode(value[5:], validate=True)
        offset = 0 if self.searchable else 16
        raw = cipher().decrypt(data[offset:], [self.label.encode(), data[:offset]])
        return json.loads(raw)
