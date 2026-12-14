"""Requests that can go wrong in the same way for every resource, found with `make fuzz`."""

from typing import Any

import pytest

from framework.backend_bugs import backend_bug
from framework.clients.articles import ArticlesClient
from framework.data import new_article, new_user, unique
from framework.http_client import HttpClient
from framework.official_spec import OfficialSpec


@pytest.fixture
def logged_in(http: HttpClient, token: str) -> HttpClient:
    """A login for the user who wrote the article at `slug`."""
    return http.with_token(token)


@pytest.fixture
def slug(logged_in: HttpClient) -> str:
    """The slug of an existing article."""
    response = ArticlesClient(logged_in).create(new_article())
    response.raise_for_status()
    return str(response.json()["article"]["slug"])


@backend_bug(54)
@pytest.mark.parametrize(
    ("method", "path"),
    [
        pytest.param("POST", "/users", id="register"),
        pytest.param("POST", "/users/login", id="log-in"),
        pytest.param("PUT", "/user", id="update-user"),
        pytest.param("POST", "/articles", id="create-article"),
        pytest.param("PUT", "/articles/{slug}", id="update-article"),
        pytest.param("POST", "/articles/{slug}/comments", id="add-comment"),
    ],
)
def test_body_that_is_not_valid_json_is_rejected(
    logged_in: HttpClient, slug: str, official_spec: OfficialSpec, method: str, path: str
) -> None:
    response = logged_in.request(method, path.format(slug=slug), raw_json='{"user": ')

    assert response.status_code == 422
    official_spec.check(response)


@backend_bug(55)
@pytest.mark.parametrize(
    ("path", "name"),
    [
        pytest.param("/user", "user", id="user"),
        pytest.param("/articles/{slug}", "article", id="article"),
    ],
)
@pytest.mark.parametrize(
    "value",
    [
        pytest.param("text", id="text"),
        pytest.param(["text"], id="list"),
        pytest.param(12345, id="number"),
        pytest.param(True, id="boolean"),
        pytest.param(None, id="null"),
    ],
)
def test_update_with_something_other_than_an_object_is_rejected(
    logged_in: HttpClient,
    slug: str,
    official_spec: OfficialSpec,
    path: str,
    name: str,
    value: object,
) -> None:
    response = logged_in.request("PUT", path.format(slug=slug), json={name: value})

    assert response.status_code == 422
    official_spec.check(response)


WITH_NUL = unique("a\0b")


@backend_bug(53)
@pytest.mark.parametrize(
    ("method", "path", "body", "expected"),
    [
        pytest.param(
            "POST", "/users", {"user": new_user(username=WITH_NUL)}, (201, 422), id="register"
        ),
        pytest.param(
            "POST",
            "/users/login",
            {"user": {"email": f"{WITH_NUL}@example.com", "password": "any-password"}},
            (401, 422),
            id="log-in",
        ),
        pytest.param("PUT", "/user", {"user": {"bio": WITH_NUL}}, (200, 422), id="update-user"),
        pytest.param("GET", "/profiles/a%00b", None, (404, 422), id="read-profile"),
        pytest.param(
            "POST",
            "/articles",
            {"article": new_article(title=WITH_NUL)},
            (201, 422),
            id="create-article",
        ),
        pytest.param(
            "PUT",
            "/articles/{slug}",
            {"article": {"body": WITH_NUL}},
            (200, 422),
            id="update-article",
        ),
        pytest.param("GET", "/articles?tag=a%00b", None, (200, 422), id="filter-articles"),
        pytest.param("GET", "/articles/a%00b", None, (404, 422), id="read-article"),
        pytest.param(
            "POST",
            "/articles/{slug}/comments",
            {"comment": {"body": WITH_NUL}},
            (201, 422),
            id="add-comment",
        ),
    ],
)
def test_text_with_a_nul_character_does_not_break_the_backend(
    logged_in: HttpClient,
    slug: str,
    official_spec: OfficialSpec,
    method: str,
    path: str,
    body: Any,
    expected: tuple[int, int],
) -> None:
    response = logged_in.request(method, path.format(slug=slug), json=body)

    # The Official Spec allows any text, so it can be used or rejected.
    assert response.status_code in expected
    official_spec.check(response)
