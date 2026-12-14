from collections.abc import Mapping

import httpx

from framework.http_client import HttpClient


class CommentsClient:
    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def add(self, slug: str, comment: Mapping[str, object]) -> httpx.Response:
        return self._http.request("POST", f"/articles/{slug}/comments", json={"comment": comment})

    def list(self, slug: str) -> httpx.Response:
        return self._http.request("GET", f"/articles/{slug}/comments")

    def delete(self, slug: str, comment_id: object) -> httpx.Response:
        return self._http.request("DELETE", f"/articles/{slug}/comments/{comment_id}")
