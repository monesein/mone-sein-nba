"""Thin client for ESPN's free public JSON endpoints, with a disk cache for data that never changes."""
from __future__ import annotations

import json
import time
from pathlib import Path

import requests

from .config import CACHE_DIR

SITE = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba"
CORE = "https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba"

_session = requests.Session()
_session.headers.update({"User-Agent": "nba-predictor/1.0 (personal project)"})


def get_json(url: str, params: dict | None = None, retries: int = 4, timeout: int = 30) -> dict:
    last: Exception | None = None
    for attempt in range(retries):
        try:
            r = _session.get(url, params=params, timeout=timeout)
            if r.status_code == 404:
                return {}
            r.raise_for_status()
            return r.json()
        except Exception as ex:  # network blips / rate limits
            last = ex
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"GET failed: {url} {params}: {last}")


def cached_json(key: str, url: str, params: dict | None = None) -> dict:
    """Fetch once and keep forever (only use for finished games)."""
    path = Path(CACHE_DIR) / f"{key}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    data = get_json(url, params)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return data
