from collections.abc import Iterator

import httpx
import pytest

from framework.clients.tags import TagsClient
from framework.clients.users import UsersClient
from framework.http_client import HttpClient
from framework.settings import Settings


@pytest.fixture(scope="session")
def settings() -> Settings:
    return Settings()


@pytest.fixture(scope="session")
def http(settings: Settings) -> Iterator[HttpClient]:
    """The shared HTTP client, without a login."""
    with httpx.Client(base_url=settings.api_url) as connection:
        yield HttpClient(connection)


@pytest.fixture
def tags(http: HttpClient) -> TagsClient:
    return TagsClient(http)


@pytest.fixture
def users(http: HttpClient) -> UsersClient:
    return UsersClient(http)
