from collections.abc import Callable
from datetime import datetime
from typing import Any, NamedTuple

import httpx
import pytest

from framework.backend_bugs import backend_bug
from framework.clients.articles import ArticlesClient
from framework.clients.profiles import ProfilesClient
from framework.data import NewUser, new_article, unique
from framework.http_client import HttpClient
from framework.official_spec import OfficialSpec

Article = dict[str, Any]


def read_list(
    reader: ArticlesClient, official_spec: OfficialSpec, **query: object
) -> tuple[list[Article], int]:
    """The listed articles and the total count. Fails unless the request succeeds."""
    return _read(reader.list(**query), official_spec)


def read_feed(
    reader: ArticlesClient, official_spec: OfficialSpec, **query: object
) -> tuple[list[Article], int]:
    """The articles in the feed and the total count. Fails unless the request succeeds."""
    return _read(reader.feed(**query), official_spec)


def _read(response: httpx.Response, official_spec: OfficialSpec) -> tuple[list[Article], int]:
    assert response.status_code == 200
    official_spec.check(response)
    return response.json()["articles"], response.json()["articlesCount"]


def slugs(articles: list[Article]) -> list[str]:
    return [article["slug"] for article in articles]


def assert_lists(listed: list[Article], created: list[Article], *, following: bool) -> None:
    """Fail unless these articles are listed in this order, with the values they were created with.

    `following` is whether the reader follows the authors.
    """
    # The Official Spec doesn't include the body in lists.
    expected = [
        {
            **{name: value for name, value in article.items() if name != "body"},
            "author": {**article["author"], "following": following},
            # Tags are sorted, because any order is correct.
            "tagList": sorted(article["tagList"]),
        }
        for article in created
    ]
    actual = [{**article, "tagList": sorted(article["tagList"])} for article in listed]
    assert [{name: article[name] for name in expected[0]} for article in actual] == expected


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


@pytest.fixture
def reader_http(log_in_new_user: Callable[[], HttpClient]) -> HttpClient:
    """A login for `reader`."""
    return log_in_new_user()


@pytest.fixture
def reader(reader_http: HttpClient) -> ArticlesClient:
    """A client logged in as someone who hasn't written anything and doesn't follow anyone yet."""
    return ArticlesClient(reader_http)


@pytest.fixture
def reader_profiles(reader_http: HttpClient) -> ProfilesClient:
    """Lets `reader` follow and unfollow."""
    return ProfilesClient(reader_http)


@pytest.fixture
def follower(
    reader: ArticlesClient, reader_profiles: ProfilesClient, user: NewUser
) -> ArticlesClient:
    """`reader`, who now follows `user` and nobody else."""
    reader_profiles.follow(user["username"]).raise_for_status()
    return reader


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

    assert_lists(listed, three_articles, following=False)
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

# `limit` and `offset`, and the positions of the articles they select from a list of three.
PAGES_OF_THREE = [
    pytest.param({"limit": 1}, [0], id="smallest-limit"),
    pytest.param({"limit": 3}, [0, 1, 2], id="limit-equal-to-total"),
    pytest.param({"limit": 4}, [0, 1, 2], id="limit-above-total"),
    pytest.param({"offset": 0}, [0, 1, 2], id="smallest-offset"),
    pytest.param({"offset": 2}, [2], id="offset-of-last-article"),
    pytest.param({"offset": 3}, [], id="offset-equal-to-total"),
    pytest.param({"offset": 4}, [], id="offset-above-total"),
    pytest.param({"limit": 2, "offset": 0}, [0, 1], id="first-page"),
    pytest.param({"limit": 2, "offset": 2}, [2], id="second-page"),
]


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


@pytest.mark.parametrize(("page", "expected"), PAGES_OF_THREE)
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


def assert_works_or_is_rejected(
    response: httpx.Response, name: str, matches: list[Article], official_spec: OfficialSpec
) -> None:
    """Fail unless a very large `limit` or `offset` was applied correctly or rejected by name."""
    assert response.status_code in (200, 422)
    official_spec.check(response)
    if response.status_code == 200:
        expected = matches if name == "limit" else []
        assert slugs(response.json()["articles"]) == slugs(expected)
        assert response.json()["articlesCount"] == len(matches)
    else:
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

    assert_works_or_is_rejected(response, name, three_articles, official_spec)


# Login


@backend_bug(38)
def test_list_rejects_invalid_token(
    http: HttpClient, invalid_token: str, official_spec: OfficialSpec
) -> None:
    response = ArticlesClient(http.with_token(invalid_token)).list()

    assert response.status_code == 401
    official_spec.check(response)


