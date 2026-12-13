from collections.abc import Mapping

import httpx

from framework.http_client import HttpClient


class UsersClient:
    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def register(self, user: Mapping[str, object]) -> httpx.Response:
        return self._http.request("POST", "/users", json={"user": user})

    def login(self, credentials: Mapping[str, object]) -> httpx.Response:
        return self._http.request("POST", "/users/login", json={"user": credentials})

    def get_current(self) -> httpx.Response:
        return self._http.request("GET", "/user")

    def update_current(self, changes: Mapping[str, object]) -> httpx.Response:
        return self._http.request("PUT", "/user", json={"user": changes})
