"""Application envelope encryption for synthetic sensitive fields."""

import os
from collections.abc import Mapping

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


class TamperedCiphertext(ValueError):
    pass


class EnvelopeCipher:
    def __init__(self, keys: Mapping[int, bytes], *, active_version: int):
        if active_version not in keys:
            raise ValueError("active key version is unavailable")
        if any(len(key) != 32 for key in keys.values()):
            raise ValueError("AES-256 keys must be 32 bytes")
        self.keys = dict(keys)
        self.active_version = active_version

    def encrypt(
        self, plaintext: str, *, record_id: str, field_name: str, version: int | None = None
    ) -> bytes:
        key_version = self.active_version if version is None else version
        key = self.keys.get(key_version)
        if key is None:
            raise ValueError("unknown key version")
        nonce = os.urandom(12)
        associated_data = self._associated_data(record_id, field_name)
        ciphertext = AESGCM(key).encrypt(nonce, plaintext.encode("utf-8"), associated_data)
        return bytes([key_version]) + nonce + ciphertext

    def decrypt(self, encrypted: bytes, *, record_id: str, field_name: str) -> str:
        if len(encrypted) < 1 + 12 + 16:
            raise TamperedCiphertext("ciphertext is too short")
        key = self.keys.get(encrypted[0])
        if key is None:
            raise TamperedCiphertext("unknown key version")
        try:
            plaintext = AESGCM(key).decrypt(
                encrypted[1:13], encrypted[13:], self._associated_data(record_id, field_name)
            )
        except (InvalidTag, ValueError) as error:
            raise TamperedCiphertext("ciphertext authentication failed") from error
        try:
            return plaintext.decode("utf-8")
        except UnicodeDecodeError as error:
            raise TamperedCiphertext("ciphertext is not valid UTF-8") from error

    def rotate(
        self, encrypted: bytes, *, record_id: str, field_name: str, new_version: int
    ) -> bytes:
        return self.encrypt(
            self.decrypt(encrypted, record_id=record_id, field_name=field_name),
            record_id=record_id,
            field_name=field_name,
            version=new_version,
        )

    @staticmethod
    def _associated_data(record_id: str, field_name: str) -> bytes:
        return f"{record_id}|{field_name}|schema-1".encode()
