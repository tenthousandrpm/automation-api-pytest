from collections.abc import Callable
from datetime import datetime
from typing import Any

import pytest

from framework.backend_bugs import backend_bug
from framework.clients.articles import ArticlesClient
from framework.clients.comments import CommentsClient
from framework.data import NewUser, new_article, new_comment, unique
from framework.http_client import HttpClient
from framework.official_spec import OfficialSpec

Article = dict[str, Any]


def content(article: Article) -> Article:
    """The fields an author writes. Tags are sorted, because any order is correct."""
    return {
        "title": article["title"],
        "description": article["description"],
        "body": article["body"],
        "tagList": sorted(article["tagList"]),
    }


def assert_reads_as(reader: ArticlesClient, article: Article, official_spec: OfficialSpec) -> None:
    """Fail unless `reader` gets exactly this article when reading it at its slug."""
    response = reader.get(article["slug"])
    assert response.status_code == 200
    official_spec.check(response)
    result = response.json()["article"]
    assert {**result, **content(result)} == {**article, **content(article)}


@pytest.fixture
def author(http: HttpClient, token: str) -> ArticlesClient:
    """A client logged in as `user`, who wrote `article`."""
    return ArticlesClient(http.with_token(token))


@pytest.fixture
def other_user(log_in_new_user: Callable[[], HttpClient]) -> ArticlesClient:
    """A client logged in as someone who didn't write `article`."""
    return ArticlesClient(log_in_new_user())


@pytest.fixture
def article(author: ArticlesClient) -> Article:
    """An existing article, as the Backend returned it."""
    response = author.create(new_article())
    response.raise_for_status()
    created: Article = response.json()["article"]
    return created


# Creating and reading


def test_created_article_can_be_read_by_anyone(
    author: ArticlesClient,
    articles: ArticlesClient,
    other_user: ArticlesClient,
    user: NewUser,
    official_spec: OfficialSpec,
) -> None:
    details: Article = {**new_article()}

    created = author.create(details)
    assert created.status_code == 201
    official_spec.check(created)
    article = created.json()["article"]
    assert content(article) == content(details)
    assert article["author"]["username"] == user["username"]
    assert article["favorited"] is False
    assert article["favoritesCount"] == 0

    for reader in (author, articles, other_user):
        assert_reads_as(reader, article, official_spec)


@pytest.mark.parametrize(
    "tags", [pytest.param({}, id="missing"), pytest.param({"tagList": []}, id="empty")]
)
def test_article_can_be_created_without_tags(
    author: ArticlesClient, official_spec: OfficialSpec, tags: dict[str, object]
) -> None:
    details = {name: value for name, value in new_article().items() if name != "tagList"}

    created = author.create({**details, **tags})
    assert created.status_code == 201
    official_spec.check(created)
    assert created.json()["article"]["tagList"] == []

    assert_reads_as(author, created.json()["article"], official_spec)


def test_repeated_tag_is_kept_once(author: ArticlesClient, official_spec: OfficialSpec) -> None:
    tag = unique("dragons")

    response = author.create({**new_article(), "tagList": [tag, tag]})

    assert response.status_code == 201
    official_spec.check(response)
    assert response.json()["article"]["tagList"] == [tag]
    assert_reads_as(author, response.json()["article"], official_spec)


@pytest.mark.parametrize("writer", ["author", "other_user"])
def test_articles_can_share_a_title(
    request: pytest.FixtureRequest,
    articles: ArticlesClient,
    article: Article,
    official_spec: OfficialSpec,
    writer: str,
) -> None:
    client: ArticlesClient = request.getfixturevalue(writer)

    created = client.create({**new_article(title=article["title"]), "body": "Another body"})
    assert created.status_code == 201
    official_spec.check(created)
    second = created.json()["article"]
    assert second["title"] == article["title"]
    assert second["slug"] != article["slug"]

    for expected in (article, second):
        read = articles.get(expected["slug"])
        assert read.status_code == 200
        official_spec.check(read)
        assert read.json()["article"]["body"] == expected["body"]


