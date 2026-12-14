from collections.abc import Callable
from typing import Any

import pytest

from framework.backend_bugs import backend_bug
from framework.clients.profiles import ProfilesClient
from framework.clients.users import UsersClient
from framework.data import NewUser, new_user, unique
from framework.http_client import HttpClient
from framework.official_spec import OfficialSpec

Profile = dict[str, Any]


def assert_following(
    viewer: ProfilesClient, username: str, expected: bool, official_spec: OfficialSpec
) -> None:
    """Fail unless `viewer` sees `following` as `expected` on this user's profile."""
    response = viewer.get(username)
    assert response.status_code == 200
    official_spec.check(response)
    assert response.json()["profile"]["username"] == username
    assert response.json()["profile"]["following"] is expected


@pytest.fixture
def follower(http: HttpClient, token: str) -> ProfilesClient:
    """A client logged in as `user`, who doesn't follow anyone yet."""
    return ProfilesClient(http.with_token(token))


@pytest.fixture
def celeb_http(log_in_new_user: Callable[[], HttpClient]) -> HttpClient:
    """A login for `celeb`."""
    return log_in_new_user()


@pytest.fixture
def celeb(celeb_http: HttpClient) -> Profile:
    """The profile of another user, for `follower` to follow. They don't follow each other yet."""
    details = {"bio": "I like to skateboard", "image": "https://example.com/celeb.jpg"}
    response = UsersClient(celeb_http).update_current(details)
    response.raise_for_status()
    return {"username": response.json()["user"]["username"], **details, "following": False}


@pytest.fixture
def celeb_client(celeb_http: HttpClient) -> ProfilesClient:
    """A client logged in as `celeb`."""
    return ProfilesClient(celeb_http)


@pytest.fixture
def other_user(log_in_new_user: Callable[[], HttpClient]) -> ProfilesClient:
    """A client logged in as someone who is neither `user` nor `celeb`."""
    return ProfilesClient(log_in_new_user())


@pytest.fixture
def intruder(http: HttpClient, invalid_token: str) -> ProfilesClient:
    """A client that sends an invalid token."""
    return ProfilesClient(http.with_token(invalid_token))


# Viewing


@pytest.mark.parametrize(
    "viewer",
    [
        pytest.param("profiles", id="without-login"),
        pytest.param("follower", id="another-user"),
        pytest.param("celeb_client", id="own-profile"),
    ],
)
def test_profile_can_be_viewed_by_anyone(
    request: pytest.FixtureRequest,
    celeb: Profile,
    official_spec: OfficialSpec,
    viewer: str,
) -> None:
    client: ProfilesClient = request.getfixturevalue(viewer)

    response = client.get(celeb["username"])

    assert response.status_code == 200
    official_spec.check(response)
    assert response.json()["profile"].items() >= celeb.items()


def test_new_user_has_an_empty_profile(
    profiles: ProfilesClient, user: NewUser, official_spec: OfficialSpec
) -> None:
    response = profiles.get(user["username"])

    assert response.status_code == 200
    official_spec.check(response)
    expected = {"username": user["username"], "bio": None, "image": None, "following": False}
    assert response.json()["profile"].items() >= expected.items()


def test_viewing_with_invalid_token_shows_the_public_profile_or_is_rejected(
    follower: ProfilesClient,
    profiles: ProfilesClient,
    intruder: ProfilesClient,
    celeb: Profile,
    official_spec: OfficialSpec,
) -> None:
    # The invalid token may name `user`, so trusting it would show that they follow `celeb`.
    follower.follow(celeb["username"]).raise_for_status()

    response = intruder.get(celeb["username"])

    assert response.status_code in (200, 401)
    official_spec.check(response)
    if response.status_code == 200:
        assert response.json() == profiles.get(celeb["username"]).json()


# Following and unfollowing


def test_following_changes_only_what_the_follower_sees(
    follower: ProfilesClient,
    celeb_client: ProfilesClient,
    other_user: ProfilesClient,
    profiles: ProfilesClient,
    user: NewUser,
    celeb: Profile,
    official_spec: OfficialSpec,
) -> None:
    followed = follower.follow(celeb["username"])
    assert followed.status_code == 200
    official_spec.check(followed)
    assert followed.json()["profile"].items() >= {**celeb, "following": True}.items()

    assert_following(follower, celeb["username"], True, official_spec)
    for viewer in (other_user, profiles, celeb_client):
        assert_following(viewer, celeb["username"], False, official_spec)
    # Following isn't mutual.
    assert_following(celeb_client, user["username"], False, official_spec)


def test_each_followed_user_is_tracked_separately(
    follower: ProfilesClient, users: UsersClient, celeb: Profile, official_spec: OfficialSpec
) -> None:
    second_celeb = new_user()
    users.register(second_celeb).raise_for_status()

    follower.follow(celeb["username"]).raise_for_status()
    assert_following(follower, second_celeb["username"], False, official_spec)

    follower.follow(second_celeb["username"]).raise_for_status()
    assert_following(follower, celeb["username"], True, official_spec)
    assert_following(follower, second_celeb["username"], True, official_spec)

    follower.unfollow(celeb["username"]).raise_for_status()
    assert_following(follower, celeb["username"], False, official_spec)
    assert_following(follower, second_celeb["username"], True, official_spec)


def test_unfollowing_changes_only_what_that_follower_sees(
    follower: ProfilesClient,
    other_user: ProfilesClient,
    celeb: Profile,
    official_spec: OfficialSpec,
) -> None:
    for client in (follower, other_user):
        client.follow(celeb["username"]).raise_for_status()

    unfollowed = follower.unfollow(celeb["username"])
    assert unfollowed.status_code == 200
    official_spec.check(unfollowed)
    assert unfollowed.json()["profile"].items() >= {**celeb, "following": False}.items()

    assert_following(follower, celeb["username"], False, official_spec)
    assert_following(other_user, celeb["username"], True, official_spec)


