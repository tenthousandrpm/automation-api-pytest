"""Sends the Backend requests that Schemathesis generates from the Official Spec.

Run it with `make fuzz`. Extra arguments go to `schemathesis run`, and the settings that don't
change between runs are in schemathesis.toml.
"""

import os
import sys

import httpx

from framework.clients.users import UsersClient
from framework.data import new_user
from framework.http_client import HttpClient
from framework.official_spec import SPEC_FILE
from framework.settings import Settings


def main() -> None:
    api_url = Settings().api_url
    with httpx.Client(base_url=api_url) as connection:
        response = UsersClient(HttpClient(connection)).register(new_user())
        response.raise_for_status()
    os.environ["FUZZ_TOKEN"] = response.json()["user"]["token"]

    command = ["schemathesis", "run", str(SPEC_FILE), "--url", api_url, *sys.argv[1:]]
    os.execvp(command[0], command)


if __name__ == "__main__":
    main()
