from collections.abc import Mapping

import httpx

from framework.http_client import HttpClient


class UsersClient:
    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def register(self, user: Mapping[str, object]) -> httpx.Response:
        return self._http.request("POST", "/users", json={"user": user})

    def login(self, *, email: str, password: str) -> httpx.Response:
        credentials = {"email": email, "password": password}
        return self._http.request("POST", "/users/login", json={"user": credentials})

    def get_current(self) -> httpx.Response:
        return self._http.request("GET", "/user")
