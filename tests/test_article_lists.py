from collections.abc import Callable
from datetime import datetime
from typing import Any

import pytest

from framework.backend_bugs import backend_bug
from framework.clients.articles import ArticlesClient
from framework.data import NewUser, new_article, unique
from framework.http_client import HttpClient
from framework.official_spec import OfficialSpec

Article = dict[str, Any]


def read_list(
    reader: ArticlesClient, official_spec: OfficialSpec, **query: object
) -> tuple[list[Article], int]:
    """The listed articles and the total count. Fails unless the request succeeds."""
    response = reader.list(**query)
    assert response.status_code == 200
    official_spec.check(response)
    return response.json()["articles"], response.json()["articlesCount"]


def slugs(articles: list[Article]) -> list[str]:
    return [article["slug"] for article in articles]


def create_article(writer: ArticlesClient, *tags: str) -> Article:
    """Create an article with these tags, and return it as the Backend did."""
    response = writer.create({**new_article(), "tagList": tags})
    response.raise_for_status()
    created: Article = response.json()["article"]
    return created


@pytest.fixture
def author(http: HttpClient, token: str) -> ArticlesClient:
    """A client logged in as `user`, who hasn't written anything yet."""
    return ArticlesClient(http.with_token(token))


@pytest.fixture
def other_author(log_in_new_user: Callable[[], HttpClient]) -> ArticlesClient:
    """A client logged in as someone else, who hasn't written anything yet."""
    return ArticlesClient(log_in_new_user())


@pytest.fixture
def three_articles(author: ArticlesClient) -> list[Article]:
    """Everything `user` has written, newest first."""
    return [create_article(author) for _ in range(3)][::-1]


# Filters


def test_author_filter_lists_only_their_articles(
    articles: ArticlesClient,
    other_author: ArticlesClient,
    user: NewUser,
    three_articles: list[Article],
    official_spec: OfficialSpec,
) -> None:
    create_article(other_author)

    listed, count = read_list(articles, official_spec, author=user["username"])

    # The Official Spec leaves the body out of lists.
    expected = [
        {name: value for name, value in article.items() if name != "body"}
        for article in three_articles
    ]
    assert [{name: article[name] for name in expected[0]} for article in listed] == expected
    assert count == 3


def test_tag_filter_lists_only_articles_with_that_tag(
    articles: ArticlesClient,
    author: ArticlesClient,
    other_author: ArticlesClient,
    official_spec: OfficialSpec,
) -> None:
    tag = unique("dragons")
    first = create_article(author, tag)
    second = create_article(other_author, unique("training"), tag)
    create_article(author, f"{tag}-and-more")
    create_article(author)

    listed, count = read_list(articles, official_spec, tag=tag)

    assert slugs(listed) == slugs([second, first])
    assert count == 2
    # Each article is listed with all its tags, in any order.
    for article, created in zip(listed, [second, first], strict=True):
        assert sorted(article["tagList"]) == sorted(created["tagList"])


def test_favorited_filter_lists_only_articles_that_user_favorited(
    articles: ArticlesClient,
    author: ArticlesClient,
    other_author: ArticlesClient,
    user: NewUser,
    three_articles: list[Article],
    official_spec: OfficialSpec,
) -> None:
    newest, middle, oldest = slugs(three_articles)
    for slug in (newest, oldest):
        author.favorite(slug).raise_for_status()
    for slug in (newest, middle):
        other_author.favorite(slug).raise_for_status()

    listed, count = read_list(articles, official_spec, favorited=user["username"])

    assert slugs(listed) == [newest, oldest]
    assert [article["favoritesCount"] for article in listed] == [2, 1]
    assert count == 2


def test_combined_filters_list_only_articles_that_match_all(
    articles: ArticlesClient,
    author: ArticlesClient,
    other_author: ArticlesClient,
    user: NewUser,
    official_spec: OfficialSpec,
) -> None:
    tag = unique("dragons")
    match = create_article(author, tag)
    wrong_author = create_article(other_author, tag)
    wrong_tag = create_article(author)
    create_article(author, tag)  # not a favorite
    for article in (match, wrong_author, wrong_tag):
        author.favorite(article["slug"]).raise_for_status()

    username = user["username"]
    listed, count = read_list(articles, official_spec, author=username, tag=tag, favorited=username)

    assert slugs(listed) == [match["slug"]]
    assert count == 1


@pytest.mark.parametrize("name", ["tag", "author", "favorited"])
def test_filter_by_unknown_value_lists_nothing(
    articles: ArticlesClient,
    three_articles: list[Article],
    official_spec: OfficialSpec,
    name: str,
) -> None:
    assert read_list(articles, official_spec, **{name: unique("unknown")}) == ([], 0)


@pytest.mark.parametrize("name", ["author", "favorited"])
def test_filter_by_user_without_matches_lists_nothing(
    articles: ArticlesClient,
    other_author: ArticlesClient,
    user: NewUser,
    official_spec: OfficialSpec,
    name: str,
) -> None:
    article = create_article(other_author)
    other_author.favorite(article["slug"]).raise_for_status()

    assert read_list(articles, official_spec, **{name: user["username"]}) == ([], 0)


# Order


