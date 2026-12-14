from typing import Any

import allure
import httpx


class HttpClient:
    """Sends every request to the Backend, with a login token if it was given one.

    Each request and response is attached to the Allure report in full. Nothing is hidden, because
    the credentials and tokens belong to throwaway users.
    """

    def __init__(self, connection: httpx.Client, token: str | None = None) -> None:
        self._connection = connection
        self._headers = {"Authorization": f"Token {token}"} if token else {}

    def with_token(self, token: str) -> "HttpClient":
        """Return a client for a logged-in user. This client stays as it is."""
        return HttpClient(self._connection, token)

    def request(
        self,
        method: str,
        path: str,
        *,
        json: Any = None,
        raw_json: str | None = None,
        params: Any = None,
    ) -> httpx.Response:
        """Send a request. `raw_json` is sent as it is, so it can be JSON that isn't valid."""
        headers = dict(self._headers)
        if raw_json is not None:
            headers["Content-Type"] = "application/json"
        request = self._connection.build_request(
            method, path, json=json, content=raw_json, params=params, headers=headers
        )
        endpoint = f"{method} {request.url.raw_path.decode()}"
        # Attached before sending, so that it is in the report even if no response arrives.
        _attach(
            f"Request: {endpoint}",
            f"{method} {request.url}",
            request.headers,
            request.content,
        )
        response = self._connection.send(request)
        _attach(
            f"Response: {response.status_code} to {endpoint}",
            f"{response.http_version} {response.status_code} {response.reason_phrase}",
            response.headers,
            response.content,
        )
        return response


def _attach(name: str, first_line: str, headers: httpx.Headers, body: bytes) -> None:
    """Attach one HTTP message to the current test, if a report is being recorded."""
    lines = [first_line]
    lines += [f"{_decode(key)}: {_decode(value)}" for key, value in headers.raw]
    text = "\n".join(lines) + "\n\n" + _decode(body)
    allure.attach(text, name=name, attachment_type=allure.attachment_type.TEXT)


def _decode(content: bytes) -> str:
    """Show bytes that aren't valid UTF-8 as \\x escapes, so that none are lost."""
    return content.decode(errors="backslashreplace")
