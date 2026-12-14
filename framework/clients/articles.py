from collections.abc import Mapping

import httpx

from framework.http_client import HttpClient


class ArticlesClient:
    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def create(self, article: Mapping[str, object]) -> httpx.Response:
        return self._http.request("POST", "/articles", json={"article": article})

    def list(self, **query: object) -> httpx.Response:
        """List articles, with any filters, `limit` and `offset` as keyword arguments."""
        return self._http.request("GET", "/articles", params=query)

    def feed(self, **query: object) -> httpx.Response:
        """List articles by followed authors, with `limit` and `offset` as keyword arguments."""
        return self._http.request("GET", "/articles/feed", params=query)

    def get(self, slug: str) -> httpx.Response:
        return self._http.request("GET", f"/articles/{slug}")

    def update(self, slug: str, changes: Mapping[str, object]) -> httpx.Response:
        return self._http.request("PUT", f"/articles/{slug}", json={"article": changes})

    def delete(self, slug: str) -> httpx.Response:
        return self._http.request("DELETE", f"/articles/{slug}")

    def favorite(self, slug: str) -> httpx.Response:
        return self._http.request("POST", f"/articles/{slug}/favorite")

    def unfavorite(self, slug: str) -> httpx.Response:
        return self._http.request("DELETE", f"/articles/{slug}/favorite")
