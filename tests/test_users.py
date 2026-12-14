import pytest

from framework.backend_bugs import backend_bug
from framework.clients.users import UsersClient
from framework.data import NewUser, credentials, new_user, unique, unique_whitespace
from framework.http_client import HttpClient
from framework.official_spec import OfficialSpec


@pytest.fixture
def logged_in(http: HttpClient, token: str) -> UsersClient:
    """A client logged in as `user`."""
    return UsersClient(http.with_token(token))


@pytest.mark.smoke
def test_new_user_can_register_and_log_in(
    http: HttpClient, users: UsersClient, official_spec: OfficialSpec
) -> None:
    user = new_user()
    expected = {"username": user["username"], "email": user["email"], "bio": None, "image": None}

    registered = users.register(user)
    assert registered.status_code == 201
    official_spec.check(registered)
    assert registered.json()["user"].items() >= expected.items()

    logged_in = users.login(credentials(user))
    assert logged_in.status_code == 200
    official_spec.check(logged_in)
    assert logged_in.json()["user"].items() >= expected.items()

    for response in (registered, logged_in):
        current = UsersClient(http.with_token(response.json()["user"]["token"])).get_current()
        assert current.status_code == 200
        official_spec.check(current)
        assert current.json()["user"].items() >= expected.items()


# Registration


@pytest.mark.parametrize(
    ("field", "value"),
    [
        pytest.param("username", "", id="empty-username"),
        pytest.param("email", "", id="empty-email"),
        pytest.param("password", "", id="empty-password"),
        pytest.param(
            "username", unique_whitespace(), id="whitespace-username", marks=backend_bug(21)
        ),
        pytest.param(
            "password", unique_whitespace(), id="whitespace-password", marks=backend_bug(21)
        ),
        pytest.param("username", None, id="null-username"),
        pytest.param("email", None, id="null-email"),
        pytest.param("password", None, id="null-password"),
        pytest.param("username", 12345, id="number-username"),
        pytest.param("email", 12345, id="number-email"),
        pytest.param("password", 12345, id="number-password"),
        pytest.param("email", "not-an-email", id="malformed-email"),
    ],
)
def test_registration_rejects_blank_or_invalid_field(
    users: UsersClient, official_spec: OfficialSpec, field: str, value: object
) -> None:
    response = users.register({**new_user(), field: value})

    assert response.status_code == 422
    official_spec.check(response)
    assert field in response.json()["errors"]


@pytest.mark.parametrize("field", ["username", "email", "password"])
def test_registration_rejects_missing_field(
    users: UsersClient, official_spec: OfficialSpec, field: str
) -> None:
    details = {name: value for name, value in new_user().items() if name != field}

    response = users.register(details)

    assert response.status_code == 422
    official_spec.check(response)
    assert field in response.json()["errors"]


def test_registration_rejects_taken_username(
    users: UsersClient, user: NewUser, official_spec: OfficialSpec
) -> None:
    response = users.register(new_user(username=user["username"]))

    assert response.status_code == 409
    official_spec.check(response)
    assert "username" in response.json()["errors"]


def test_registration_rejects_taken_email(
    users: UsersClient, user: NewUser, official_spec: OfficialSpec
) -> None:
    response = users.register(new_user(email=user["email"]))

    assert response.status_code == 409
    official_spec.check(response)
    assert "email" in response.json()["errors"]


@backend_bug(24)
def test_registration_rejects_taken_email_in_different_case(
    users: UsersClient, user: NewUser, official_spec: OfficialSpec
) -> None:
    name, domain = user["email"].split("@")

    response = users.register(new_user(email=f"{name.upper()}@{domain}"))

    assert response.status_code == 409
    official_spec.check(response)
    assert "email" in response.json()["errors"]


# Login


def test_login_rejects_wrong_password(
    users: UsersClient, user: NewUser, official_spec: OfficialSpec
) -> None:
    response = users.login({"email": user["email"], "password": "not-the-password"})

    assert response.status_code == 401
    official_spec.check(response)


def test_login_rejects_unknown_email(users: UsersClient, official_spec: OfficialSpec) -> None:
    response = users.login(credentials(new_user()))

    assert response.status_code == 401
    official_spec.check(response)


