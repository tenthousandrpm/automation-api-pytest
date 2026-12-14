from collections.abc import Callable
from typing import Any

import pytest

from framework.backend_bugs import backend_bug
from framework.clients.articles import ArticlesClient
from framework.clients.comments import CommentsClient
from framework.clients.profiles import ProfilesClient
from framework.data import NewUser, new_article, new_comment, unique
from framework.http_client import HttpClient
from framework.official_spec import OfficialSpec

Comment = dict[str, Any]


def assert_lists(
    reader: CommentsClient, slug: str, expected: list[Comment], official_spec: OfficialSpec
) -> None:
    """Fail unless `reader` gets exactly these comments, in this order, for the article."""
    response = reader.list(slug)
    assert response.status_code == 200
    official_spec.check(response)
    assert response.json()["comments"] == expected


def create_article(http: HttpClient) -> str:
    """Create an article as the logged-in user, and return its slug."""
    response = ArticlesClient(http).create(new_article())
    response.raise_for_status()
    return str(response.json()["article"]["slug"])


def add_comment(client: CommentsClient, slug: str) -> Comment:
    """Add a comment for a test to work with, and return it as the Backend did."""
    response = client.add(slug, new_comment())
    response.raise_for_status()
    comment: Comment = response.json()["comment"]
    return comment


@pytest.fixture
def article_author_http(log_in_new_user: Callable[[], HttpClient]) -> HttpClient:
    """A login for the user who wrote the article at `slug`."""
    return log_in_new_user()


@pytest.fixture
def article_author(article_author_http: HttpClient) -> CommentsClient:
    """A client logged in as the user who wrote the article at `slug`."""
    return CommentsClient(article_author_http)


@pytest.fixture
def slug(article_author_http: HttpClient) -> str:
    """The slug of an existing article without comments."""
    return create_article(article_author_http)


@pytest.fixture
def commenter(http: HttpClient, token: str) -> CommentsClient:
    """A client logged in as `user`, who wrote `comment` but not the article."""
    return CommentsClient(http.with_token(token))


@pytest.fixture
def comment(commenter: CommentsClient, slug: str) -> Comment:
    """The only comment on the article at `slug`, as the Backend returned it."""
    return add_comment(commenter, slug)


@pytest.fixture
def other_user(log_in_new_user: Callable[[], HttpClient]) -> CommentsClient:
    """A client logged in as someone who wrote neither the article nor `comment`."""
    return CommentsClient(log_in_new_user())


# Adding and listing


def test_added_comment_can_be_read_by_anyone(
    commenter: CommentsClient,
    comments: CommentsClient,
    other_user: CommentsClient,
    user: NewUser,
    slug: str,
    official_spec: OfficialSpec,
) -> None:
    details = new_comment()

    added = commenter.add(slug, details)
    assert added.status_code == 201
    official_spec.check(added)
    comment = added.json()["comment"]
    assert comment["body"] == details["body"]
    assert comment["author"]["username"] == user["username"]
    assert comment["author"]["following"] is False

    for reader in (commenter, comments, other_user):
        assert_lists(reader, slug, [comment], official_spec)


def test_article_without_comments_has_an_empty_list(
    comments: CommentsClient, slug: str, official_spec: OfficialSpec
) -> None:
    assert_lists(comments, slug, [], official_spec)


def test_comments_are_listed_newest_first(
    article_author: CommentsClient,
    commenter: CommentsClient,
    comments: CommentsClient,
    slug: str,
    official_spec: OfficialSpec,
) -> None:
    first = add_comment(commenter, slug)
    second = add_comment(article_author, slug)
    third = add_comment(commenter, slug)

    assert_lists(comments, slug, [third, second, first], official_spec)


