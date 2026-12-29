import os

import pytest

from app.core.encryption import EnvelopeCipher, TamperedCiphertext


def test_envelope_cipher_round_trip_tamper_detection_and_rotation():
    first = os.urandom(32)
    second = os.urandom(32)
    cipher = EnvelopeCipher({1: first, 2: second}, active_version=1)
    encrypted = cipher.encrypt("synthetic-value", record_id="record-1", field_name="owner_ref")
    assert (
        cipher.decrypt(encrypted, record_id="record-1", field_name="owner_ref") == "synthetic-value"
    )
    with pytest.raises(TamperedCiphertext):
        cipher.decrypt(
            encrypted[:-1] + bytes([encrypted[-1] ^ 1]),
            record_id="record-1",
            field_name="owner_ref",
        )
    rotated = cipher.rotate(encrypted, record_id="record-1", field_name="owner_ref", new_version=2)
    assert rotated != encrypted
    assert (
        cipher.decrypt(rotated, record_id="record-1", field_name="owner_ref") == "synthetic-value"
    )
    with pytest.raises(TamperedCiphertext):
        cipher.decrypt(rotated, record_id="other", field_name="owner_ref")
