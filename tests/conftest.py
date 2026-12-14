from collections.abc import Callable, Iterator

import httpx
import pytest

from framework.backend_bugs import link_backend_bugs
from framework.clients.articles import ArticlesClient
from framework.clients.comments import CommentsClient
from framework.clients.profiles import ProfilesClient
from framework.clients.tags import TagsClient
from framework.clients.users import UsersClient
from framework.data import NewUser, credentials, new_user
from framework.http_client import HttpClient
from framework.official_spec import OfficialSpec
from framework.settings import Settings


@pytest.hookimpl(tryfirst=True)
def pytest_configure(config: pytest.Config) -> None:
    # In a parallel run, only the main process clears the old Allure results. Otherwise each
    # worker would too, and they could get in each other's way.
    if hasattr(config, "workerinput"):
        config.option.clean_alluredir = False


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    link_backend_bugs(items)


@pytest.fixture(scope="session")
def settings() -> Settings:
    return Settings()


@pytest.fixture(scope="session")
def http(settings: Settings) -> Iterator[HttpClient]:
    """The shared HTTP client, without a login."""
    with httpx.Client(base_url=settings.api_url) as connection:
        yield HttpClient(connection)


@pytest.fixture(scope="session")
def official_spec(settings: Settings) -> OfficialSpec:
    """Checks whether a response matches the Official Spec."""
    return OfficialSpec(settings.api_url)


@pytest.fixture
def tags(http: HttpClient) -> TagsClient:
    return TagsClient(http)


@pytest.fixture
def users(http: HttpClient) -> UsersClient:
    return UsersClient(http)


@pytest.fixture
def articles(http: HttpClient) -> ArticlesClient:
    return ArticlesClient(http)


@pytest.fixture
def comments(http: HttpClient) -> CommentsClient:
    return CommentsClient(http)


@pytest.fixture
def profiles(http: HttpClient) -> ProfilesClient:
    return ProfilesClient(http)


@pytest.fixture
def user(users: UsersClient) -> NewUser:
    """The details of a user who is already registered."""
    details = new_user()
    users.register(details).raise_for_status()
    return details


@pytest.fixture
def token(users: UsersClient, user: NewUser) -> str:
    """A login token for `user`."""
    response = users.login(credentials(user))
    response.raise_for_status()
    return str(response.json()["user"]["token"])


@pytest.fixture
def log_in_new_user(http: HttpClient, users: UsersClient) -> Callable[[], HttpClient]:
    """Registers another user on each call, and returns a client logged in as them."""

    def log_in() -> HttpClient:
        response = users.register(new_user())
        response.raise_for_status()
        return http.with_token(response.json()["user"]["token"])

    return log_in


@pytest.fixture(params=["malformed", "wrong-signature"])
def invalid_token(request: pytest.FixtureRequest, token: str) -> str:
    """A token the Backend should refuse."""
    if request.param == "malformed":
        return "not-a-token"
    # A real token whose signature no longer matches.
    content, signature = token.rsplit(".", 1)
    return f"{content}.{signature[::-1]}"
