import pytest

from framework.clients.articles import ArticlesClient
from framework.clients.tags import TagsClient
from framework.data import new_article, unique
from framework.http_client import HttpClient
from framework.official_spec import OfficialSpec


def assert_each_listed_once(
    client: TagsClient, expected: list[str], official_spec: OfficialSpec
) -> None:
    """Fail unless the tag list has each of these tags exactly once, among any others."""
    response = client.list()
    assert response.status_code == 200
    official_spec.check(response)
    listed = response.json()["tags"]
    assert {tag: listed.count(tag) for tag in expected} == dict.fromkeys(expected, 1)


@pytest.fixture
def author(http: HttpClient, token: str) -> ArticlesClient:
    """A client logged in as `user`."""
    return ArticlesClient(http.with_token(token))


@pytest.mark.smoke
def test_tag_list_loads(tags: TagsClient, official_spec: OfficialSpec) -> None:
    response = tags.list()

    assert response.status_code == 200
    official_spec.check(response)


def test_tags_on_a_new_article_are_listed(
    author: ArticlesClient, tags: TagsClient, official_spec: OfficialSpec
) -> None:
    article = new_article()

    author.create(article).raise_for_status()

    assert_each_listed_once(tags, article["tagList"], official_spec)


def test_tag_shared_by_several_articles_is_listed_once(
    author: ArticlesClient, tags: TagsClient, official_spec: OfficialSpec
) -> None:
    shared, first, second = unique("dragons"), unique("training"), unique("riding")

    for own in (first, second):
        author.create({**new_article(), "tagList": [shared, own]}).raise_for_status()

    assert_each_listed_once(tags, [shared, first, second], official_spec)


def test_tag_added_by_an_update_is_listed(
    author: ArticlesClient, tags: TagsClient, official_spec: OfficialSpec
) -> None:
    created = author.create(new_article())
    created.raise_for_status()
    added = unique("riding")

    author.update(created.json()["article"]["slug"], {"tagList": [added]}).raise_for_status()

    assert_each_listed_once(tags, [added], official_spec)
