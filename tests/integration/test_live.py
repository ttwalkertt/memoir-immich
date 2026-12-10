import pytest

from memoir.config import Settings
from memoir.integrations.immich.client import connect


@pytest.mark.live
def test_approved_photograph():
    settings = Settings.load()
    if not settings.asset_ids:
        pytest.fail("Configure at least one approved photograph in IMMICH_ASSET_IDS.")
    with connect(settings) as photos:
        photo = photos.assets(1)[0]
        preview = photos.preview(photo.reference.asset_id)
        assert preview.reference == photo.reference
        assert preview.data