@pytest.mark.parametrize("field", ["email", "password"])
@pytest.mark.parametrize("value", [pytest.param("", id="empty"), pytest.param(None, id="null")])
def test_login_rejects_blank_field(
    users: UsersClient, user: NewUser, official_spec: OfficialSpec, field: str, value: object
) -> None:
    response = users.login({**credentials(user), field: value})

    assert response.status_code in (401, 422)
    official_spec.check(response)


@pytest.mark.parametrize("field", ["email", "password"])
def test_login_rejects_missing_field(
    users: UsersClient, user: NewUser, official_spec: OfficialSpec, field: str
) -> None:
    incomplete = {name: value for name, value in credentials(user).items() if name != field}

    response = users.login(incomplete)

    assert response.status_code in (401, 422)
    official_spec.check(response)


# Current user


@pytest.mark.parametrize("field", ["username", "email", "bio", "image"])
def test_update_changes_only_the_given_field(
    logged_in: UsersClient, user: NewUser, official_spec: OfficialSpec, field: str
) -> None:
    # Every field has a value first, so that losing one would show.
    original = {
        "username": user["username"],
        "email": user["email"],
        "bio": "Original bio",
        "image": "https://example.com/original.jpg",
    }
    logged_in.update_current(original).raise_for_status()
    new_values = {
        "username": unique("renamed"),
        "email": f"{unique('renamed')}@example.com",
        "bio": "I like to skateboard",
        "image": "https://example.com/new.jpg",
    }
    expected = {**original, field: new_values[field]}

    updated = logged_in.update_current({field: new_values[field]})
    assert updated.status_code == 200
    official_spec.check(updated)
    assert updated.json()["user"].items() >= expected.items()

    current = logged_in.get_current()
    assert current.status_code == 200
    official_spec.check(current)
    assert current.json()["user"].items() >= expected.items()


def test_login_works_after_changing_username_and_email(
    http: HttpClient,
    users: UsersClient,
    logged_in: UsersClient,
    user: NewUser,
    official_spec: OfficialSpec,
) -> None:
    renamed = new_user()
    expected = {"username": renamed["username"], "email": renamed["email"]}

    updated = logged_in.update_current(expected)
    assert updated.status_code == 200
    official_spec.check(updated)
    assert updated.json()["user"].items() >= expected.items()

    # The token in the response belongs to the renamed user.
    current = UsersClient(http.with_token(updated.json()["user"]["token"])).get_current()
    assert current.status_code == 200
    official_spec.check(current)
    assert current.json()["user"].items() >= expected.items()

    with_new = users.login({"email": renamed["email"], "password": user["password"]})
    assert with_new.status_code == 200
    official_spec.check(with_new)
    assert with_new.json()["user"].items() >= expected.items()

    with_old = users.login(credentials(user))
    assert with_old.status_code == 401
    official_spec.check(with_old)


@pytest.mark.parametrize("field", ["bio", "image"])
@pytest.mark.parametrize("value", [pytest.param("", id="empty"), pytest.param(None, id="null")])
def test_bio_and_image_can_be_cleared(
    logged_in: UsersClient, official_spec: OfficialSpec, field: str, value: str | None
) -> None:
    logged_in.update_current({field: "https://example.com/original"}).raise_for_status()

    updated = logged_in.update_current({field: value})
    assert updated.status_code == 200
    official_spec.check(updated)
    assert updated.json()["user"][field] is None

    current = logged_in.get_current()
    assert current.status_code == 200
    official_spec.check(current)
    assert current.json()["user"][field] is None