invalid_fields = [
    pytest.param("title", "", id="empty-title"),
    pytest.param("description", "", id="empty-description"),
    pytest.param("body", "", id="empty-body"),
    pytest.param("title", " \t ", id="whitespace-title", marks=backend_bug(26)),
    pytest.param("description", " \t ", id="whitespace-description", marks=backend_bug(26)),
    pytest.param("body", " \t ", id="whitespace-body", marks=backend_bug(26)),
    pytest.param("tagList", [""], id="empty-tag", marks=backend_bug(27)),
    pytest.param("tagList", [" \t "], id="whitespace-tag", marks=backend_bug(27)),
    pytest.param("tagList", None, id="null-tags"),
    pytest.param("title", 12345, id="number-title"),
    pytest.param("description", 12345, id="number-description"),
    pytest.param("body", 12345, id="number-body"),
    pytest.param("tagList", "dragons", id="text-tags"),
]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        *invalid_fields,
        pytest.param("title", None, id="null-title"),
        pytest.param("description", None, id="null-description"),
        pytest.param("body", None, id="null-body"),
    ],
)
def test_creation_rejects_blank_or_invalid_field(
    author: ArticlesClient, official_spec: OfficialSpec, field: str, value: object
) -> None:
    response = author.create({**new_article(), field: value})

    assert response.status_code == 422
    official_spec.check(response)
    assert field in response.json()["errors"]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        *invalid_fields,
        pytest.param("title", None, id="null-title", marks=backend_bug(28)),
        pytest.param("description", None, id="null-description", marks=backend_bug(28)),
        pytest.param("body", None, id="null-body", marks=backend_bug(28)),
    ],
)
def test_update_rejects_blank_or_invalid_field(
    author: ArticlesClient, article: Article, official_spec: OfficialSpec, field: str, value: object
) -> None:
    response = author.update(article["slug"], {field: value})

    assert response.status_code == 422
    official_spec.check(response)
    assert field in response.json()["errors"]


invalid_tags = pytest.mark.parametrize(
    "tag", [pytest.param(12345, id="number"), pytest.param(None, id="null")]
)


@invalid_tags
def test_creation_rejects_invalid_tag(
    author: ArticlesClient, official_spec: OfficialSpec, tag: object
) -> None:
    response = author.create({**new_article(), "tagList": [tag]})

    assert response.status_code == 422
    official_spec.check(response)


@invalid_tags
def test_update_rejects_invalid_tag(
    author: ArticlesClient, article: Article, official_spec: OfficialSpec, tag: object
) -> None:
    response = author.update(article["slug"], {"tagList": [tag]})

    assert response.status_code == 422
    official_spec.check(response)


# Separate from the tests above, so that the Backend Bug can't hide a wrong status code.
@backend_bug(30)
@invalid_tags
def test_creation_error_names_tags_when_one_is_invalid(author: ArticlesClient, tag: object) -> None:
    response = author.create({**new_article(), "tagList": [tag]})

    assert "tagList" in response.json()["errors"]


@backend_bug(30)
@invalid_tags
def test_update_error_names_tags_when_one_is_invalid(
    author: ArticlesClient, article: Article, tag: object
) -> None:
    response = author.update(article["slug"], {"tagList": [tag]})

    assert "tagList" in response.json()["errors"]


@pytest.mark.parametrize("field", ["title", "description", "body"])
def test_creation_rejects_missing_field(
    author: ArticlesClient, official_spec: OfficialSpec, field: str
) -> None:
    details = {name: value for name, value in new_article().items() if name != field}

    response = author.create(details)

    assert response.status_code == 422
    official_spec.check(response)
    assert field in response.json()["errors"]


long_values = pytest.mark.parametrize(
    ("field", "value"),
    [
        pytest.param("title", unique("long title " * 100), id="title"),
        pytest.param("tagList", [unique("long tag " * 100)], id="tag"),
    ],
)


@backend_bug(29)
@long_values
def test_creation_with_long_value_keeps_or_rejects_it(
    author: ArticlesClient, official_spec: OfficialSpec, field: str, value: object
) -> None:
    response = author.create({**new_article(), field: value})

    assert response.status_code in (201, 422)
    official_spec.check(response)
    if response.status_code == 201:
        assert response.json()["article"][field] == value
        assert_reads_as(author, response.json()["article"], official_spec)
    else:
        assert field in response.json()["errors"]


