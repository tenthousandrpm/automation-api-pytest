import pytest

from framework.backend_bugs import backend_bug
from framework.clients.users import UsersClient
from framework.data import NewUser, new_user, unique, unique_whitespace
from framework.http_client import HttpClient
from framework.official_spec import OfficialSpec


@pytest.fixture
def user(users: UsersClient) -> NewUser:
    """The details of a user who is already registered."""
    details = new_user()
    users.register(details).raise_for_status()
    return details


@pytest.fixture
def token(users: UsersClient, user: NewUser) -> str:
    """A login token for `user`."""
    response = users.login({"email": user["email"], "password": user["password"]})
    response.raise_for_status()
    return str(response.json()["user"]["token"])


@pytest.fixture
def logged_in(http: HttpClient, token: str) -> UsersClient:
    """A client logged in as `user`."""
    return UsersClient(http.with_token(token))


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

    logged_in = users.login({"email": user["email"], "password": user["password"]})
    assert logged_in.status_code == 200
    official_spec.check(logged_in)
    assert logged_in.json()["user"]["username"] == user["username"]
    assert logged_in.json()["user"]["email"] == user["email"]

    for response in (registered, logged_in):
        current = UsersClient(http.with_token(response.json()["user"]["token"])).get_current()
        assert current.status_code == 200
        official_spec.check(current)
        assert current.json()["user"]["username"] == user["username"]
        assert current.json()["user"]["email"] == user["email"]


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


# Login


def test_login_rejects_wrong_password(
    users: UsersClient, user: NewUser, official_spec: OfficialSpec
) -> None:
    response = users.login({"email": user["email"], "password": "not-the-password"})

    assert response.status_code == 401
    official_spec.check(response)


def test_login_rejects_unknown_email(users: UsersClient, official_spec: OfficialSpec) -> None:
    never_registered = new_user()

    response = users.login(
        {"email": never_registered["email"], "password": never_registered["password"]}
    )

    assert response.status_code == 401
    official_spec.check(response)


@pytest.mark.parametrize("field", ["email", "password"])
@pytest.mark.parametrize("value", [pytest.param("", id="empty"), pytest.param(None, id="null")])
def test_login_rejects_blank_field(
    users: UsersClient, user: NewUser, official_spec: OfficialSpec, field: str, value: object
) -> None:
    credentials = {"email": user["email"], "password": user["password"]}

    response = users.login({**credentials, field: value})

    assert response.status_code == 422
    official_spec.check(response)
    assert field in response.json()["errors"]


@pytest.mark.parametrize(("missing", "sent"), [("email", "password"), ("password", "email")])
def test_login_rejects_missing_field(
    users: UsersClient, user: NewUser, official_spec: OfficialSpec, missing: str, sent: str
) -> None:
    credentials = {"email": user["email"], "password": user["password"]}

    response = users.login({sent: credentials[sent]})

    assert response.status_code == 422
    official_spec.check(response)
    assert missing in response.json()["errors"]


# Current user


def without_token(user: dict[str, object]) -> dict[str, object]:
    """The user's details. The Backend may issue a new token in any response."""
    return {field: value for field, value in user.items() if field != "token"}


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
    assert without_token(updated.json()["user"]) == expected

    current = logged_in.get_current()
    assert current.status_code == 200
    official_spec.check(current)
    assert without_token(current.json()["user"]) == expected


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

    with_old = users.login({"email": user["email"], "password": user["password"]})
    assert with_old.status_code == 401
    official_spec.check(with_old)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        pytest.param("username", "", id="empty-username"),
        pytest.param("email", "", id="empty-email", marks=backend_bug(22)),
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
        pytest.param("username", 12345, id="number-username", marks=backend_bug(22)),
        pytest.param("email", 12345, id="number-email", marks=backend_bug(22)),
        pytest.param("password", 12345, id="number-password", marks=backend_bug(22)),
        pytest.param("bio", 12345, id="number-bio", marks=backend_bug(22)),
        pytest.param("image", 12345, id="number-image", marks=backend_bug(22)),
        pytest.param("email", "not-an-email", id="malformed-email", marks=backend_bug(22)),
    ],
)
def test_update_rejects_blank_or_invalid_field(
    logged_in: UsersClient, official_spec: OfficialSpec, field: str, value: object
) -> None:
    response = logged_in.update_current({field: value})

    assert response.status_code == 422
    official_spec.check(response)
    assert field in response.json()["errors"]


def test_rejected_update_changes_nothing(logged_in: UsersClient, user: NewUser) -> None:
    response = logged_in.update_current({"bio": "Should not be saved", "username": ""})
    assert response.status_code == 422

    current = logged_in.get_current()
    assert current.status_code == 200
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


@pytest.fixture(params=["malformed", "wrong-signature"])
def invalid_token(request: pytest.FixtureRequest, token: str) -> str:
    if request.param == "malformed":
        return "not-a-token"
    # A real token whose signature no longer matches.
    content, signature = token.rsplit(".", 1)
    return f"{content}.{signature[::-1]}"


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
    assert logged_in.get_current().json()["user"]["bio"] is None
