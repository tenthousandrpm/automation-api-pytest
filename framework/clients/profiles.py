import httpx

from framework.http_client import HttpClient


class ProfilesClient:
    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def get(self, username: str) -> httpx.Response:
        return self._http.request("GET", f"/profiles/{username}")

    def follow(self, username: str) -> httpx.Response:
        return self._http.request("POST", f"/profiles/{username}/follow")

    def unfollow(self, username: str) -> httpx.Response:
        return self._http.request("DELETE", f"/profiles/{username}/follow")
