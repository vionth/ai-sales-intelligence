from app.core.security import hash_password, verify_password


def test_password_is_hashed_and_verifiable():
    hashed = hash_password("correct-horse-1")
    assert hashed != "correct-horse-1"
    assert verify_password("correct-horse-1", hashed)
    assert not verify_password("wrong-password", hashed)