def test_comments_are_listed_only_for_their_own_article(
    article_author_http: HttpClient,
    commenter: CommentsClient,
    comments: CommentsClient,
    slug: str,
    comment: Comment,
    official_spec: OfficialSpec,
) -> None:
    other_slug = create_article(article_author_http)
    other_comment = add_comment(commenter, other_slug)

    assert_lists(comments, slug, [comment], official_spec)
    assert_lists(comments, other_slug, [other_comment], official_spec)


def test_list_shows_whether_the_reader_follows_the_comment_author(
    article_author_http: HttpClient,
    article_author: CommentsClient,
    comments: CommentsClient,
    other_user: CommentsClient,
    user: NewUser,
    slug: str,
    comment: Comment,
    official_spec: OfficialSpec,
) -> None:
    ProfilesClient(article_author_http).follow(user["username"]).raise_for_status()

    followed = {**comment, "author": {**comment["author"], "following": True}}
    assert_lists(article_author, slug, [followed], official_spec)
    for reader in (other_user, comments):
        assert_lists(reader, slug, [comment], official_spec)


# Blank, missing and invalid text


@pytest.mark.parametrize(
    "details",
    [
        pytest.param({}, id="missing"),
        pytest.param({"body": ""}, id="empty"),
        pytest.param({"body": " \t "}, id="whitespace", marks=backend_bug(40)),
        pytest.param({"body": None}, id="null"),
        pytest.param({"body": 12345}, id="number"),
    ],
)
def test_comment_with_blank_or_invalid_text_is_rejected(
    commenter: CommentsClient,
    comments: CommentsClient,
    slug: str,
    official_spec: OfficialSpec,
    details: dict[str, object],
) -> None:
    response = commenter.add(slug, details)
    assert response.status_code == 422
    official_spec.check(response)
    assert "body" in response.json()["errors"]

    assert_lists(comments, slug, [], official_spec)


# Deleting


@pytest.mark.parametrize(
    "deleter",
    [
        pytest.param("commenter", id="comment-author"),
        pytest.param("article_author", id="article-author"),
    ],
)
def test_comment_can_be_deleted_by_its_author_and_the_article_author(
    request: pytest.FixtureRequest,
    commenter: CommentsClient,
    comments: CommentsClient,
    slug: str,
    comment: Comment,
    official_spec: OfficialSpec,
    deleter: str,
) -> None:
    client: CommentsClient = request.getfixturevalue(deleter)
    remaining = add_comment(commenter, slug)

    deleted = client.delete(slug, comment["id"])
    assert deleted.status_code == 204
    official_spec.check(deleted)
    assert deleted.content == b""

    assert_lists(comments, slug, [remaining], official_spec)


def test_comment_cannot_be_deleted_by_anyone_else(
    other_user: CommentsClient,
    comments: CommentsClient,
    slug: str,
    comment: Comment,
    official_spec: OfficialSpec,
) -> None:
    response = other_user.delete(slug, comment["id"])
    assert response.status_code == 403
    official_spec.check(response)
    assert "comment" in response.json()["errors"]

    assert_lists(comments, slug, [comment], official_spec)


def test_article_author_cannot_delete_their_comment_on_another_users_article(
    commenter: CommentsClient,
    comments: CommentsClient,
    article_author: CommentsClient,
    slug: str,
    official_spec: OfficialSpec,
) -> None:
    by_article_author = add_comment(article_author, slug)

    response = commenter.delete(slug, by_article_author["id"])
    assert response.status_code == 403
    official_spec.check(response)
    assert "comment" in response.json()["errors"]

    assert_lists(comments, slug, [by_article_author], official_spec)


@backend_bug(41)
def test_comment_cannot_be_deleted_through_another_article(
    article_author_http: HttpClient,
    commenter: CommentsClient,
    comments: CommentsClient,
    slug: str,
    comment: Comment,
    official_spec: OfficialSpec,
) -> None:
    other_slug = create_article(article_author_http)

    response = commenter.delete(other_slug, comment["id"])
    assert response.status_code == 404
    official_spec.check(response)
    assert "comment" in response.json()["errors"]

    assert_lists(comments, slug, [comment], official_spec)


