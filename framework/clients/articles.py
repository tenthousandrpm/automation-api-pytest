from collections.abc import Mapping

import httpx

from framework.http_client import HttpClient


class ArticlesClient:
    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def create(self, article: Mapping[str, object]) -> httpx.Response:
        return self._http.request("POST", "/articles", json={"article": article})

    def get(self, slug: str) -> httpx.Response:
        return self._http.request("GET", f"/articles/{slug}")

    def update(self, slug: str, changes: Mapping[str, object]) -> httpx.Response:
        return self._http.request("PUT", f"/articles/{slug}", json={"article": changes})

    def delete(self, slug: str) -> httpx.Response:
        return self._http.request("DELETE", f"/articles/{slug}")
