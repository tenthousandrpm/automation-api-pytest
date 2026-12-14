# automation-api-pytest

[![Checks](https://github.com/tenthousandrpm/automation-api-pytest/actions/workflows/checks.yml/badge.svg?branch=main)](https://github.com/tenthousandrpm/automation-api-pytest/actions/workflows/checks.yml?query=branch%3Amain)

Black-box API tests in Python and pytest for a [RealWorld](https://github.com/realworld-apps/realworld) Backend. The tests talk to the Backend only over HTTP, and the RealWorld project's Official Spec decides what is correct.

## Getting started

You need Git, Make, [uv](https://docs.astral.sh/uv/) and Docker with Docker Compose.

```bash
git clone https://github.com/tenthousandrpm/automation-api-pytest.git
cd automation-api-pytest
make setup
make up
make smoke
```

Don't clone with `--recurse-submodules`: it also downloads the Backend's bundled frontends, which the tests don't need.

## Commands

| Command       | What it does                                                             |
| ------------- | ------------------------------------------------------------------------ |
| `make setup`  | Fetches the Backend and the Official Spec, and installs dependencies     |
| `make up`     | Starts the Backend and waits until it is ready                           |
| `make down`   | Stops the Backend and keeps its data                                     |
| `make reset`  | Deletes the Backend's data and starts it again                           |
| `make test`   | Runs every test                                                          |
| `make smoke`  | Runs only the smoke tests                                                |
| `make fuzz`   | Sends the Backend requests generated from the Official Spec              |
| `make report` | Creates a report of the last test run and opens it                       |
| `make lint`   | Checks lint rules, formatting and types                                  |
| `make format` | Fixes lint problems and formats the code                                 |

To run the tests for one resource, name its file: `uv run pytest tests/test_users.py`.

## Configuration

The defaults need no configuration. To change them, copy `.env.example` to `.env`, or set environment variables:

| Variable           | Default                                | What it sets                                           |
| ------------------ | -------------------------------------- | ------------------------------------------------------ |
| `BACKEND_PORT`     | `8001`                                 | The local port used by Docker Compose and the tests    |
| `BACKEND_BASE_URL` | `http://localhost:<BACKEND_PORT>/api`  | The API to test, if it isn't the local Backend         |

## How it fits together

| Layer               | Where                        | What it does                                                                          |
| ------------------- | ---------------------------- | ------------------------------------------------------------------------------------- |
| Tests               | `tests/`                     | Say what is done and what is expected, directly or by calling the Official Spec check |
| Resource clients    | `framework/clients/`         | Know the endpoints of one resource. They return the raw response and never judge it   |
| Shared HTTP client  | `framework/http_client.py`   | Adds the base URL and the login token, and records each request and response          |
| Official Spec check | `framework/official_spec.py` | Checks a response against the Official Spec, when a test asks it to                   |

Fixtures in `tests/conftest.py` connect the layers, and the functions in `framework/data.py` create test data with unique names. To act as a logged-in user, give a resource client `http.with_token(token)`.

Tests never clean up or assume an empty database. Use `make reset` to start clean.

## Checking a response against the Official Spec

Ask for the `official_spec` fixture and pass it the response:

```python
def test_tag_list_loads(tags: TagsClient, official_spec: OfficialSpec) -> None:
    response = tags.list()

    assert response.status_code == 200
    official_spec.check(response)
```

The check finds the endpoint in the Official Spec, then fails if the spec doesn't list the status code or if the body has the wrong shape. The message names the endpoint, each wrong field and the reason:

```text
GET http://localhost:8001/api/articles/my-article/comments returned a 200 response that doesn't match the Official Spec:
  $.comments[1].createdAt: 'nope' is not a 'date-time'
  $.comments[1].author.following: 'no' is not of type 'boolean'
```

`$` is the whole response body. Fields the spec doesn't mention are allowed. The check accepts any status code the spec lists for the endpoint, and it can't tell whether values are right, so also assert the status code and the values that matter.

## Backend Bugs

When a test exposes a Backend Bug, log it as an issue labelled [`backend-bug`](https://github.com/tenthousandrpm/automation-api-pytest/issues?q=label%3Abackend-bug) and mark the test with the issue number, using `backend_bug` from `framework/backend_bugs.py`:

```python
@backend_bug(23)
def test_update_rejects_no_fields(...) -> None:
```

The test is then expected to fail. Once the bug is fixed, the run fails until the mark is removed. For a single parametrized case, use `pytest.param(..., marks=backend_bug(23))`.

## Generated requests

`make fuzz` uses [Schemathesis](https://schemathesis.readthedocs.io/) to send the Backend unusual requests that it generates from the Official Spec, and checks each response against the spec. It registers a new user and logs in as them wherever the spec requires a login. A run takes about two minutes and leaves odd data behind, which `make reset` deletes.

Each failure is printed with the `curl` commands that reproduce it. The same output is in `fuzz-report/index.html`. The Backend's tokens expire after five minutes, so to use a command later, or from a CI run, log in and replace its token. Every run generates different requests and prints its seed at the end. To repeat a run, for example one from CI, start from an empty Backend and pass its seed:

```bash
make reset
make fuzz SEED=123
```

The run fails as long as it finds Backend Bugs. Compare the failures with the [logged Backend Bugs](https://github.com/tenthousandrpm/automation-api-pytest/issues?q=label%3Abackend-bug) and the [Agreed Behaviours](docs/agreed-behaviours.md), and log new Backend Bugs the same way. One kind can be a false alarm: "Created resource not found" also appears when an update gave the article a new slug, which is allowed.

Settings are in `schemathesis.toml`.

## Reports

After any test run, `make report` creates an [Allure](https://allurereport.org/) report of that run and opens it in your browser. Allure runs in Docker and is downloaded each time, so this needs an internet connection.

Open a test to see its result and every request and response in full, with headers and bodies. Requests made by fixtures, such as registering a user, are under the test's setup. An expected failure is shown as skipped, with a link to its Backend Bug.

Nothing is hidden, including passwords and tokens, because they belong to throwaway users. Don't use personal credentials in tests.

To open the report of a CI run:

1. Open the run from the [Checks workflow](https://github.com/tenthousandrpm/automation-api-pytest/actions/workflows/checks.yml) or from the pull request's checks. You need to be logged in to GitHub.
2. Under "Artifacts", download `allure-report`.
3. Unzip it and open `index.html` in your browser.

The report is there even when tests fail. GitHub deletes it after 90 days.

## Continuous integration

Every pull request and every push to `main` runs `make lint` and `make test` on GitHub Actions, against a fresh Backend. Each test run uploads [its report](#reports). If the tests fail, the Backend's logs are also in the "Show Backend logs" step of the run.

A separate job runs `make fuzz` and uploads its output as `fuzz-report`. It doesn't block pull requests: if it fails, the workflow still passes.

## Further reading

- [Glossary](GLOSSARY.md): what Backend, Official Spec, Agreed Behaviour and Backend Bug mean
- [Agreed Behaviours](docs/agreed-behaviours.md): what we expect where the Official Spec is silent or ambiguous
- [Decision records](docs/adr/): why the project is built this way