def test_editing_an_article_does_not_move_it(
    articles: ArticlesClient,
    author: ArticlesClient,
    user: NewUser,
    three_articles: list[Article],
    official_spec: OfficialSpec,
) -> None:
    oldest = three_articles[-1]
    author.update(oldest["slug"], {"body": "Edited"}).raise_for_status()

    listed, _ = read_list(articles, official_spec, author=user["username"])

    assert slugs(listed) == slugs(three_articles)


# Pagination


@pytest.fixture
def more_than_a_page(author: ArticlesClient) -> list[Article]:
    """Everything `user` has written, newest first: one article more than the default limit."""
    return [create_article(author) for _ in range(21)][::-1]


def test_list_returns_the_20_newest_articles_by_default(
    articles: ArticlesClient,
    user: NewUser,
    more_than_a_page: list[Article],
    official_spec: OfficialSpec,
) -> None:
    listed, count = read_list(articles, official_spec, author=user["username"])

    assert slugs(listed) == slugs(more_than_a_page[:20])
    assert count == 21


def test_limit_can_be_higher_than_the_default(
    articles: ArticlesClient,
    user: NewUser,
    more_than_a_page: list[Article],
    official_spec: OfficialSpec,
) -> None:
    listed, count = read_list(articles, official_spec, author=user["username"], limit=21)

    assert slugs(listed) == slugs(more_than_a_page)
    assert count == 21


def test_unfiltered_list_returns_the_newest_articles(
    articles: ArticlesClient, more_than_a_page: list[Article], official_spec: OfficialSpec
) -> None:
    listed, count = read_list(articles, official_spec)

    # The list can also hold articles from other tests.
    assert len(listed) == 20
    assert count >= 21
    dates = [datetime.fromisoformat(article["createdAt"]) for article in listed]
    assert dates == sorted(dates, reverse=True)
    assert dates[0] >= datetime.fromisoformat(more_than_a_page[0]["createdAt"])


def test_pages_cover_every_article_once(
    articles: ArticlesClient,
    user: NewUser,
    three_articles: list[Article],
    official_spec: OfficialSpec,
) -> None:
    first, first_count = read_list(articles, official_spec, author=user["username"], limit=2)
    second, second_count = read_list(
        articles, official_spec, author=user["username"], limit=2, offset=2
    )

    assert len(first) == 2
    assert slugs(first + second) == slugs(three_articles)
    assert first_count == second_count == 3


@pytest.mark.parametrize(
    ("page", "expected"),
    [
        pytest.param({"limit": 1}, [0], id="smallest-limit"),
        pytest.param({"limit": 3}, [0, 1, 2], id="limit-equal-to-total"),
        pytest.param({"limit": 4}, [0, 1, 2], id="limit-above-total"),
        pytest.param({"offset": 0}, [0, 1, 2], id="smallest-offset"),
        pytest.param({"offset": 2}, [2], id="offset-of-last-article"),
        pytest.param({"offset": 3}, [], id="offset-equal-to-total"),
        pytest.param({"offset": 4}, [], id="offset-above-total"),
    ],
)
def test_limit_and_offset_select_the_page(
    articles: ArticlesClient,
    user: NewUser,
    three_articles: list[Article],
    official_spec: OfficialSpec,
    page: dict[str, int],
    expected: list[int],
) -> None:
    listed, count = read_list(articles, official_spec, author=user["username"], **page)

    assert slugs(listed) == [three_articles[position]["slug"] for position in expected]
    assert count == 3


@pytest.mark.parametrize(
    ("name", "value"),
    [
        pytest.param("limit", 0, id="zero-limit", marks=backend_bug(35)),
        pytest.param("limit", -1, id="negative-limit", marks=backend_bug(36)),
        pytest.param("limit", "abc", id="text-limit"),
        pytest.param("limit", "1.5", id="decimal-limit"),
        pytest.param("limit", "", id="empty-limit"),
        pytest.param("offset", -1, id="negative-offset", marks=backend_bug(36)),
        pytest.param("offset", "abc", id="text-offset"),
        pytest.param("offset", "1.5", id="decimal-offset"),
        pytest.param("offset", "", id="empty-offset"),
    ],
)
def test_list_rejects_invalid_limit_or_offset(
    articles: ArticlesClient, official_spec: OfficialSpec, name: str, value: object
) -> None:
    response = articles.list(**{name: value})

    assert response.status_code == 422
    official_spec.check(response)
    assert name in response.json()["errors"]


@pytest.mark.parametrize(
    "value",
    [
        pytest.param(1000, id="thousand"),
        pytest.param(2**63, id="beyond-64-bit", marks=backend_bug(37)),
    ],
)
@pytest.mark.parametrize("name", ["limit", "offset"])
def test_very_large_limit_or_offset_works_or_is_rejected(
    articles: ArticlesClient,
    user: NewUser,
    three_articles: list[Article],
    official_spec: OfficialSpec,
    name: str,
    value: int,
) -> None:
    response = articles.list(author=user["username"], **{name: value})

    assert response.status_code in (200, 422)
    official_spec.check(response)
    if response.status_code == 200:
        expected = three_articles if name == "limit" else []
        assert slugs(response.json()["articles"]) == slugs(expected)
        assert response.json()["articlesCount"] == 3
    else:
        assert name in response.json()["errors"]


# Login


@backend_bug(38)
def test_list_rejects_invalid_token(
    http: HttpClient, invalid_token: str, official_spec: OfficialSpec
) -> None:
    response = ArticlesClient(http.with_token(invalid_token)).list()

    assert response.status_code == 401
    official_spec.check(response)
