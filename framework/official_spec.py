from collections.abc import Iterable
from pathlib import Path
from typing import Any

import httpx
import yaml
from openapi_core import OpenAPI
from openapi_core.datatypes import RequestParameters
from openapi_core.deserializing.media_types.exceptions import MediaTypeDeserializeError
from openapi_core.exceptions import OpenAPIError
from openapi_core.validation.schemas.exceptions import InvalidSchemaValue

SPEC_FILE = Path(__file__).parents[1] / "backend/realworld/specs/api/openapi.yml"


class OfficialSpec:
    """Checks responses against the Official Spec."""

    def __init__(self, api_url: str) -> None:
        spec = yaml.safe_load(SPEC_FILE.read_text(encoding="utf-8"))
        # The spec lists the public demo API. Look for its endpoints on the tested Backend instead.
        spec["servers"] = [{"url": str(httpx.URL(api_url)).rstrip("/")}]
        # Empty `content` means no body, but openapi-core then reports the body as missing.
        # It handles a response without `content` correctly.
        for documented in spec["components"]["responses"].values():
            if not documented.get("content"):
                documented.pop("content", None)
        self._openapi = OpenAPI.from_dict(spec)

    def check(self, response: httpx.Response) -> None:
        """Fail unless the spec lists this status code for the endpoint and the body matches it."""
        __tracebackhide__ = True
        request = response.request
        try:
            self._openapi.validate_response(_Request(request), _Response(response))
        except OpenAPIError as error:
            problems = "\n".join(f"  {problem}" for problem in _describe(error))
            raise AssertionError(
                f"{request.method} {request.url} returned a {response.status_code} response "
                f"that doesn't match the Official Spec:\n{problems}"
            ) from None


def _describe(error: OpenAPIError) -> list[str]:
    cause = error.__cause__
    if isinstance(cause, InvalidSchemaValue):
        schema_errors: Iterable[Any] = cause.schema_errors  # typed only as Exception
        return [f"{problem.json_path}: {problem.message}" for problem in schema_errors]
    if isinstance(cause, MediaTypeDeserializeError):
        # Its own message can't be shown if the body isn't valid UTF-8.
        return [f"The body isn't valid {cause.mimetype}: {cause.value!r}"]
    return [str(cause or error)]


class _Request:
    """An HTTPX request in the form openapi-core expects. Only used to find the endpoint."""

    def __init__(self, request: httpx.Request) -> None:
        self.host_url = f"{request.url.scheme}://{request.url.netloc.decode()}"
        # Still encoded, so that a slash inside a value doesn't look like another path segment.
        self.path = request.url.raw_path.decode().partition("?")[0]
        self.method = request.method.lower()
        self.parameters = RequestParameters()
        self.content_type = ""
        self.body = None


class _Response:
    """An HTTPX response in the form openapi-core expects."""

    def __init__(self, response: httpx.Response) -> None:
        self.status_code = response.status_code
        self.headers: dict[str, Any] = dict(response.headers)
        self.content_type = response.headers.get("content-type", "")
        self.data = response.content
