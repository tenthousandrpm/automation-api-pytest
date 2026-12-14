from collections.abc import Callable
from typing import Any

import pytest

from framework.backend_bugs import backend_bug
from framework.clients.articles import ArticlesClient
from framework.data import new_article, unique
from framework.http_client import HttpClient
from framework.official_spec import OfficialSpec

Article = dict[str, Any]


def with_favorites(article: Article, *, favorited: bool, count: int) -> Article:
    """The same article with this flag and count. Tags are sorted, because any order is correct."""
    return {
        **article,
        "tagList": sorted(article["tagList"]),
        "favorited": favorited,
        "favoritesCount": count,
    }


def assert_favorites(
    reader: ArticlesClient,
    article: Article,
    official_spec: OfficialSpec,
    *,
    favorited: bool,
    count: int,
) -> None:
    """Fail unless `reader` sees this flag and count, and the article is otherwise unchanged."""
    response = reader.get(article["slug"])
    assert response.status_code == 200
    official_spec.check(response)
    result = response.json()["article"]
    assert result["favorited"] is favorited
    assert result["favoritesCount"] == count
    assert with_favorites(result, favorited=favorited, count=count) == with_favorites(
        article, favorited=favorited, count=count
    )


def create_article(writer: ArticlesClient) -> Article:
    """Create an article that nobody has favorited, and return it as the Backend did."""
    response = writer.create(new_article())
    response.raise_for_status()
    created: Article = response.json()["article"]
    return created


@pytest.fixture
def author(log_in_new_user: Callable[[], HttpClient]) -> ArticlesClient:
    """A client logged in as the user who wrote `article`."""
    return ArticlesClient(log_in_new_user())


@pytest.fixture
def article(author: ArticlesClient) -> Article:
    """An article that nobody has favorited, as the Backend returned it."""
    return create_article(author)


@pytest.fixture
def reader(http: HttpClient, token: str) -> ArticlesClient:
    """A client logged in as `user`, who didn't write `article`."""
    return ArticlesClient(http.with_token(token))


@pytest.fixture
def other_reader(log_in_new_user: Callable[[], HttpClient]) -> ArticlesClient:
    """A client logged in as someone who is neither `user` nor the author."""
    return ArticlesClient(log_in_new_user())


# Favoriting and unfavoriting


@pytest.mark.parametrize(
    "favoriter",
    [pytest.param("reader", id="another-user"), pytest.param("author", id="own-article")],
)
def test_article_can_be_favorited_and_unfavorited(
    request: pytest.FixtureRequest, article: Article, official_spec: OfficialSpec, favoriter: str
) -> None:
    client: ArticlesClient = request.getfixturevalue(favoriter)

    favorited = client.favorite(article["slug"])
    assert favorited.status_code == 200
    official_spec.check(favorited)
    result = favorited.json()["article"]
    assert result["favorited"] is True
    assert result["favoritesCount"] == 1
    assert_favorites(client, article, official_spec, favorited=True, count=1)

    unfavorited = client.unfavorite(article["slug"])
    assert unfavorited.status_code == 200
    official_spec.check(unfavorited)
    result = unfavorited.json()["article"]
    assert result["favorited"] is False
    assert result["favoritesCount"] == 0
    assert_favorites(client, article, official_spec, favorited=False, count=0)


def test_flag_is_per_user_and_count_is_shared(
    author: ArticlesClient,
    articles: ArticlesClient,
    reader: ArticlesClient,
    other_reader: ArticlesClient,
    article: Article,
    official_spec: OfficialSpec,
) -> None:
    slug = article["slug"]

    reader.favorite(slug).raise_for_status()
    assert_favorites(reader, article, official_spec, favorited=True, count=1)
    for client in (other_reader, author, articles):
        assert_favorites(client, article, official_spec, favorited=False, count=1)

    second = other_reader.favorite(slug)
    assert second.status_code == 200
    official_spec.check(second)
    assert second.json()["article"]["favoritesCount"] == 2
    for client in (reader, other_reader):
        assert_favorites(client, article, official_spec, favorited=True, count=2)
    for client in (author, articles):
        assert_favorites(client, article, official_spec, favorited=False, count=2)

    removed = reader.unfavorite(slug)
    assert removed.status_code == 200
    official_spec.check(removed)
    assert removed.json()["article"]["favorited"] is False
    assert removed.json()["article"]["favoritesCount"] == 1
    assert_favorites(other_reader, article, official_spec, favorited=True, count=1)
    for client in (reader, author, articles):
        assert_favorites(client, article, official_spec, favorited=False, count=1)


