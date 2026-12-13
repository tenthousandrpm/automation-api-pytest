import pytest

from framework.clients.tags import TagsClient
from framework.official_spec import OfficialSpec


@pytest.mark.smoke
def test_tag_list_loads(tags: TagsClient, official_spec: OfficialSpec) -> None:
    response = tags.list()

    assert response.status_code == 200
    official_spec.check(response)