@backend_bug(29)
@long_values
def test_update_with_long_value_keeps_or_rejects_it(
    author: ArticlesClient, article: Article, official_spec: OfficialSpec, field: str, value: object
) -> None:
    response = author.update(article["slug"], {field: value})

    assert response.status_code in (200, 422)
    official_spec.check(response)
    if response.status_code == 200:
        assert response.json()["article"][field] == value
        assert_reads_as(author, response.json()["article"], official_spec)
    else:
        assert field in response.json()["errors"]


# Updating


@pytest.mark.parametrize("field", ["title", "description", "body", "tagList"])
def test_update_changes_only_the_given_field(
    author: ArticlesClient, article: Article, official_spec: OfficialSpec, field: str
) -> None:
    new_values: Article = {
        "title": unique("How to ride your dragon"),
        "description": "Now with a saddle",
        "body": "Hold on tight",
        "tagList": [unique("riding")],
    }
    expected = {**content(article), field: new_values[field]}
    original_update = datetime.fromisoformat(article["updatedAt"])

    updated = author.update(article["slug"], {field: new_values[field]})
    assert updated.status_code == 200
    official_spec.check(updated)
    # The slug may change with the title, so the updated article is read at the returned slug.
    read = author.get(updated.json()["article"]["slug"])
    assert read.status_code == 200
    official_spec.check(read)

    for response in (updated, read):
        result = response.json()["article"]
        assert content(result) == expected
        if field != "title":
            assert result["slug"] == article["slug"]
        assert result["author"] == article["author"]
        assert result["createdAt"] == article["createdAt"]
        assert datetime.fromisoformat(result["updatedAt"]) > original_update


def test_update_can_remove_all_tags(
    author: ArticlesClient, article: Article, official_spec: OfficialSpec
) -> None:
    updated = author.update(article["slug"], {"tagList": []})
    assert updated.status_code == 200
    official_spec.check(updated)
    assert updated.json()["article"]["tagList"] == []

    assert_reads_as(author, updated.json()["article"], official_spec)


def test_update_without_fields_changes_nothing(
    author: ArticlesClient, article: Article, official_spec: OfficialSpec
) -> None:
    response = author.update(article["slug"], {})

    assert response.status_code == 200
    official_spec.check(response)
    assert content(response.json()["article"]) == content(article)
    assert_reads_as(author, response.json()["article"], official_spec)


def test_article_can_be_renamed_to_a_used_title(
    author: ArticlesClient, article: Article, official_spec: OfficialSpec
) -> None:
    created = author.create({**new_article(), "body": "Another body"})
    created.raise_for_status()

    updated = author.update(created.json()["article"]["slug"], {"title": article["title"]})
    assert updated.status_code == 200
    official_spec.check(updated)
    renamed = updated.json()["article"]
    assert renamed["title"] == article["title"]
    assert renamed["slug"] != article["slug"]

    for expected in (article, renamed):
        read = author.get(expected["slug"])
        assert read.status_code == 200
        official_spec.check(read)
        assert read.json()["article"]["body"] == expected["body"]


def test_rejected_update_changes_nothing(
    author: ArticlesClient, article: Article, official_spec: OfficialSpec
) -> None:
    response = author.update(article["slug"], {"body": "Should not be saved", "title": ""})
    assert response.status_code == 422
    official_spec.check(response)

    assert_reads_as(author, article, official_spec)


# Deleting


def test_deleted_article_is_gone(
    author: ArticlesClient, article: Article, official_spec: OfficialSpec
) -> None:
    deleted = author.delete(article["slug"])
    assert deleted.status_code == 204
    official_spec.check(deleted)
    assert deleted.content == b""

    for response in (author.get(article["slug"]), author.delete(article["slug"])):
        assert response.status_code == 404
        official_spec.check(response)
        assert "article" in response.json()["errors"]


def test_article_with_comments_and_favorites_can_be_deleted(
    author: ArticlesClient,
    articles: ArticlesClient,
    comments: CommentsClient,
    log_in_new_user: Callable[[], HttpClient],
    user: NewUser,
    article: Article,
    official_spec: OfficialSpec,
) -> None:
    reader = log_in_new_user()
    CommentsClient(reader).add(article["slug"], new_comment()).raise_for_status()
    ArticlesClient(reader).favorite(article["slug"]).raise_for_status()

    deleted = author.delete(article["slug"])
    assert deleted.status_code == 204
    official_spec.check(deleted)

    for response in (articles.get(article["slug"]), comments.list(article["slug"])):
        assert response.status_code == 404
        official_spec.check(response)
        assert "article" in response.json()["errors"]
    listed = articles.list(author=user["username"])
    assert listed.status_code == 200
    official_spec.check(listed)
    assert listed.json() == {"articles": [], "articlesCount": 0}