def test_each_article_is_favorited_separately(
    author: ArticlesClient, reader: ArticlesClient, article: Article, official_spec: OfficialSpec
) -> None:
    other_article = create_article(author)

    reader.favorite(article["slug"]).raise_for_status()
    assert_favorites(reader, article, official_spec, favorited=True, count=1)
    assert_favorites(reader, other_article, official_spec, favorited=False, count=0)

    reader.favorite(other_article["slug"]).raise_for_status()
    reader.unfavorite(article["slug"]).raise_for_status()
    assert_favorites(reader, article, official_spec, favorited=False, count=0)
    assert_favorites(reader, other_article, official_spec, favorited=True, count=1)


def test_article_can_be_favorited_again_after_unfavoriting(
    reader: ArticlesClient, article: Article, official_spec: OfficialSpec
) -> None:
    reader.favorite(article["slug"]).raise_for_status()
    reader.unfavorite(article["slug"]).raise_for_status()

    response = reader.favorite(article["slug"])

    assert response.status_code == 200
    official_spec.check(response)
    assert_favorites(reader, article, official_spec, favorited=True, count=1)


# Repeated requests


@backend_bug(44)
def test_repeated_favorite_is_rejected(
    reader: ArticlesClient, article: Article, official_spec: OfficialSpec
) -> None:
    reader.favorite(article["slug"]).raise_for_status()

    response = reader.favorite(article["slug"])

    assert response.status_code == 422
    official_spec.check(response)


@backend_bug(45)
def test_unfavorite_without_a_favorite_is_rejected(
    reader: ArticlesClient, article: Article, official_spec: OfficialSpec
) -> None:
    response = reader.unfavorite(article["slug"])

    assert response.status_code == 422
    official_spec.check(response)


# Checked apart from the status codes above, so that a Backend Bug there can't hide a wrong count.
# The other reader's favorite must survive too.


def test_repeated_favorite_changes_nothing(
    reader: ArticlesClient,
    other_reader: ArticlesClient,
    article: Article,
    official_spec: OfficialSpec,
) -> None:
    other_reader.favorite(article["slug"]).raise_for_status()
    reader.favorite(article["slug"]).raise_for_status()

    reader.favorite(article["slug"])

    for client in (reader, other_reader):
        assert_favorites(client, article, official_spec, favorited=True, count=2)


def test_repeated_unfavorite_changes_nothing(
    reader: ArticlesClient,
    other_reader: ArticlesClient,
    article: Article,
    official_spec: OfficialSpec,
) -> None:
    other_reader.favorite(article["slug"]).raise_for_status()
    reader.favorite(article["slug"]).raise_for_status()
    reader.unfavorite(article["slug"]).raise_for_status()

    reader.unfavorite(article["slug"])

    assert_favorites(reader, article, official_spec, favorited=False, count=1)
    assert_favorites(other_reader, article, official_spec, favorited=True, count=1)


# Articles that don't exist


def test_favoriting_unknown_article_is_rejected(
    reader: ArticlesClient, official_spec: OfficialSpec
) -> None:
    response = reader.favorite(unique("unknown"))

    assert response.status_code == 404
    official_spec.check(response)
    assert "article" in response.json()["errors"]


def test_unfavoriting_unknown_article_is_rejected(
    reader: ArticlesClient, official_spec: OfficialSpec
) -> None:
    response = reader.unfavorite(unique("unknown"))

    assert response.status_code == 404
    official_spec.check(response)
    assert "article" in response.json()["errors"]


# Missing and invalid tokens


@pytest.fixture
def intruder(http: HttpClient, invalid_token: str) -> ArticlesClient:
    """A client that sends an invalid token. The wrong-signature one names `user`."""
    return ArticlesClient(http.with_token(invalid_token))


def test_favoriting_requires_a_token(
    articles: ArticlesClient, article: Article, official_spec: OfficialSpec
) -> None:
    response = articles.favorite(article["slug"])
    assert response.status_code == 401
    official_spec.check(response)

    assert_favorites(articles, article, official_spec, favorited=False, count=0)


def test_unfavoriting_requires_a_token(
    articles: ArticlesClient, reader: ArticlesClient, article: Article, official_spec: OfficialSpec
) -> None:
    reader.favorite(article["slug"]).raise_for_status()

    response = articles.unfavorite(article["slug"])
    assert response.status_code == 401
    official_spec.check(response)

    assert_favorites(reader, article, official_spec, favorited=True, count=1)


def test_favoriting_rejects_invalid_token(
    intruder: ArticlesClient, reader: ArticlesClient, article: Article, official_spec: OfficialSpec
) -> None:
    response = intruder.favorite(article["slug"])
    assert response.status_code == 401
    official_spec.check(response)

    assert_favorites(reader, article, official_spec, favorited=False, count=0)


def test_unfavoriting_rejects_invalid_token(
    intruder: ArticlesClient, reader: ArticlesClient, article: Article, official_spec: OfficialSpec
) -> None:
    reader.favorite(article["slug"]).raise_for_status()

    response = intruder.unfavorite(article["slug"])
    assert response.status_code == 401
    official_spec.check(response)

    assert_favorites(reader, article, official_spec, favorited=True, count=1)
