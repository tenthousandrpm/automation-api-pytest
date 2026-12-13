import httpx

from framework.http_client import HttpClient


class TagsClient:
    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def list(self) -> httpx.Response:
        return self._http.request("GET", "/tags")
