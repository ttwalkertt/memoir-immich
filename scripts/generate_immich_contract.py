"""Generate the supported HTTP operations from the pinned upstream OpenAPI document."""

import hashlib
import json
import sys
from pathlib import Path

source = Path(sys.argv[1]).read_bytes()
if (
    hashlib.sha256(source).hexdigest()
    != "b5e0f4cfb68471edd5d57e2fc481cac1f4fb9e1e67124574f9c8f4e0e13d1be4"
):
    raise SystemExit("Unexpected OpenAPI digest")
spec = json.loads(source)
names = {
    "getServerVersion": "VERSION",
    "validateAccessToken": "AUTH",
    "getAssetInfo": "ASSET",
    "searchAssets": "SEARCH",
    "viewAsset": "PREVIEW",
}
lines = [
    '"""Generated from Immich v3.4.2 by scripts/generate_immich_contract.py."""',
    "",
]
for path, ops in spec["paths"].items():
    for method, op in ops.items():
        if name := names.get(op.get("operationId")):
            lines.append(f'{name} = ("{method.upper()}", "{path.lstrip("/")}")')
assert len(lines) == len(names) + 2
Path("src/memoir/integrations/immich/operations.py").write_text("\n".join(lines) + "\n")