# Articles and comments that don't exist


def test_adding_to_unknown_article_is_rejected(
    commenter: CommentsClient, official_spec: OfficialSpec
) -> None:
    response = commenter.add(unique("unknown"), new_comment())

    assert response.status_code == 404
    official_spec.check(response)
    assert "article" in response.json()["errors"]


@pytest.mark.parametrize(
    "reader",
    [pytest.param("comments", id="without-login"), pytest.param("commenter", id="logged-in")],
)
def test_listing_for_unknown_article_is_rejected(
    request: pytest.FixtureRequest, official_spec: OfficialSpec, reader: str
) -> None:
    client: CommentsClient = request.getfixturevalue(reader)

    response = client.list(unique("unknown"))

    assert response.status_code == 404
    official_spec.check(response)
    assert "article" in response.json()["errors"]


def test_deleting_from_unknown_article_is_rejected(
    commenter: CommentsClient,
    comments: CommentsClient,
    slug: str,
    comment: Comment,
    official_spec: OfficialSpec,
) -> None:
    response = commenter.delete(unique("unknown"), comment["id"])
    assert response.status_code == 404
    official_spec.check(response)
    assert "article" in response.json()["errors"]

    assert_lists(comments, slug, [comment], official_spec)


def test_deleting_a_deleted_comment_is_rejected(
    commenter: CommentsClient, slug: str, comment: Comment, official_spec: OfficialSpec
) -> None:
    commenter.delete(slug, comment["id"]).raise_for_status()

    response = commenter.delete(slug, comment["id"])

    assert response.status_code == 404
    official_spec.check(response)
    assert "comment" in response.json()["errors"]


@pytest.mark.parametrize("comment_id", ["abc", "1.5"])
def test_deleting_with_non_integer_id_is_rejected(
    commenter: CommentsClient, slug: str, official_spec: OfficialSpec, comment_id: str
) -> None:
    response = commenter.delete(slug, comment_id)

    assert response.status_code in (404, 422)
    official_spec.check(response)


# Missing and invalid tokens


@pytest.fixture
def intruder(http: HttpClient, invalid_token: str) -> CommentsClient:
    """A client that sends an invalid token."""
    return CommentsClient(http.with_token(invalid_token))


def test_adding_a_comment_requires_a_token(
    comments: CommentsClient, slug: str, official_spec: OfficialSpec
) -> None:
    response = comments.add(slug, new_comment())
    assert response.status_code == 401
    official_spec.check(response)

    assert_lists(comments, slug, [], official_spec)


def test_deleting_a_comment_requires_a_token(
    comments: CommentsClient, slug: str, comment: Comment, official_spec: OfficialSpec
) -> None:
    response = comments.delete(slug, comment["id"])
    assert response.status_code == 401
    official_spec.check(response)

    assert_lists(comments, slug, [comment], official_spec)


def test_adding_a_comment_rejects_invalid_token(
    intruder: CommentsClient, comments: CommentsClient, slug: str, official_spec: OfficialSpec
) -> None:
    response = intruder.add(slug, new_comment())
    assert response.status_code == 401
    official_spec.check(response)

    assert_lists(comments, slug, [], official_spec)


@backend_bug(42)
def test_listing_comments_rejects_invalid_token(
    intruder: CommentsClient, slug: str, official_spec: OfficialSpec
) -> None:
    response = intruder.list(slug)

    assert response.status_code == 401
    official_spec.check(response)


def test_deleting_a_comment_rejects_invalid_token(
    intruder: CommentsClient,
    comments: CommentsClient,
    slug: str,
    comment: Comment,
    official_spec: OfficialSpec,
) -> None:
    # The wrong-signature token names `user`, who could delete the comment with a valid one.
    response = intruder.delete(slug, comment["id"])
    assert response.status_code == 401
    official_spec.check(response)

    assert_lists(comments, slug, [comment], official_spec)