# Feed


def test_feed_lists_only_articles_by_followed_authors(
    follower: ArticlesClient,
    reader_profiles: ProfilesClient,
    author: ArticlesClient,
    other_author: ArticlesClient,
    log_in_new_user: Callable[[], HttpClient],
    official_spec: OfficialSpec,
) -> None:
    stranger = ArticlesClient(log_in_new_user())
    # The authors take turns, so that newest first differs from sorting by author.
    first = create_article(author, unique("dragons"), unique("training"))
    second = create_article(other_author)
    create_article(stranger)
    create_article(follower)  # the reader's own article
    third = create_article(author)
    reader_profiles.follow(second["author"]["username"]).raise_for_status()

    listed, count = read_feed(follower, official_spec)

    assert_lists(listed, [third, second, first], following=True)
    assert count == 3


def test_feed_is_empty_when_nobody_is_followed(
    author: ArticlesClient,
    follower: ArticlesClient,
    three_articles: list[Article],
    official_spec: OfficialSpec,
) -> None:
    create_article(follower)

    # Being followed, or having written articles, doesn't fill your own feed.
    assert read_feed(author, official_spec) == ([], 0)


def test_feed_is_empty_when_followed_authors_have_no_articles(
    follower: ArticlesClient, other_author: ArticlesClient, official_spec: OfficialSpec
) -> None:
    create_article(other_author)

    assert read_feed(follower, official_spec) == ([], 0)


def test_feed_changes_after_following_and_unfollowing(
    reader: ArticlesClient,
    reader_profiles: ProfilesClient,
    author: ArticlesClient,
    other_author: ArticlesClient,
    official_spec: OfficialSpec,
) -> None:
    older = create_article(author)
    newer = create_article(other_author)
    assert read_feed(reader, official_spec) == ([], 0)

    reader_profiles.follow(older["author"]["username"]).raise_for_status()
    listed, count = read_feed(reader, official_spec)
    assert (slugs(listed), count) == ([older["slug"]], 1)

    reader_profiles.follow(newer["author"]["username"]).raise_for_status()
    listed, count = read_feed(reader, official_spec)
    assert (slugs(listed), count) == (slugs([newer, older]), 2)

    reader_profiles.unfollow(older["author"]["username"]).raise_for_status()
    listed, count = read_feed(reader, official_spec)
    assert (slugs(listed), count) == ([newer["slug"]], 1)

    reader_profiles.unfollow(newer["author"]["username"]).raise_for_status()
    assert read_feed(reader, official_spec) == ([], 0)


def test_new_article_by_followed_author_appears_first_in_feed(
    follower: ArticlesClient,
    author: ArticlesClient,
    three_articles: list[Article],
    official_spec: OfficialSpec,
) -> None:
    newest = create_article(author)

    listed, count = read_feed(follower, official_spec)

    assert slugs(listed) == slugs([newest, *three_articles])
    assert count == 4


def test_editing_an_article_does_not_move_it_in_the_feed(
    follower: ArticlesClient,
    author: ArticlesClient,
    three_articles: list[Article],
    official_spec: OfficialSpec,
) -> None:
    oldest = three_articles[-1]
    author.update(oldest["slug"], {"body": "Edited"}).raise_for_status()

    listed, _ = read_feed(follower, official_spec)

    assert slugs(listed) == slugs(three_articles)


# Feed pagination


def test_feed_returns_the_20_newest_articles_by_default(
    follower: ArticlesClient, more_than_a_page: list[Article], official_spec: OfficialSpec
) -> None:
    listed, count = read_feed(follower, official_spec)

    assert slugs(listed) == slugs(more_than_a_page[:20])
    assert count == 21


def test_feed_limit_can_be_higher_than_the_default(
    follower: ArticlesClient, more_than_a_page: list[Article], official_spec: OfficialSpec
) -> None:
    listed, count = read_feed(follower, official_spec, limit=21)

    assert slugs(listed) == slugs(more_than_a_page)
    assert count == 21


@pytest.mark.parametrize(("page", "expected"), PAGES_OF_THREE)
def test_limit_and_offset_select_the_page_of_the_feed(
    follower: ArticlesClient,
    three_articles: list[Article],
    official_spec: OfficialSpec,
    page: dict[str, int],
    expected: list[int],
) -> None:
    listed, count = read_feed(follower, official_spec, **page)

    assert slugs(listed) == [three_articles[position]["slug"] for position in expected]
    assert count == 3


