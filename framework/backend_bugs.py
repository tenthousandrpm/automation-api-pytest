import pytest

ISSUES_URL = "https://github.com/tenthousandrpm/automation-api-pytest/issues"


def backend_bug(issue: int) -> pytest.MarkDecorator:
    """Expect a test to fail because of a logged Backend Bug, and fail it once the bug is fixed."""
    return pytest.mark.xfail(raises=AssertionError, strict=True, reason=f"{ISSUES_URL}/{issue}")