# Only the author can change an article


def test_only_the_author_can_update_an_article(
    articles: ArticlesClient,
    other_user: ArticlesClient,
    article: Article,
    official_spec: OfficialSpec,
) -> None:
    response = other_user.update(article["slug"], {"body": "Should not be saved"})
    assert response.status_code == 403
    official_spec.check(response)
    assert "article" in response.json()["errors"]

    assert_reads_as(articles, article, official_spec)


def test_only_the_author_can_delete_an_article(
    articles: ArticlesClient,
    other_user: ArticlesClient,
    article: Article,
    official_spec: OfficialSpec,
) -> None:
    response = other_user.delete(article["slug"])
    assert response.status_code == 403
    official_spec.check(response)
    assert "article" in response.json()["errors"]

    assert_reads_as(articles, article, official_spec)


# Articles that don't exist


def test_reading_unknown_article_is_rejected(
    articles: ArticlesClient, official_spec: OfficialSpec
) -> None:
    response = articles.get(unique("unknown"))

    assert response.status_code == 404
    official_spec.check(response)
    assert "article" in response.json()["errors"]


def test_updating_unknown_article_is_rejected(
    author: ArticlesClient, official_spec: OfficialSpec
) -> None:
    response = author.update(unique("unknown"), {"body": "Should not be saved"})

    assert response.status_code == 404
    official_spec.check(response)
    assert "article" in response.json()["errors"]


def test_deleting_unknown_article_is_rejected(
    author: ArticlesClient, official_spec: OfficialSpec
) -> None:
    response = author.delete(unique("unknown"))

    assert response.status_code == 404
    official_spec.check(response)
    assert "article" in response.json()["errors"]


# Missing and invalid tokens


def test_creating_an_article_requires_a_token(
    articles: ArticlesClient, official_spec: OfficialSpec
) -> None:
    response = articles.create(new_article())

    assert response.status_code == 401
    official_spec.check(response)


def test_updating_an_article_requires_a_token(
    articles: ArticlesClient, article: Article, official_spec: OfficialSpec
) -> None:
    response = articles.update(article["slug"], {"body": "Should not be saved"})
    assert response.status_code == 401
    official_spec.check(response)

    assert_reads_as(articles, article, official_spec)


def test_deleting_an_article_requires_a_token(
    articles: ArticlesClient, article: Article, official_spec: OfficialSpec
) -> None:
    response = articles.delete(article["slug"])
    assert response.status_code == 401
    official_spec.check(response)

    assert_reads_as(articles, article, official_spec)


@pytest.fixture
def intruder(http: HttpClient, invalid_token: str) -> ArticlesClient:
    """A client that sends an invalid token."""
    return ArticlesClient(http.with_token(invalid_token))


def test_creating_an_article_rejects_invalid_token(
    intruder: ArticlesClient, official_spec: OfficialSpec
) -> None:
    response = intruder.create(new_article())

    assert response.status_code == 401
    official_spec.check(response)


def test_updating_an_article_rejects_invalid_token(
    intruder: ArticlesClient,
    articles: ArticlesClient,
    article: Article,
    official_spec: OfficialSpec,
) -> None:
    response = intruder.update(article["slug"], {"body": "Should not be saved"})
    assert response.status_code == 401
    official_spec.check(response)

    assert_reads_as(articles, article, official_spec)


def test_deleting_an_article_rejects_invalid_token(
    intruder: ArticlesClient,
    articles: ArticlesClient,
    article: Article,
    official_spec: OfficialSpec,
) -> None:
    response = intruder.delete(article["slug"])
    assert response.status_code == 401
    official_spec.check(response)

    assert_reads_as(articles, article, official_spec)


def test_reading_an_article_ignores_invalid_token(
    intruder: ArticlesClient, article: Article, official_spec: OfficialSpec
) -> None:
    assert_reads_as(intruder, article, official_spec)