@pytest.mark.parametrize(
    ("name", "value"),
    [
        pytest.param("limit", 0, id="zero-limit", marks=backend_bug(49)),
        pytest.param("limit", -1, id="negative-limit", marks=backend_bug(50)),
        pytest.param("limit", "abc", id="text-limit"),
        pytest.param("limit", "1.5", id="decimal-limit"),
        pytest.param("limit", "", id="empty-limit"),
        pytest.param("offset", -1, id="negative-offset", marks=backend_bug(50)),
        pytest.param("offset", "abc", id="text-offset"),
        pytest.param("offset", "1.5", id="decimal-offset"),
        pytest.param("offset", "", id="empty-offset"),
    ],
)
def test_feed_rejects_invalid_limit_or_offset(
    reader: ArticlesClient, official_spec: OfficialSpec, name: str, value: object
) -> None:
    response = reader.feed(**{name: value})

    assert response.status_code == 422
    official_spec.check(response)
    assert name in response.json()["errors"]


@pytest.mark.parametrize(
    "value",
    [
        pytest.param(1000, id="thousand"),
        pytest.param(2**63, id="beyond-64-bit", marks=backend_bug(51)),
    ],
)
@pytest.mark.parametrize("name", ["limit", "offset"])
def test_very_large_feed_limit_or_offset_works_or_is_rejected(
    follower: ArticlesClient,
    three_articles: list[Article],
    official_spec: OfficialSpec,
    name: str,
    value: int,
) -> None:
    response = follower.feed(**{name: value})

    assert_works_or_is_rejected(response, name, three_articles, official_spec)


# Feed login


def test_feed_requires_a_token(articles: ArticlesClient, official_spec: OfficialSpec) -> None:
    response = articles.feed()

    assert response.status_code == 401
    official_spec.check(response)


def test_feed_rejects_invalid_token(
    http: HttpClient, invalid_token: str, official_spec: OfficialSpec
) -> None:
    response = ArticlesClient(http.with_token(invalid_token)).feed()

    assert response.status_code == 401
    official_spec.check(response)


# What each user sees


class Shown(NamedTuple):
    """The values of a listed article that depend on favorites and follows."""

    favorited: bool
    favorites_count: int
    following: bool


def shown(listed: list[Article]) -> dict[str, Shown]:
    """What a list shows for each slug."""
    return {
        article["slug"]: Shown(
            favorited=article["favorited"],
            favorites_count=article["favoritesCount"],
            following=article["author"]["following"],
        )
        for article in listed
    }


@pytest.fixture
def mixed_articles(
    author: ArticlesClient, other_author: ArticlesClient, follower: ArticlesClient
) -> tuple[str, list[str]]:
    """A tag, and the slugs of the three articles that have it.

    `follower` favorited the first and third, and follows the author of the first and second.
    `author` favorited the third, which is by `other_author`.
    """
    tag = unique("dragons")
    first, second, third = (
        create_article(writer, tag)["slug"] for writer in (author, author, other_author)
    )
    for client, slug in [(follower, first), (follower, third), (author, third)]:
        client.favorite(slug).raise_for_status()
    return tag, [first, second, third]


@backend_bug(48)
@pytest.mark.parametrize(
    ("viewer", "expected"),
    [
        pytest.param(
            "follower",
            [
                Shown(favorited=True, favorites_count=1, following=True),
                Shown(favorited=False, favorites_count=0, following=True),
                Shown(favorited=True, favorites_count=2, following=False),
            ],
            id="follower",
        ),
        pytest.param(
            "author",
            [
                Shown(favorited=False, favorites_count=1, following=False),
                Shown(favorited=False, favorites_count=0, following=False),
                Shown(favorited=True, favorites_count=2, following=False),
            ],
            id="author",
        ),
    ],
)
def test_list_shows_each_user_their_own_favorites_and_follows(
    request: pytest.FixtureRequest,
    mixed_articles: tuple[str, list[str]],
    official_spec: OfficialSpec,
    viewer: str,
    expected: list[Shown],
) -> None:
    tag, created = mixed_articles
    client: ArticlesClient = request.getfixturevalue(viewer)

    listed, _ = read_list(client, official_spec, tag=tag)

    assert shown(listed) == dict(zip(created, expected, strict=True))