def test_unfollowed_user_can_be_followed_again(
    follower: ProfilesClient, celeb: Profile, official_spec: OfficialSpec
) -> None:
    follower.follow(celeb["username"]).raise_for_status()
    follower.unfollow(celeb["username"]).raise_for_status()

    response = follower.follow(celeb["username"])

    assert response.status_code == 200
    official_spec.check(response)
    assert_following(follower, celeb["username"], True, official_spec)


# Repeated follows and unfollows


@backend_bug(32)
def test_repeated_follow_succeeds(
    follower: ProfilesClient, celeb: Profile, official_spec: OfficialSpec
) -> None:
    follower.follow(celeb["username"]).raise_for_status()

    response = follower.follow(celeb["username"])

    assert response.status_code == 200
    official_spec.check(response)
    assert response.json()["profile"].items() >= {**celeb, "following": True}.items()


@backend_bug(32)
def test_unfollowing_someone_not_followed_succeeds(
    follower: ProfilesClient, celeb: Profile, official_spec: OfficialSpec
) -> None:
    response = follower.unfollow(celeb["username"])

    assert response.status_code == 200
    official_spec.check(response)
    assert response.json()["profile"].items() >= {**celeb, "following": False}.items()


# Separate from the tests above, so that the Backend Bug can't hide a wrong follow state.
def test_repeated_follows_and_unfollows_change_nothing(
    follower: ProfilesClient, celeb: Profile, official_spec: OfficialSpec
) -> None:
    follower.follow(celeb["username"])
    follower.follow(celeb["username"])
    assert_following(follower, celeb["username"], True, official_spec)

    # One unfollow is enough, however often they were followed.
    follower.unfollow(celeb["username"])
    assert_following(follower, celeb["username"], False, official_spec)

    follower.unfollow(celeb["username"])
    assert_following(follower, celeb["username"], False, official_spec)


# Following yourself


@backend_bug(33)
def test_following_yourself_is_rejected(
    follower: ProfilesClient, user: NewUser, official_spec: OfficialSpec
) -> None:
    response = follower.follow(user["username"])

    assert response.status_code == 422
    official_spec.check(response)


@backend_bug(33)
def test_unfollowing_yourself_is_rejected(
    follower: ProfilesClient, user: NewUser, official_spec: OfficialSpec
) -> None:
    response = follower.unfollow(user["username"])

    assert response.status_code == 422
    official_spec.check(response)


# Separate from the tests above, so that the Backend Bug can't hide a wrong follow state.
def test_own_profile_is_never_followed(
    follower: ProfilesClient, user: NewUser, official_spec: OfficialSpec
) -> None:
    follower.follow(user["username"])
    assert_following(follower, user["username"], False, official_spec)

    follower.unfollow(user["username"])
    assert_following(follower, user["username"], False, official_spec)


# Profiles that don't exist


@pytest.mark.parametrize(
    "viewer",
    [pytest.param("profiles", id="without-login"), pytest.param("follower", id="logged-in")],
)
def test_viewing_unknown_profile_is_rejected(
    request: pytest.FixtureRequest, official_spec: OfficialSpec, viewer: str
) -> None:
    client: ProfilesClient = request.getfixturevalue(viewer)

    response = client.get(unique("unknown"))

    assert response.status_code == 404
    official_spec.check(response)
    assert "profile" in response.json()["errors"]


def test_following_unknown_profile_is_rejected(
    follower: ProfilesClient, official_spec: OfficialSpec
) -> None:
    response = follower.follow(unique("unknown"))

    assert response.status_code == 404
    official_spec.check(response)
    assert "profile" in response.json()["errors"]


def test_unfollowing_unknown_profile_is_rejected(
    follower: ProfilesClient, official_spec: OfficialSpec
) -> None:
    response = follower.unfollow(unique("unknown"))

    assert response.status_code == 404
    official_spec.check(response)
    assert "profile" in response.json()["errors"]


# Missing and invalid tokens


def test_following_requires_a_token(
    profiles: ProfilesClient, celeb: Profile, official_spec: OfficialSpec
) -> None:
    response = profiles.follow(celeb["username"])

    assert response.status_code == 401
    official_spec.check(response)


def test_unfollowing_requires_a_token(
    profiles: ProfilesClient, follower: ProfilesClient, celeb: Profile, official_spec: OfficialSpec
) -> None:
    follower.follow(celeb["username"]).raise_for_status()

    response = profiles.unfollow(celeb["username"])
    assert response.status_code == 401
    official_spec.check(response)

    assert_following(follower, celeb["username"], True, official_spec)


def test_following_rejects_invalid_token(
    intruder: ProfilesClient, follower: ProfilesClient, celeb: Profile, official_spec: OfficialSpec
) -> None:
    response = intruder.follow(celeb["username"])
    assert response.status_code == 401
    official_spec.check(response)

    assert_following(follower, celeb["username"], False, official_spec)


def test_unfollowing_rejects_invalid_token(
    intruder: ProfilesClient, follower: ProfilesClient, celeb: Profile, official_spec: OfficialSpec
) -> None:
    follower.follow(celeb["username"]).raise_for_status()

    response = intruder.unfollow(celeb["username"])
    assert response.status_code == 401
    official_spec.check(response)

    assert_following(follower, celeb["username"], True, official_spec)
