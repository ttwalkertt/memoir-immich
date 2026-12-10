import pytest
from pydantic import ValidationError

from memoir.config import Settings
from memoir.integrations.immich.client import ImmichError, connect


@pytest.mark.live
def test_discover_and_retrieve_photograph():
    try:
        settings = Settings.load()
    except ValidationError:
        pytest.fail("Invalid live Immich configuration.", pytrace=False)
    try:
        with connect(settings) as photos:
            found = photos.assets(1)
            if not found:
                pytest.fail(
                    "No eligible still photograph was found by Immich discovery.",
                    pytrace=False,
                )
            ref = found[0].reference
            # preview verifies the selected asset's metadata before reading image bytes.
            preview = photos.preview(ref.asset_id)
            if preview.reference != ref or not preview.data:
                pytest.fail("Preview qualification failed.", pytrace=False)
    except ImmichError as exc:
        pytest.fail(str(exc), pytrace=False)
