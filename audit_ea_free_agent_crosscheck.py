#!/usr/bin/env python3
"""Cross-check EA base rows with Player Ratings Pro's explicit launch free-agent list.

Classification is authorized only by a one-to-one match on normalized player
name, listed position, and launch OVR. The resulting classified CSV is a
separate derived input; the original EA source export is never overwritten.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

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
    text = re.sub(r"(?<=[a-z0-9])\.(?=[a-z0-9])", "", text)
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _int_or_none(value: object) -> int | None:
    text = str(value or "").strip().replace(",", "")
    if not text or text in {"–", "—", "-", "nan", "None"}:
        return None
    try:
        return int(float(text))
    except (TypeError, ValueError):
        return None


def parse_free_agent_page(html: str) -> tuple[int, list[dict[str, Any]]]:
    soup = BeautifulSoup(html, "html.parser")
    page_text = soup.get_text(" ", strip=True)
    match = re.search(r"(\d[\d,]*)\s+players listed as free agents at launch", page_text, re.IGNORECASE)
    if not match:
        raise ValueError("Player Ratings Pro page did not expose its launch free-agent total.")
    expected_count = int(match.group(1).replace(",", ""))

    records: list[dict[str, Any]] = []
    for table in soup.find_all("table"):
        header_row = table.find("tr")
        if not header_row:
            continue
        headers = [cell.get_text(" ", strip=True).casefold() for cell in header_row.find_all(["th", "td"], recursive=False)]
        required = {"player", "ovr", "pos"}
        if not required.issubset(set(headers)):
            continue
        indexes = {key: headers.index(key) for key in required}
        optional = {key: headers.index(key) for key in ("wk 12", "last team", "#") if key in headers}
        for row in table.find_all("tr")[1:]:
            cells = row.find_all(["td", "th"], recursive=False)
            if len(cells) <= max(indexes.values()):
                continue
            name = cells[indexes["player"]].get_text(" ", strip=True)
            overall = _int_or_none(cells[indexes["ovr"]].get_text(" ", strip=True))
            position = cells[indexes["pos"]].get_text(" ", strip=True).upper()
            if not name or overall is None or not position:
                continue
            record: dict[str, Any] = {
                "full_name": name,
                "overall": overall,
                "position": position,
            }
            for key, index in optional.items():
                if len(cells) > index:
                    value = cells[index].get_text(" ", strip=True)
                    record[{"wk 12": "week12_overall", "last team": "last_team", "#": "source_rank"}[key]] = _int_or_none(value) if key == "wk 12" or key == "#" else value
            records.append(record)
        break
    if not records:
        raise ValueError("Player Ratings Pro free-agent table did not expose player, OVR, and position rows.")
    return expected_count, records


def _identity_key(name: object, position: object, overall: object) -> tuple[str, str, int | None]:
    try:
        rating = int(float(overall)) if pd.notna(overall) and str(overall).strip() else None
    except (TypeError, ValueError):
        rating = None
    return normalize_player_name(name), str(position or "").strip().upper(), rating


def compare_ea_teamless_rows(ea_csv: Path, free_agent_records: list[dict[str, Any]], expected_count: int) -> dict[str, Any]:
    frame = pd.read_csv(ea_csv, low_memory=False)
    required = {"full_name", "team_short", "player_id", "position", "overall"}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"EA base CSV is missing required columns: {sorted(missing)}")
    team_short = frame["team_short"].astype("string").fillna("").str.strip()
    teamless = frame[team_short.eq("")].copy()

    ea_keys = [_identity_key(r.full_name, r.position, r.overall) for r in teamless.itertuples(index=False)]
    source_keys = [_identity_key(r.get("full_name"), r.get("position"), r.get("overall")) for r in free_agent_records]
    ea_counts = Counter(ea_keys)
    source_counts = Counter(source_keys)
    matched = sum((ea_counts & source_counts).values())
    unmatched_ea = sorted((ea_counts - source_counts).elements())
    unmatched_source = sorted((source_counts - ea_counts).elements())
    ea_name_counts = Counter(key[0] for key in ea_keys if key[0])
    source_name_counts = Counter(key[0] for key in source_keys if key[0])
    ea_duplicate_names = sum(count - 1 for count in ea_name_counts.values() if count > 1)
    source_duplicate_names = sum(count - 1 for count in source_name_counts.values() if count > 1)
    ea_duplicate_identity_keys = sum(count - 1 for count in ea_counts.values() if count > 1)
    source_duplicate_identity_keys = sum(count - 1 for count in source_counts.values() if count > 1)
    invalid_ea_keys = sum(1 for name, pos, ovr in ea_keys if not name or not pos or ovr is None)
    invalid_source_keys = sum(1 for name, pos, ovr in source_keys if not name or not pos or ovr is None)

    exact = (
        expected_count == len(free_agent_records)
        and expected_count == len(teamless)
        and matched == expected_count
        and not unmatched_ea
        and not unmatched_source
        and not ea_duplicate_identity_keys
        and not source_duplicate_identity_keys
        and not invalid_ea_keys
        and not invalid_source_keys
    )
    return {
        "source_url": SOURCE_URL,
        "source_type": "third_party_explicit_free_agent_classification_crosscheck",
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "source_reported_free_agent_count": expected_count,
        "source_parsed_free_agent_count": len(free_agent_records),
        "source_unique_normalized_names": len(source_name_counts),
        "ea_base_row_count": int(len(frame)),
        "ea_base_teamless_row_count": int(len(teamless)),
        "ea_base_teamless_unique_names": len(ea_name_counts),
        "identity_key_fields": ["normalized_full_name", "position", "overall"],
        "matched_identity_count": int(matched),
        "unmatched_ea_teamless_count": len(unmatched_ea),
        "unmatched_source_free_agent_count": len(unmatched_source),
        "ea_duplicate_normalized_names": int(ea_duplicate_names),
        "source_duplicate_normalized_names": int(source_duplicate_names),
        "ea_duplicate_identity_keys": int(ea_duplicate_identity_keys),
        "source_duplicate_identity_keys": int(source_duplicate_identity_keys),
        "ea_invalid_identity_keys": int(invalid_ea_keys),
        "source_invalid_identity_keys": int(invalid_source_keys),
        "unmatched_ea_teamless_sample": ["|".join(map(str, key)) for key in unmatched_ea[:25]],
        "unmatched_source_free_agent_sample": ["|".join(map(str, key)) for key in unmatched_source[:25]],
        "exact_one_to_one_match": bool(exact),
        "classification_authorized": bool(exact),
        "warning": (
            "Duplicate player names are disambiguated only by the matching position and launch OVR. "
            "Free-agent classification is authorized only when all records match one-to-one with no duplicate composite identities."
        ),
    }


def write_classified_ea_csv(ea_csv: Path, out_path: Path, report: dict[str, Any]) -> None:
    if report.get("classification_authorized") is not True:
        raise RuntimeError("Free-agent classification is not authorized; classified EA input was not written.")
    frame = pd.read_csv(ea_csv, low_memory=False)
    team_short = frame["team_short"].astype("string").fillna("").str.strip()
    teamless = team_short.eq("")
    if int(teamless.sum()) != int(report["ea_base_teamless_row_count"]):
        raise RuntimeError("EA teamless row count changed after the identity audit; refusing classification.")
    frame["is_free_agent"] = 0
    frame.loc[teamless, "is_free_agent"] = 1
    frame["source_is_free_agent"] = False
    frame.loc[teamless, "source_is_free_agent"] = True
    frame["free_agent_classification_source"] = "Player Ratings Pro launch list; exact name+position+OVR one-to-one match"
    frame.to_csv(out_path, index=False)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ea-base-csv", required=True, type=Path)
    parser.add_argument("--outdir", type=Path, default=Path("madden27_ea_base_import"))
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--source-records-csv", type=Path, help="Reuse a previously captured explicit free-agent source list.")
    parser.add_argument("--source-audit-json", type=Path, help="Audit JSON proving the reused source list was previously validated.")
    args = parser.parse_args()
    args.outdir.mkdir(parents=True, exist_ok=True)

    if bool(args.source_records_csv) != bool(args.source_audit_json):
        raise ValueError("--source-records-csv and --source-audit-json must be supplied together.")
    if args.source_records_csv and args.source_audit_json:
        source_evidence = json.loads(args.source_audit_json.read_text(encoding="utf-8"))
        if source_evidence.get("classification_authorized") is not True or source_evidence.get("exact_one_to_one_match") is not True:
            raise RuntimeError("Stored free-agent source evidence is not previously authorized; refusing reuse.")
        records = pd.read_csv(args.source_records_csv, low_memory=False).to_dict("records")
        expected_count = int(source_evidence.get("source_reported_free_agent_count") or 0)
        report = compare_ea_teamless_rows(args.ea_base_csv, records, expected_count)
        report["source_evidence_reused"] = True
        report["source_currently_refetched"] = False
        report["source_evidence_retrieved_at"] = source_evidence.get("retrieved_at")
        report["source_evidence_records_sha256"] = hashlib.sha256(args.source_records_csv.read_bytes()).hexdigest()
        report["source_evidence_audit_sha256"] = hashlib.sha256(args.source_audit_json.read_bytes()).hexdigest()
        report["source_evidence_note"] = (
            "The explicit Player Ratings Pro launch free-agent list was captured previously and reused because "
            "the source timed out during this run. The current EA base rows were independently re-matched "
            "one-to-one against all stored source identities; no classification is carried forward unless the "
            "current comparison passes exactly."
        )
    else:
        response = requests.get(SOURCE_URL, headers=HEADERS, timeout=args.timeout)
        response.raise_for_status()
        expected_count, records = parse_free_agent_page(response.text)
        report = compare_ea_teamless_rows(args.ea_base_csv, records, expected_count)
        report["source_evidence_reused"] = False
        report["source_currently_refetched"] = True
        report["source_evidence_retrieved_at"] = report.get("retrieved_at")
    report_path = args.outdir / "ea_free_agent_crosscheck.json"
    records_path = args.outdir / "ea_free_agent_crosscheck_records.csv"
    classified_path = args.outdir / "ea_base_classified.csv"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    pd.DataFrame(records).to_csv(records_path, index=False)
    if report["classification_authorized"]:
        write_classified_ea_csv(args.ea_base_csv, classified_path, report)
        report["classified_ea_csv"] = str(classified_path)
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["classification_authorized"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
