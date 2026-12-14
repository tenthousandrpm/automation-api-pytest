from typing import Any

import httpx


class HttpClient:
    """Sends every request to the Backend, with a login token if it was given one."""

    def __init__(self, connection: httpx.Client, token: str | None = None) -> None:
        self._connection = connection
        self._headers = {"Authorization": f"Token {token}"} if token else {}

    def with_token(self, token: str) -> "HttpClient":
        """Return a client for a logged-in user. This client stays as it is."""
        return HttpClient(self._connection, token)

    def request(
        self, method: str, path: str, *, json: Any = None, params: Any = None
    ) -> httpx.Response:
        return self._connection.request(
            method, path, json=json, params=params, headers=self._headers
        )
