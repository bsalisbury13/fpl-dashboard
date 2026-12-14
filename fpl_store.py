"""Shared helpers for the FPL dashboard: league config, season naming and the on-disk archive.

The archive mirrors FPL API responses, one JSON file per endpoint, under
    data/<season>/api/<endpoint>.json
so the app can read a finished season from disk exactly as it reads the live API.
"""
from __future__ import annotations

import json
from pathlib import Path

DATA_DIR = Path(__file__).parent / "data"

# Mini-leagues to show and to snapshot, per season. FPL issues new league ids every season.
SEASON_LEAGUES: dict[str, dict[str, int]] = {
    "2026-27": {
        "Josh William and the Children": 448792,
        "Cuzzie Boys": 214930,
    },
}

# Managers who can no longer access their account; hidden in the app.
EXCLUDED_MANAGERS = {"poojstar"}


def season_name(bootstrap: dict) -> str:
    """'2026-27' from the first gameweek's deadline."""
    year = int(bootstrap["events"][0]["deadline_time"][:4])
    return f"{year}-{(year + 1) % 100:02d}"


def endpoint_path(season: str, endpoint: str) -> Path:
    """Map an API endpoint such as 'leagues-classic/1/standings/?page_standings=2' to its archive file."""
    base, _, query = endpoint.partition("?")
    rel = base.strip("/")
    if query:
        rel += "__" + query.replace("=", "-").replace("&", "_")
    return DATA_DIR / season / "api" / f"{rel}.json"


def read_archived(season: str, endpoint: str) -> dict | list:
    path = endpoint_path(season, endpoint)
    if not path.exists():
        raise FileNotFoundError(f"{endpoint} was not archived for {season}")
    return json.loads(path.read_text(encoding="utf-8"))


def write_archived(season: str, endpoint: str, data: dict | list) -> Path:
    path = endpoint_path(season, endpoint)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return path


def archived_seasons() -> list[str]:
    if not DATA_DIR.exists():
        return []
    return sorted(p.name for p in DATA_DIR.iterdir() if (p / "api").is_dir())


def archived_leagues(season: str) -> dict[str, int]:
    """League name -> id for every league whose standings were archived in a season."""
    out = {}
    root = DATA_DIR / season / "api" / "leagues-classic"
    if not root.exists():
        return out
    for league_dir in root.iterdir():
        first = league_dir / "standings__page_standings-1.json"
        if first.exists():
            data = json.loads(first.read_text(encoding="utf-8"))
            out[data["league"]["name"]] = int(league_dir.name)
    return out
