from __future__ import annotations

import threading

import pytest

from backend.app.modules.auth.hasher import PasswordHasher
from backend.app.shared.errors import AppError

PASSWORD = "SuperSecretPassword123"


# AUTH-U-04 (НФТ-1): параметры Argon2id.
def test_auth_u_04_argon2id_parameters() -> None:
    hasher = PasswordHasher()
    digest = hasher.hash_password(PASSWORD)
    assert digest.startswith("$argon2id$v=19$m=19456,t=2,p=1$")
    assert hasher.verify_password(digest, PASSWORD) is True
    assert hasher.verify_password(digest, "WrongPassword123456") is False


# AUTH-U-05 (НФТ-2): очередь воркера — 1 в работе + 10 в очереди, 12-й сразу 429.
def test_auth_u_05_worker_queue_overflow() -> None:
    hasher = PasswordHasher()
    started = threading.Event()
    release = threading.Event()

    def blocking() -> str:
        started.set()
        assert release.wait(10)
        return "blocking"

    first = hasher.submit(blocking)
    assert started.wait(5)

    queued = [hasher.submit(lambda: "queued") for _ in range(10)]

    with pytest.raises(AppError) as exc:
        hasher.submit(lambda: "overflow")
    assert exc.value.status_code == 429

    release.set()
    assert first.result(5) == "blocking"
    assert [future.result(5) for future in queued] == ["queued"] * 10
    assert hasher.submit(lambda: "after").result(5) == "after"
