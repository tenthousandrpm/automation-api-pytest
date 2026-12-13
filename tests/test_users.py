import pytest

from framework.clients.users import UsersClient
from framework.data import new_user
from framework.http_client import HttpClient
from framework.official_spec import OfficialSpec


@pytest.mark.smoke
def test_new_user_can_register_and_log_in(
    http: HttpClient, users: UsersClient, official_spec: OfficialSpec
) -> None:
    user = new_user()

    registered = users.register(user)
    assert registered.status_code == 201
    official_spec.check(registered)
    assert registered.json()["user"]["username"] == user["username"]
    assert registered.json()["user"]["email"] == user["email"]

    logged_in = users.login(email=user["email"], password=user["password"])
    assert logged_in.status_code == 200
    official_spec.check(logged_in)
    assert logged_in.json()["user"]["username"] == user["username"]

    logged_in_users = UsersClient(http.with_token(logged_in.json()["user"]["token"]))
    current = logged_in_users.get_current()
    assert current.status_code == 200
    official_spec.check(current)
    assert current.json()["user"]["username"] == user["username"]
