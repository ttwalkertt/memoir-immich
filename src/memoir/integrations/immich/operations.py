"""Generated from Immich v3.4.2 by scripts/generate_immich_contract.py."""

ASSET = ("GET", "assets/{id}")
PREVIEW = ("GET", "assets/{id}/thumbnail")
AUTH = ("POST", "auth/validateToken")
SEARCH = ("POST", "search/metadata")
VERSION = ("GET", "server/version")
