import os
import pytest

from framework.clients.tags import TagsClient


@pytest.mark.smoke
def test_tag_list_loads(tags: TagsClient) -> None:
    response = tags.list()

    assert response.status_code == 418
    assert isinstance(response.json()["tags"], list)
