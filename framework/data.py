"""Small functions that create test data with readable defaults and unique names."""

from random import choices
from typing import TypedDict
from uuid import uuid4


class NewUser(TypedDict):
    username: str
    email: str
    password: str


class NewArticle(TypedDict):
    title: str
    description: str
    body: str
    tagList: list[str]


class NewComment(TypedDict):
    body: str


def unique(prefix: str) -> str:
    return f"{prefix}-{uuid4().hex[:12]}"


def unique_whitespace() -> str:
    """Blank text that no other test has used, in case the Backend accepts it as a username."""
    return "".join(choices(" \t", k=40))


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


def credentials(user: NewUser) -> dict[str, object]:
    """The part of a user's details that they log in with."""
    return {"email": user["email"], "password": user["password"]}


def new_article(*, title: str | None = None) -> NewArticle:
    """An article with two tags."""
    if title is None:
        title = unique("How to train your dragon")
    return {
        "title": title,
        "description": "Ever wonder how?",
        "body": "You have to believe",
        "tagList": [unique("dragons"), unique("training")],
    }


def new_comment() -> NewComment:
    return {"body": unique("His name was my name too")}
