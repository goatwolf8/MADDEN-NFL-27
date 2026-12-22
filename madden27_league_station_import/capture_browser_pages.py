#!/usr/bin/env python3
"""Capture public League Station Madden 27 team tables with a normal browser.

This is a browser-assisted alternative for pages that return HTTP 403 to the
engine's requests-based downloader. It does not bypass logins, CAPTCHAs, or
access controls. It separates current-update rows from explicitly labeled
"last rated Week N" rows so historical entries are preserved, not mixed into
the current roster snapshot.

Install:
    python -m pip install playwright beautifulsoup4
    python -m playwright install chromium

Run from the repository root:
    python madden27_league_station_import/capture_browser_pages.py

Output:
    <outdir>/<TEAM>_current.csv
    <outdir>/<TEAM>_historical.csv
    <outdir>/capture_manifest.json

The current CSV files can be passed to madden27_spider_web_engine.py with
--source league_station_team_<TEAM>=<file>. Historical CSVs are retained
separately pending exact historical snapshot-date verification.
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from madden27_spider_web_engine import LEAGUE_STATION_TEAM_URLS


def _cell_text(cell: Any) -> str:
    return re.sub(r"\s+", " ", cell.get_text(" ", strip=True)).strip()


def _header_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", value.casefold())


def parse_team_page_html(html: str, team_short: str) -> dict[str, Any]:
    """Parse one team page and keep current and explicitly stale rows separate."""
    soup = BeautifulSoup(html, "html.parser")
    page_text = soup.get_text(" ", strip=True)

    count_match = re.search(r"(\d+)\s+players rated", page_text, re.IGNORECASE)
    if not count_match:
        raise ValueError(f"{team_short}: page did not expose an unambiguous 'players rated' count.")
    reported_count = int(count_match.group(1))

    snapshot_match = re.search(
        r"Updated after the (Week\s+\d+) ratings update,\s*([A-Za-z]+\s+\d{1,2},\s+\d{4})",
        page_text,
        re.IGNORECASE,
    )
    if not snapshot_match:
        raise ValueError(f"{team_short}: page did not expose a dated weekly ratings snapshot.")
    week = re.sub(r"[^a-z0-9]+", "_", snapshot_match.group(1).lower()).strip("_")
    snapshot_date = datetime.strptime(snapshot_match.group(2), "%b %d, %Y") if re.match(
        r"^[A-Za-z]{3}\b", snapshot_match.group(2)
    ) else datetime.strptime(snapshot_match.group(2), "%B %d, %Y")
    iteration = f"{week}_{snapshot_date:%Y_%m_%d}"

    selected_table = None
    headers: list[str] = []
    for table in soup.find_all("table"):
        header_row = table.find("tr")
        if header_row is None:
            continue
        candidate = [_cell_text(cell) for cell in header_row.find_all(["th", "td"], recursive=False)]
        normalized = {_header_key(item) for item in candidate}
        if {"player", "pos"}.issubset(normalized) and any(
            key.startswith("ovr") for key in normalized
        ):
            selected_table = table
            headers = candidate
            break
    if selected_table is None or not headers:
        raise ValueError(f"{team_short}: no player/position/OVR table found.")

    current_rows: list[dict[str, Any]] = []
    historical_rows: list[dict[str, Any]] = []
    for row in selected_table.find_all("tr")[1:]:
        cells = row.find_all(["td", "th"], recursive=False)
        if not cells:
            continue
        values = [_cell_text(cell) for cell in cells]
        if len(values) != len(headers):
            continue

        player_cell = cells[0]
        anchor = player_cell.find("a", href=True)
        player_name = _cell_text(anchor) if anchor else values[0]
        if not player_name:
            continue
        player_id = ""
        if anchor:
            id_match = re.search(r"/players/(\d+)(?:/|$)", anchor.get("href", ""))
            if id_match:
                player_id = id_match.group(1)

        stale_match = re.search(r"\\blast rated\\s+(Week\\s+\\d+)\\b", values[0], re.IGNORECASE)
        record = dict(zip(headers, values))
        record["Player"] = player_name
        record["Player ID"] = player_id
        record["team_short"] = team_short
        record["season"] = 2026
        record["source_reported_player_count"] = reported_count
        record["source_page_iteration"] = iteration
        if stale_match:
            # A carried-forward rating remains part of the current roster snapshot.
            record["last_rated_week"] = stale_match.group(1)
            record["source_rating_status"] = "carried_forward"
            historical_rows.append(dict(record))
        else:
            record["source_rating_status"] = "updated_this_week"

        # Keep every rated player from the page in this weekly snapshot.
        snapshot_record = dict(record)
        snapshot_record["iteration"] = iteration
        current_rows.append(snapshot_record)

    if len(current_rows) != reported_count:
        raise ValueError(
            f"{team_short}: parsed {len(current_rows)} snapshot rows but page reports "
            f"{reported_count}; carried-forward rows preserved separately ({len(historical_rows)})."
        )
    if not current_rows:
        raise ValueError(f"{team_short}: no rated player rows were captured.")

    return {
        "team_short": team_short,
        "url": LEAGUE_STATION_TEAM_URLS[team_short],
        "iteration": iteration,
        "reported_current_count": reported_count,
        "current_rows": current_rows,
        "historical_rows": historical_rows,
    }


def _write_rows(path: Path, rows: list[dict[str, Any]], fallback_fields: list[str]) -> None:
    fields = list(fallback_fields)
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


async def capture(args: argparse.Namespace) -> dict[str, Any]:
    try:
        from playwright.async_api import async_playwright
    except ImportError as exc:
        raise RuntimeError(
            "Playwright is required. Install with: python -m pip install playwright "
            "and python -m playwright install chromium"
        ) from exc

    selected = {key: value for key, value in LEAGUE_STATION_TEAM_URLS.items()
                if not args.team or key in set(args.team)}
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, Any] = {
        "source": "League Station public Madden 27 team pages",
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "capture_method": "Playwright Chromium; ordinary public page navigation",
        "current_iteration": None,
        "teams_captured": {},
        "current_player_rows": 0,
        "historical_rows_preserved_separately": 0,
        "failures": {},
    }

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=not args.headed)
        page = await browser.new_page()
        for index, (team, url) in enumerate(selected.items()):
            try:
                response = await page.goto(url, wait_until="domcontentloaded", timeout=60000)
                if response is None or response.status != 200:
                    status = response.status if response is not None else "no response"
                    raise RuntimeError(f"public page navigation returned {status}")
                await page.wait_for_selector("table", timeout=30000)
                await page.wait_for_timeout(500)
                parsed = parse_team_page_html(await page.content(), team)
                if manifest["current_iteration"] is None:
                    manifest["current_iteration"] = parsed["iteration"]
                elif manifest["current_iteration"] != parsed["iteration"]:
                    raise ValueError(
                        f"snapshot mismatch: {parsed['iteration']} != {manifest['current_iteration']}"
                    )

                current_path = outdir / f"{team}_current.csv"
                historical_path = outdir / f"{team}_historical.csv"
                fallback_fields = ["Player", "Pos", "OVR (Overall)", "Player ID",
                                   "team_short", "season", "iteration",
                                   "source_reported_player_count", "source_page_iteration"]
                _write_rows(current_path, parsed["current_rows"], fallback_fields)
                _write_rows(historical_path, parsed["historical_rows"],
                            fallback_fields + ["last_rated_week"])

                current_count = len(parsed["current_rows"])
                historical_count = len(parsed["historical_rows"])
                manifest["teams_captured"][team] = {
                    "url": url,
                    "iteration": parsed["iteration"],
                    "reported_current_count": parsed["reported_current_count"],
                    "captured_current_count": current_count,
                    "historical_rows_preserved": historical_count,
                    "current_csv": current_path.name,
                    "historical_csv": historical_path.name,
                    "player_ids_present": sum(bool(row.get("Player ID")) for row in parsed["current_rows"]),
                }
                manifest["current_player_rows"] += current_count
                manifest["historical_rows_preserved_separately"] += historical_count
            except Exception as exc:
                manifest["failures"][team] = f"{type(exc).__name__}: {exc}"
            if index < len(selected) - 1:
                await page.wait_for_timeout(1200)
        await browser.close()

    manifest_path = outdir / "capture_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outdir", default="madden27_league_station_import/browser_capture")
    parser.add_argument("--team", action="append", choices=sorted(LEAGUE_STATION_TEAM_URLS),
                        help="Capture only this team; repeat to select multiple teams.")
    parser.add_argument("--headed", action="store_true",
                        help="Show the browser window instead of running headless.")
    args = parser.parse_args()
    result = asyncio.run(capture(args))
    print(json.dumps(result, indent=2))
    return 0 if not result["failures"] and len(result["teams_captured"]) == len(
        args.team or LEAGUE_STATION_TEAM_URLS
    ) else 1


if __name__ == "__main__":
    raise SystemExit(main())
