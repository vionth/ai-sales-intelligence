import pytest
from dotenv import dotenv_values
from pydantic import ValidationError

from app.core.config import ENV_FILE, Settings


def test_example_jwt_secret_is_rejected():
    example = dotenv_values(ENV_FILE.with_name(".env.example"))["JWT_SECRET"]
    with pytest.raises(ValidationError):
        Settings(jwt_secret=example)
