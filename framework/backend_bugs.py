from collections.abc import Iterable

import allure
import pytest

ISSUES_URL = "https://github.com/tenthousandrpm/automation-api-pytest/issues"


def backend_bug(issue: int) -> pytest.MarkDecorator:
    """Expect a test to fail because of a logged Backend Bug, and fail it once the bug is fixed."""
    return pytest.mark.xfail(raises=AssertionError, strict=True, reason=f"{ISSUES_URL}/{issue}")


def link_backend_bugs(items: Iterable[pytest.Item]) -> None:
    """Link each test marked with `backend_bug` to its issue in the Allure report."""
    for item in items:
        for mark in item.iter_markers("xfail"):
            url = mark.kwargs.get("reason", "")
            if url.startswith(ISSUES_URL):
                number = url.rpartition("/")[2]
                item.add_marker(allure.issue(url, name=f"Backend Bug #{number}"))  # type: ignore[no-untyped-call]
