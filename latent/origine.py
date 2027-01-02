"""Un navigateur laisse n'importe quel site parler à localhost : on n'accepte que notre page."""

from collections.abc import Mapping
from urllib.parse import urlsplit


def notre_page(entetes: Mapping[str, str]) -> bool:
    return bool(entetes.get("host")) and urlsplit(entetes.get("origin", "")).netloc == entetes["host"]
