"""Save this season's FPL mini-league data to data/<season>/api/ so it survives the season rollover.

Run it any time; it is safe to repeat. Per run it saves:
  - bootstrap-static and fixtures (player names, teams, gameweeks)
  - standings for every league in SEASON_LEAGUES (all pages)
  - for every manager in those leagues: entry, history (incl. chips), transfers,
    and picks for every gameweek so far
  - live player points for every gameweek so far ('explain' breakdown dropped to save space)

Finished gameweeks that are already saved are not fetched again.

    python snapshot.py
"""
from __future__ import annotations

import sys
import time

import requests

from fpl_store import SEASON_LEAGUES, endpoint_path, season_name, write_archived

BASE_URL = "https://fantasy.premierleague.com/api/"
SESSION = requests.Session()
SESSION.headers["User-Agent"] = "Mozilla/5.0"


def get(endpoint: str) -> dict | list:
    for attempt in range(4):
        r = SESSION.get(BASE_URL + endpoint, timeout=20)
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(2 ** attempt)
            continue
        r.raise_for_status()
        return r.json()
    r.raise_for_status()


def main() -> int:
    bootstrap = get("bootstrap-static/")
    season = season_name(bootstrap)
    events = bootstrap["events"]
    started = [e for e in events if e["finished"] or e["is_current"]]
    done = {e["id"] for e in events if e["finished"] and e["data_checked"]}
    leagues = SEASON_LEAGUES.get(season, {})
    if not leagues:
        print(f"No leagues configured for {season} in fpl_store.SEASON_LEAGUES")
        return 1

    write_archived(season, "bootstrap-static/", bootstrap)
    write_archived(season, "fixtures/", get("fixtures/"))

    def save(endpoint: str, refresh: bool = True) -> dict | list | None:
        """Fetch and archive; with refresh=False skip endpoints already on disk."""
        if not refresh and endpoint_path(season, endpoint).exists():
            return None
        data = get(endpoint)
        if endpoint.startswith("event/") and endpoint.endswith("/live/"):
            for el in data.get("elements", []):
                el.pop("explain", None)
        write_archived(season, endpoint, data)
        return data

    entries: dict[int, str] = {}
    for name, league_id in leagues.items():
        page = 1
        while True:
            data = save(f"leagues-classic/{league_id}/standings/?page_standings={page}")
            for r in data["standings"]["results"]:
                entries[r["entry"]] = r["player_name"]
            if not data["standings"]["has_next"]:
                break
            page += 1
        print(f"{name}: standings saved ({page} page(s))")

    for e in started:
        save(f"event/{e['id']}/live/", refresh=e["id"] not in done)

    for i, entry in enumerate(sorted(entries), 1):
        save(f"entry/{entry}/")
        save(f"entry/{entry}/history/")
        save(f"entry/{entry}/transfers/")
        for e in started:
            try:
                save(f"entry/{entry}/event/{e['id']}/picks/", refresh=e["id"] not in done)
            except requests.HTTPError as err:  # manager joined after this gameweek
                if err.response is None or err.response.status_code != 404:
                    raise
        print(f"  manager {i}/{len(entries)} saved")

    print(f"Snapshot for {season} complete: {len(leagues)} league(s), {len(entries)} manager(s), "
          f"gameweeks 1-{max((e['id'] for e in started), default=0)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
