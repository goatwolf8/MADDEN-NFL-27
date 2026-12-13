#!/usr/bin/env python3
"""Cross-check EA base rows with Player Ratings Pro's explicit launch free-agent list.

This is a third-party classification cross-check, not an EA ratings source. It only
confirms free-agent status when the complete player-name multiset matches exactly.
"""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

SOURCE_URL = "https://www.playerratingspro.com/madden/2027/free-agents/"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; Madden27SourceAudit/1.0)",
    "Accept": "text/html,application/xhtml+xml",
}


def normalize_player_name(value: object) -> str:
    text = unicodedata.normalize("NFKC", str(value or "")).casefold()
    text = text.replace("’", "'").replace("‘", "'")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"(?<=[a-z0-9])\\.(?=[a-z0-9])", "", text)
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def parse_free_agent_page(html: str) -> tuple[int, list[str]]:
    soup = BeautifulSoup(html, "html.parser")
    page_text = soup.get_text(" ", strip=True)
    match = re.search(r"(\d[\d,]*)\s+players listed as free agents at launch", page_text, re.IGNORECASE)
    if not match:
        raise ValueError("Player Ratings Pro page did not expose its launch free-agent total.")
    expected_count = int(match.group(1).replace(",", ""))

    names: list[str] = []
    for table in soup.find_all("table"):
        headers = [cell.get_text(" ", strip=True).casefold() for cell in table.find_all("th")]
        if "player" not in headers:
            continue
        player_index = headers.index("player")
        for row in table.find_all("tr"):
            cells = row.find_all(["td", "th"], recursive=False)
            if len(cells) <= player_index:
                continue
            name = cells[player_index].get_text(" ", strip=True)
            if name and name.casefold() != "player":
                names.append(name)
        break
    if not names:
        raise ValueError("Player Ratings Pro free-agent table did not expose player names.")
    return expected_count, names


def compare_ea_teamless_rows(ea_csv: Path, free_agent_names: list[str], expected_count: int) -> dict:
    frame = pd.read_csv(ea_csv, low_memory=False)
    required = {"full_name", "team_short", "player_id"}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"EA base CSV is missing required columns: {sorted(missing)}")
    team_short = frame["team_short"].astype("string").fillna("").str.strip()
    teamless = frame[team_short.eq("")]
    ea_names = teamless["full_name"].fillna("").astype(str).tolist()
    ea_keys = [normalize_player_name(name) for name in ea_names]
    source_keys = [normalize_player_name(name) for name in free_agent_names]
    ea_counts = Counter(key for key in ea_keys if key)
    source_counts = Counter(key for key in source_keys if key)
    matched = sum((ea_counts & source_counts).values())
    unmatched_ea = sorted((ea_counts - source_counts).elements())
    unmatched_source = sorted((source_counts - ea_counts).elements())
    ea_duplicate_names = sum(count - 1 for count in ea_counts.values() if count > 1)
    source_duplicate_names = sum(count - 1 for count in source_counts.values() if count > 1)
    exact = (
        expected_count == len(free_agent_names)
        and expected_count == len(teamless)
        and len(ea_names) == len(teamless)
        and len(ea_counts) == expected_count
        and len(source_counts) == expected_count
        and matched == expected_count
        and not unmatched_ea
        and not unmatched_source
        and ea_duplicate_names == 0
        and source_duplicate_names == 0
    )
    return {
        "source_url": SOURCE_URL,
        "source_type": "third_party_explicit_free_agent_classification_crosscheck",
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "source_reported_free_agent_count": expected_count,
        "source_parsed_free_agent_count": len(free_agent_names),
        "source_unique_normalized_names": len(source_counts),
        "ea_base_row_count": int(len(frame)),
        "ea_base_teamless_row_count": int(len(teamless)),
        "ea_base_teamless_unique_names": len(ea_counts),
        "matched_name_count": int(matched),
        "unmatched_ea_teamless_count": len(unmatched_ea),
        "unmatched_source_free_agent_count": len(unmatched_source),
        "ea_duplicate_normalized_names": int(ea_duplicate_names),
        "source_duplicate_normalized_names": int(source_duplicate_names),
        "unmatched_ea_teamless_sample": unmatched_ea[:25],
        "unmatched_source_free_agent_sample": unmatched_source[:25],
        "exact_one_to_one_match": bool(exact),
        "classification_authorized": bool(exact),
        "warning": (
            "A count match alone is not sufficient. Free-agent classification is authorized only "
            "when all 1,240 names reconcile one-to-one with no duplicates or unmatched records."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ea-base-csv", required=True, type=Path)
    parser.add_argument("--outdir", type=Path, default=Path("madden27_ea_base_import"))
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args()
    args.outdir.mkdir(parents=True, exist_ok=True)

    response = requests.get(SOURCE_URL, headers=HEADERS, timeout=args.timeout)
    response.raise_for_status()
    expected_count, names = parse_free_agent_page(response.text)
    report = compare_ea_teamless_rows(args.ea_base_csv, names, expected_count)
    report_path = args.outdir / "ea_free_agent_crosscheck.json"
    names_path = args.outdir / "ea_free_agent_crosscheck_names.csv"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    pd.DataFrame({"full_name": names}).to_csv(names_path, index=False)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
