"""Thin clients for two public fact APIs used by the proxy endpoints."""

from __future__ import annotations

import requests

CAT_FACTS_URL = "https://meowfacts.herokuapp.com/"
RANDOM_FACT_URL = "https://uselessfacts.jsph.pl/api/v2/facts/random"
TIMEOUT = 5


class UpstreamError(Exception):
    pass


def cat_facts(count: int) -> list[str]:
    try:
        resp = requests.get(CAT_FACTS_URL, params={"count": count}, timeout=TIMEOUT)
        resp.raise_for_status()
        return list(resp.json()["data"])
    except (requests.RequestException, ValueError, KeyError) as exc:
        raise UpstreamError(str(exc)) from exc


def random_fact() -> str:
    try:
        resp = requests.get(RANDOM_FACT_URL, params={"language": "en"}, timeout=TIMEOUT)
        resp.raise_for_status()
        return str(resp.json()["text"])
    except (requests.RequestException, ValueError, KeyError) as exc:
        raise UpstreamError(str(exc)) from exc
