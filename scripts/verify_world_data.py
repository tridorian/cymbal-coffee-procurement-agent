#!/usr/bin/env python3
# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0
"""Verify cross-file data consistency against world/bible.json."""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def verify_all() -> dict[str, object]:
    from app.database import STORES_SEED

    bible_path = REPO_ROOT / "world" / "bible.json"
    bible = json.loads(bible_path.read_text(encoding="utf-8"))

    mtd_total = round(sum(float(s["month_to_date_spend_usd"]) for s in STORES_SEED), 2)
    budget_total = round(sum(float(s["monthly_budget_usd"]) for s in STORES_SEED), 2)
    expected_mtd = float(bible["financial_totals"]["mtd_spend_usd"])
    expected_budget = float(bible["financial_totals"]["monthly_budget_usd"])
    assert mtd_total == expected_mtd, (
        f"12-hub MTD spend mismatch: database={mtd_total}, bible={expected_mtd}"
    )
    assert budget_total == expected_budget, (
        f"12-hub budget mismatch: database={budget_total}, bible={expected_budget}"
    )

    managers = {s["store_manager"] for s in STORES_SEED}
    assert "Sarah Jenkins" not in managers, "Deprecated name 'Sarah Jenkins' still in STORES_SEED"
    assert "Charlie Brown" not in managers, "VP Finance Charlie Brown must not be a store_manager"
    assert len(STORES_SEED) == len(bible["hubs"]) == 12

    fixtures_path = REPO_ROOT / "app" / "static" / "fixtures" / "cymbal_flow_fixtures.json"
    fixtures_raw = fixtures_path.read_text(encoding="utf-8")
    assert "Sarah Jenkins" not in fixtures_raw, "Deprecated name 'Sarah Jenkins' still in flow fixtures"
    assert "$50,020 MTD" not in fixtures_raw, "Stale US-West-only $50,020 total still in flow fixtures"
    assert "$144,436" in fixtures_raw, "Reconciled 12-hub $144,436 MTD spend missing from flow fixtures"
    assert "$48,200" in fixtures_raw, "Act 3 dollar materiality ($48,200 AR) missing from flow fixtures"

    return {
        "hubs": len(STORES_SEED),
        "mtd_spend_usd": mtd_total,
        "monthly_budget_usd": budget_total,
        "org_roster": len(bible["org_roster"]),
    }


def main() -> int:
    summary = verify_all()
    print(f"[world] verified {summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
