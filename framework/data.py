"""Small functions that create test data with readable defaults and unique names."""

from typing import TypedDict
from uuid import uuid4


class NewUser(TypedDict):
    username: str
    email: str
    password: str


def unique(prefix: str) -> str:
    return f"{prefix}-{uuid4().hex[:12]}"


def new_user(
    *,
    username: str | None = None,
    email: str | None = None,
    password: str = "correct-horse-battery",
) -> NewUser:
    if username is None:
        username = unique("user")
    if email is None:
        email = f"{unique('user')}@example.com"
    return {"username": username, "email": email, "password": password}
