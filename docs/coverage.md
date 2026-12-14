# Coverage

What the tests check for each endpoint in the Official Spec, and how that compares with the RealWorld project's own [Hurl tests](https://github.com/realworld-apps/realworld/tree/main/specs/api/hurl).

## Endpoints

A dash means that the case doesn't exist. For example, anyone can read the tag list, and it takes no input. "Login" means that missing and invalid tokens are tested, and "ownership" that another user is refused.

| Endpoint                               | Success | Errors                               | Permissions                     |
| -------------------------------------- | ------- | ------------------------------------ | ------------------------------- |
| `POST /users`                          | Yes     | Blank, invalid and taken values      | -                               |
| `POST /users/login`                    | Yes     | Wrong, blank and missing credentials | -                               |
| `GET /user`                            | Yes     | -                                    | Login                           |
| `PUT /user`                            | Yes     | Blank, invalid and taken values      | Login                           |
| `GET /profiles/{username}`             | Yes     | Unknown profile                      | Optional login                  |
| `POST /profiles/{username}/follow`     | Yes     | Unknown profile, yourself            | Login                           |
| `DELETE /profiles/{username}/follow`   | Yes     | Unknown profile, yourself            | Login                           |
| `GET /articles`                        | Yes     | Invalid limit and offset             | Optional login                  |
| `GET /articles/feed`                   | Yes     | Invalid limit and offset             | Login                           |
| `POST /articles`                       | Yes     | Blank and invalid values             | Login                           |
| `GET /articles/{slug}`                 | Yes     | Unknown article                      | Optional login                  |
| `PUT /articles/{slug}`                 | Yes     | Unknown article, invalid values      | Login, ownership                |
| `DELETE /articles/{slug}`              | Yes     | Unknown article                      | Login, ownership                |
| `GET /articles/{slug}/comments`        | Yes     | Unknown article                      | Optional login                  |
| `POST /articles/{slug}/comments`       | Yes     | Unknown article, invalid text        | Login                           |
| `DELETE /articles/{slug}/comments/{id}`| Yes     | Unknown article and comment          | Login, ownership                |
| `POST /articles/{slug}/favorite`       | Yes     | Unknown article, repeated favorite   | Login                           |
| `DELETE /articles/{slug}/favorite`     | Yes     | Unknown article, no favorite         | Login                           |
| `GET /tags`                            | Yes     | -                                    | -                               |

`tests/test_malformed_requests.py` also covers problems that aren't tied to one resource, such as a body that isn't valid JSON.

## Differences from the Hurl tests

Every Hurl scenario has a matching test. These tests deliberately expect something different from the Hurl tests, because the Official Spec decides what is correct:

| The Hurl tests expect                                            | These tests                          | Why                                                                                                |
| ---------------------------------------------------------------- | ------------------------------------ | -------------------------------------------------------------------------------------------------- |
| An exact error message, such as `can't be blank`                 | Accept any wording                   | The spec shows messages only as examples                                                           |
| `token` or `credentials` as the key in a 401 response's `errors` | Accept any key                       | The spec shows `token` only as an example. For 403 and 404 it says what the key means, so there it is checked |
| 422 for a login with an empty field                              | Accept 401 or 422                    | [Agreed Behaviour](agreed-behaviours.md#users-and-authentication): the spec lists both              |
| Tags in the order they were sent                                 | Accept any order                     | [Agreed Behaviour](agreed-behaviours.md#articles): the spec doesn't mention an order                |
| No `body` in lists of articles                                   | Accept a `body`                      | The spec doesn't list the field there, but doesn't forbid extra fields                             |
| 401 without a token, even for an article that doesn't exist      | Use an article or profile that exists | The spec doesn't say which error comes first. An existing one also shows that nothing was changed  |

## Not covered

- **An article with an empty slug** ([#56](https://github.com/tenthousandrpm/automation-api-pytest/issues/56)). It only happens to the first such article on a Backend, and tests can't assume an empty database, so an expected failure wouldn't be reliable.
- **Endpoints outside the Official Spec**, such as admin and CSRF.
- **Expired tokens.** They can't be created through the API without waiting for one to expire.
