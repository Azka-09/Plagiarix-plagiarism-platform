import pytest

from app.core.security import create_access_token, decode_access_token, hash_password, verify_password
from app.services import storage


def test_password_hashing():
    hashed = hash_password("Secret123")
    assert hashed != "Secret123" and verify_password("Secret123", hashed) and not verify_password("nope", hashed)


def test_jwt_round_trip():
    payload = decode_access_token(create_access_token(5, "teacher"))
    assert payload["sub"] == "5" and payload["role"] == "teacher"


@pytest.mark.parametrize("path", ["../../etc/passwd", "/etc/passwd", "1/../../outside.txt"])
def test_storage_rejects_path_traversal(path):
    with pytest.raises(storage.StorageError):
        storage.resolve(path)


def test_storage_save_stays_inside_upload_dir():
    relative = storage.save(3, ".txt", b"data")
    assert storage.resolve(relative).read_bytes() == b"data"
    storage.delete(relative)
