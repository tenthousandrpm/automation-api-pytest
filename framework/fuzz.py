"""Sends the Backend requests that Schemathesis generates from the Official Spec.

Run it with `make fuzz`. Extra arguments go to `schemathesis run`, and the settings that don't
change between runs are in schemathesis.toml, which also loads `LoggedInUser` from this file.
"""

import os
import sys
from typing import Any

import httpx
import schemathesis
from schemathesis.filters import HasAPIOperation

from framework.clients.articles import ArticlesClient
from framework.clients.users import UsersClient
from framework.data import new_article, new_user
from framework.http_client import HttpClient
from framework.official_spec import SPEC_FILE
from framework.settings import Settings


def register(connection: httpx.Client) -> str:
    """Register a new user and return their login token."""
    response = UsersClient(HttpClient(connection)).register(new_user())
    response.raise_for_status()
    return str(response.json()["user"]["token"])


def needs_login(context: HasAPIOperation) -> bool:
    return bool(context.operation.definition.raw.get("security"))


# The Backend's tokens expire after 5 minutes, so a longer run continues as another new user.
# Logging in again as the same user could fail, because generated requests change their password.
@schemathesis.auth(refresh_interval=240).apply_to(needs_login)
class LoggedInUser:
    """Sends a valid token to the endpoints that need a login in the Official Spec."""

    def get(self, case: schemathesis.Case[Any], context: schemathesis.AuthContext) -> str:
        with httpx.Client(base_url=Settings().api_url) as connection:
            return register(connection)

    def set(
        self, case: schemathesis.Case[Any], data: str, context: schemathesis.AuthContext
    ) -> None:
        case.headers["Authorization"] = f"Token {data}"


def main() -> None:
    api_url = Settings().api_url
    # Someone else's article, so that there is a user to follow even on an empty Backend.
    with httpx.Client(base_url=api_url) as connection:
        author = HttpClient(connection).with_token(register(connection))
        ArticlesClient(author).create(new_article()).raise_for_status()

    # With `-m`, unlike the `schemathesis` command, this file can import the rest of the framework.
    command = [sys.executable, "-m", "schemathesis.cli", "run", str(SPEC_FILE), "--url", api_url]
    os.execv(sys.executable, command + sys.argv[1:])


if __name__ == "__main__":
    main()
