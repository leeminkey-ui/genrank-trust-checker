#!/usr/bin/env python3
"""Snapshot integrity checks for AI 추천 신뢰도 검증기.

Run after scripts/fetch_data.py:
    python3 scripts/verify_data.py

Exits 0 when the snapshot is complete and consistent; non-zero otherwise.
Also confirms no GenRank API key material is present in any project file.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

KEY_PATTERN = re.compile(r"grk_[A-Za-z0-9_-]{12,}")

ROOT = Path(__file__).resolve().parent.parent
SNAP = ROOT / "data" / "genrank_snapshot.json"
EXPECTED_CATEGORIES = 26


def fail(msg: str) -> None:
    print(f"✗ {msg}")
    sys.exit(1)


def main() -> None:
    if not SNAP.exists():
        fail(f"{SNAP} not found — run scripts/fetch_data.py first")

    raw = SNAP.read_text(encoding="utf-8")
    if KEY_PATTERN.search(raw):
        fail("snapshot contains what looks like an API key (grk_…) — refusing to continue")

    s = json.loads(raw)
    meta = s.get("meta", {})
    for k in ("week_start", "methodology_version", "generated_at", "categories_included"):
        if not meta.get(k):
            fail(f"meta.{k} is missing")

    if meta["categories_included"] != EXPECTED_CATEGORIES:
        fail(f"expected {EXPECTED_CATEGORIES} categories, found {meta['categories_included']}")
    if len(s.get("models", [])) != 6:
        fail("expected 6 AI surfaces in models")
    if len(s.get("category_index", [])) < 500:
        fail("category_index looks incomplete")
    if not s.get("index_sources", {}).get("domains"):
        fail("index_sources missing")

    problems: list[str] = []
    for key, c in s["categories"].items():
        if len(c.get("rankings", [])) < 10:
            problems.append(f"{key}: rankings < 10")
        if len(c.get("matrix", [])) != 12:
            problems.append(f"{key}: matrix rows != 12")
        if len(c.get("surfaces", [])) != 6:
            problems.append(f"{key}: surfaces != 6")
        for row in c.get("matrix", []):
            if len(row["cells"]) != 6:
                problems.append(f"{key}/{row['slug']}: cells != 6")
            if row["slug"] not in c["history"]["ranks"]:
                problems.append(f"{key}/{row['slug']}: missing history series")
        cit = c.get("citations") or {}
        if len(cit.get("domains", [])) < 5:
            problems.append(f"{key}: citations domains < 5")
        h = c.get("history") or {}
        if len(h.get("weeks", [])) != 4:
            problems.append(f"{key}: history weeks != 4")
        sp = c.get("spotlight")
        if not sp or len(sp.get("responses", [])) != 6:
            problems.append(f"{key}: spotlight responses != 6")
        elif not any((r.get("excerpt") or "").strip() for r in sp["responses"]):
            problems.append(f"{key}: spotlight has no answer text")
        if len(c.get("brands", {})) != 3:
            problems.append(f"{key}: expected 3 brand overviews")
        for slug, b in c.get("brands", {}).items():
            if not b.get("sources"):
                problems.append(f"{key}/{slug}: brand overview has no sources")
        if not c.get("questions"):
            problems.append(f"{key}: no questions")

    if problems:
        print("✗ snapshot problems:")
        for p in problems:
            print("  -", p)
        sys.exit(1)

    # secrets hygiene across project text files
    offenders = []
    for p in ROOT.rglob("*"):
        if not p.is_file() or ".cache" in p.parts:
            continue
        if p.suffix.lower() in {".png", ".jpg", ".webp", ".ico", ".woff", ".woff2"}:
            continue
        try:
            txt = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:  # noqa: BLE001
            continue
        if KEY_PATTERN.search(txt) and p.name != "verify_data.py":
            offenders.append(str(p.relative_to(ROOT)))
    if offenders:
        fail(f"files containing 'grk_' key material: {offenders}")

    total_domains = sum(len(c["citations"]["domains"]) for c in s["categories"].values())
    total_q = sum(len(c["questions"]) for c in s["categories"].values())
    total_brand = sum(len(c["brands"]) for c in s["categories"].values())
    print("✓ snapshot OK")
    print(f"  · categories: {len(s['categories'])} (of {meta.get('categories_total')} in category_index)")
    print(f"  · rankings rows: {sum(len(c['rankings']) for c in s['categories'].values())}")
    print(f"  · citation domains: {total_domains}, questions: {total_q}, brand overviews: {total_brand}")
    print(f"  · week {meta['week_start']} · methodology v{meta['methodology_version']} · generated {meta['generated_at']}")
    print(f"  · file size: {SNAP.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