def test_password_change_replaces_the_old_password(
    users: UsersClient, logged_in: UsersClient, user: NewUser, official_spec: OfficialSpec
) -> None:
    updated = logged_in.update_current({"password": "a-brand-new-password"})
    assert updated.status_code == 200
    official_spec.check(updated)

    with_new = users.login({"email": user["email"], "password": "a-brand-new-password"})
    assert with_new.status_code == 200
    official_spec.check(with_new)
    assert with_new.json()["user"]["username"] == user["username"]

    with_old = users.login(credentials(user))
    assert with_old.status_code == 401
    official_spec.check(with_old)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        pytest.param("username", "", id="empty-username"),
        pytest.param("password", "", id="empty-password"),
        pytest.param("username", None, id="null-username"),
        pytest.param("email", None, id="null-email"),
        pytest.param("password", None, id="null-password"),
        pytest.param(
            "username", unique_whitespace(), id="whitespace-username", marks=backend_bug(21)
        ),
        pytest.param(
            "password", unique_whitespace(), id="whitespace-password", marks=backend_bug(21)
        ),
    ],
)
def test_update_rejects_blank_field(
    logged_in: UsersClient, official_spec: OfficialSpec, field: str, value: object
) -> None:
    response = logged_in.update_current({field: value})

    assert response.status_code == 422
    official_spec.check(response)
    assert field in response.json()["errors"]


invalid_updates = pytest.mark.parametrize(
    ("field", "value"),
    [
        pytest.param("username", 12345, id="number-username"),
        pytest.param("email", 12345, id="number-email"),
        pytest.param("password", 12345, id="number-password"),
        pytest.param("bio", 12345, id="number-bio"),
        pytest.param("image", 12345, id="number-image"),
        pytest.param("email", "", id="empty-email"),
        pytest.param("email", "not-an-email", id="malformed-email"),
    ],
)


@invalid_updates
def test_update_rejects_invalid_field(
    logged_in: UsersClient, official_spec: OfficialSpec, field: str, value: object
) -> None:
    response = logged_in.update_current({field: value})

    assert response.status_code == 422
    official_spec.check(response)


# Separate from the test above, so that the Backend Bug can't hide a wrong status code.
@backend_bug(22)
@invalid_updates
def test_update_error_names_the_invalid_field(
    logged_in: UsersClient, field: str, value: object
) -> None:
    response = logged_in.update_current({field: value})

    assert field in response.json()["errors"]


def test_rejected_update_changes_nothing(
    logged_in: UsersClient, user: NewUser, official_spec: OfficialSpec
) -> None:
    response = logged_in.update_current({"bio": "Should not be saved", "username": ""})
    assert response.status_code == 422
    official_spec.check(response)

    current = logged_in.get_current()
    assert current.status_code == 200
    official_spec.check(current)
    assert current.json()["user"]["username"] == user["username"]
    assert current.json()["user"]["bio"] is None


@backend_bug(23)
def test_update_rejects_no_fields(logged_in: UsersClient, official_spec: OfficialSpec) -> None:
    response = logged_in.update_current({})

    assert response.status_code == 422
    official_spec.check(response)


@backend_bug(20)
@pytest.mark.parametrize("field", ["username", "email"])
def test_update_rejects_value_taken_by_another_user(
    users: UsersClient, logged_in: UsersClient, official_spec: OfficialSpec, field: str
) -> None:
    other_user: dict[str, object] = {**new_user()}
    users.register(other_user).raise_for_status()

    response = logged_in.update_current({field: other_user[field]})

    assert response.status_code == 422
    official_spec.check(response)
    assert field in response.json()["errors"]


# Protected endpoints


def test_reading_current_user_requires_a_token(
    users: UsersClient, official_spec: OfficialSpec
) -> None:
    response = users.get_current()

    assert response.status_code == 401
    official_spec.check(response)


def test_updating_current_user_requires_a_token(
    users: UsersClient, official_spec: OfficialSpec
) -> None:
    response = users.update_current({"bio": "Should not be saved"})

    assert response.status_code == 401
    official_spec.check(response)


def test_reading_current_user_rejects_invalid_token(
    http: HttpClient, invalid_token: str, official_spec: OfficialSpec
) -> None:
    response = UsersClient(http.with_token(invalid_token)).get_current()

    assert response.status_code == 401
    official_spec.check(response)


def test_updating_current_user_rejects_invalid_token(
    http: HttpClient, logged_in: UsersClient, invalid_token: str, official_spec: OfficialSpec
) -> None:
    intruder = UsersClient(http.with_token(invalid_token))

    response = intruder.update_current({"bio": "Should not be saved"})

    assert response.status_code == 401
    official_spec.check(response)

    current = logged_in.get_current()
    assert current.status_code == 200
    official_spec.check(current)
    assert current.json()["user"]["bio"] is None