@pytest.mark.parametrize(
    "viewer",
    [
        pytest.param("articles", id="without-login"),
        pytest.param("other_author", id="user-without-favorites-or-follows"),
    ],
)
def test_list_does_not_show_other_users_favorites_and_follows(
    request: pytest.FixtureRequest,
    mixed_articles: tuple[str, list[str]],
    official_spec: OfficialSpec,
    viewer: str,
) -> None:
    tag, (first, second, third) = mixed_articles
    client: ArticlesClient = request.getfixturevalue(viewer)

    listed, _ = read_list(client, official_spec, tag=tag)

    # Only the counts are shared.
    assert shown(listed) == {
        first: Shown(favorited=False, favorites_count=1, following=False),
        second: Shown(favorited=False, favorites_count=0, following=False),
        third: Shown(favorited=False, favorites_count=2, following=False),
    }


@pytest.mark.parametrize(
    ("viewer", "favorited"),
    [
        pytest.param("reader", True, id="logged-in", marks=backend_bug(48)),
        pytest.param("articles", False, id="without-login"),
    ],
)
def test_favorited_filter_shows_the_readers_own_favorites(
    request: pytest.FixtureRequest,
    author: ArticlesClient,
    reader: ArticlesClient,
    user: NewUser,
    official_spec: OfficialSpec,
    viewer: str,
    favorited: bool,
) -> None:
    both = create_article(author)["slug"]
    only_author = create_article(author)["slug"]
    for client, slug in [(author, both), (author, only_author), (reader, both)]:
        client.favorite(slug).raise_for_status()
    viewing_client: ArticlesClient = request.getfixturevalue(viewer)

    # The filter names `user`, but `favorited` is about whoever is asking.
    listed, _ = read_list(viewing_client, official_spec, favorited=user["username"])

    assert shown(listed) == {
        both: Shown(favorited=favorited, favorites_count=2, following=False),
        only_author: Shown(favorited=False, favorites_count=1, following=False),
    }


@backend_bug(48)
def test_list_changes_after_unfavoriting_and_unfollowing(
    author: ArticlesClient,
    follower: ArticlesClient,
    reader_profiles: ProfilesClient,
    user: NewUser,
    official_spec: OfficialSpec,
) -> None:
    slug = create_article(author)["slug"]
    follower.favorite(slug).raise_for_status()
    listed, _ = read_list(follower, official_spec, author=user["username"])
    assert shown(listed) == {slug: Shown(favorited=True, favorites_count=1, following=True)}

    follower.unfavorite(slug).raise_for_status()
    listed, _ = read_list(follower, official_spec, author=user["username"])
    assert shown(listed) == {slug: Shown(favorited=False, favorites_count=0, following=True)}

    reader_profiles.unfollow(user["username"]).raise_for_status()
    listed, _ = read_list(follower, official_spec, author=user["username"])
    assert shown(listed) == {slug: Shown(favorited=False, favorites_count=0, following=False)}


def test_feed_shows_each_user_their_own_favorites(
    author: ArticlesClient,
    follower: ArticlesClient,
    user: NewUser,
    log_in_new_user: Callable[[], HttpClient],
    official_spec: OfficialSpec,
) -> None:
    other_http = log_in_new_user()
    ProfilesClient(other_http).follow(user["username"]).raise_for_status()
    other_follower = ArticlesClient(other_http)
    shared, single, unloved = (create_article(author)["slug"] for _ in range(3))
    for client, slug in [(follower, shared), (other_follower, shared), (follower, single)]:
        client.favorite(slug).raise_for_status()

    listed, _ = read_feed(follower, official_spec)
    assert shown(listed) == {
        shared: Shown(favorited=True, favorites_count=2, following=True),
        single: Shown(favorited=True, favorites_count=1, following=True),
        unloved: Shown(favorited=False, favorites_count=0, following=True),
    }
    listed, _ = read_feed(other_follower, official_spec)
    assert shown(listed) == {
        shared: Shown(favorited=True, favorites_count=2, following=True),
        single: Shown(favorited=False, favorites_count=1, following=True),
        unloved: Shown(favorited=False, favorites_count=0, following=True),
    }


def test_feed_changes_after_favoriting_and_unfavoriting(
    author: ArticlesClient, follower: ArticlesClient, official_spec: OfficialSpec
) -> None:
    slug = create_article(author)["slug"]

    follower.favorite(slug).raise_for_status()
    listed, _ = read_feed(follower, official_spec)
    assert shown(listed) == {slug: Shown(favorited=True, favorites_count=1, following=True)}

    follower.unfavorite(slug).raise_for_status()
    listed, _ = read_feed(follower, official_spec)
    assert shown(listed) == {slug: Shown(favorited=False, favorites_count=0, following=True)}
