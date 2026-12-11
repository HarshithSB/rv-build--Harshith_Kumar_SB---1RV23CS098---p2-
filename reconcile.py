"""COD cash reconciliation engine for P2."""

from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path
from typing import Any


BASE_DIR = Path(__file__).resolve().parent


def parse_amount(raw: str | int | float) -> int:
    """Parse an integer amount, stripping commas and surrounding whitespace."""
    cleaned = str(raw).replace(",", "").strip()
    return int(float(cleaned))


def load_expected(path: Path) -> list[dict[str, Any]]:
    """Load expected COD records from CSV."""
    rows: list[dict[str, Any]] = []
    with path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rows.append(
                {
                    "shipment_id": row["shipment_id"].strip(),
                    "rider_id": row["rider_id"].strip(),
                    "expected_amount": parse_amount(row["expected_amount"]),
                }
            )
    return rows


def load_collections(path: Path) -> list[dict[str, Any]]:
    """Load rider collection records from CSV."""
    rows: list[dict[str, Any]] = []
    with path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rows.append(
                {
                    "rider_id": row["rider_id"].strip(),
                    "shipment_id": row["shipment_id"].strip(),
                    "amount": parse_amount(row["amount"]),
                    "mode": row["mode"].strip(),
                    "collected_at": row["collected_at"].strip(),
                }
            )
    return rows


def reconcile(
    expected_path: Path | None = None,
    collections_path: Path | None = None,
) -> dict[str, Any]:
    """Reconcile expected COD amounts against rider collections per rider."""
    exp_file = expected_path or (BASE_DIR / "p2_expected_cod.csv")
    col_file = collections_path or (BASE_DIR / "p2_collections.csv")

    expected_rows = load_expected(exp_file)
    collection_rows = load_collections(col_file)

    expected_by_shipment: dict[str, dict[str, Any]] = {
        r["shipment_id"]: r for r in expected_rows
    }
    expected_by_rider: dict[str, dict[str, int]] = defaultdict(dict)
    for r in expected_rows:
        expected_by_rider[r["rider_id"]][r["shipment_id"]] = r["expected_amount"]

    # Track exact duplicates and negative entries separately per (rider_id, shipment_id).
    seen_exact: set[tuple[str, str, int, str, str]] = set()
    duplicate_logs: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    negative_logs: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    valid_collections: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    collectors_by_shipment: dict[str, list[str]] = defaultdict(list)

    for row in collection_rows:
        key = (row["rider_id"], row["shipment_id"])
        exact_sig = (
            row["rider_id"],
            row["shipment_id"],
            row["amount"],
            row["mode"],
            row["collected_at"],
        )
        if exact_sig in seen_exact:
            duplicate_logs[key].append(row)
            continue
        seen_exact.add(exact_sig)

        if row["amount"] < 0:
            negative_logs[key].append(row)
            continue

        valid_collections[key].append(row)
        if row["rider_id"] not in collectors_by_shipment[row["shipment_id"]]:
            collectors_by_shipment[row["shipment_id"]].append(row["rider_id"])

    all_riders = sorted(
        set(expected_by_rider.keys())
        | {r for r, _ in valid_collections.keys()}
        | {r for r, _ in negative_logs.keys()}
    )

    rider_reports: list[dict[str, Any]] = []
    for rider_id in all_riders:
        rider_expected = expected_by_rider.get(rider_id, {})
        rider_shipments = sorted(
            set(rider_expected.keys())
            | {s for r, s in valid_collections.keys() if r == rider_id}
            | {s for r, s in negative_logs.keys() if r == rider_id}
        )

        total_expected = sum(rider_expected.values())
        total_collected = sum(
            c["amount"]
            for (r, _), cols in valid_collections.items()
            if r == rider_id
            for c in cols
        )
        difference = total_collected - total_expected

        mismatches: list[dict[str, Any]] = []
        for shipment_id in rider_shipments:
            key = (rider_id, shipment_id)
            exp_amt = rider_expected.get(shipment_id)
            cols = valid_collections.get(key, [])
            neg_cols = negative_logs.get(key, [])
            dup_cols = duplicate_logs.get(key, [])
            col_amt = sum(c["amount"] for c in cols)

            if exp_amt is not None and not cols and not neg_cols:
                if exp_amt == 0:
                    continue  # Prepaid shipment (expected 0, collected 0)
                other_riders = [
                    r for r in collectors_by_shipment.get(shipment_id, []) if r != rider_id
                ]
                if other_riders:
                    reason = (
                        f"Missing collection (expected {exp_amt} on {rider_id}, "
                        f"collected by {', '.join(other_riders)})"
                    )
                else:
                    reason = f"Missing collection (expected {exp_amt}, none recorded)"
                mismatches.append(
                    {
                        "shipment_id": shipment_id,
                        "expected": exp_amt,
                        "collected": 0,
                        "difference": -exp_amt,
                        "reason": reason,
                    }
                )
                continue

            if exp_amt is None:
                global_exp = expected_by_shipment.get(shipment_id)
                if neg_cols and not cols:
                    neg_str = ", ".join(str(n["amount"]) for n in neg_cols)
                    if global_exp:
                        reason = (
                            f"Invalid negative entry ({neg_str} excluded) & wrong rider "
                            f"(expected on {global_exp['rider_id']} for {global_exp['expected_amount']})"
                        )
                    else:
                        reason = f"Invalid negative entry ({neg_str} excluded) on unscheduled shipment"
                    mismatches.append(
                        {
                            "shipment_id": shipment_id,
                            "expected": 0,
                            "collected": 0,
                            "difference": 0,
                            "reason": reason,
                        }
                    )
                elif global_exp:
                    reason = (
                        f"Wrong rider & amount mismatch (expected {global_exp['expected_amount']} "
                        f"on {global_exp['rider_id']}, collected {col_amt} by {rider_id})"
                    )
                    mismatches.append(
                        {
                            "shipment_id": shipment_id,
                            "expected": 0,
                            "collected": col_amt,
                            "difference": col_amt,
                            "reason": reason,
                        }
                    )
                else:
                    reason = (
                        f"Unscheduled shipment (not in expected COD list; "
                        f"collected {col_amt})"
                    )
                    mismatches.append(
                        {
                            "shipment_id": shipment_id,
                            "expected": 0,
                            "collected": col_amt,
                            "difference": col_amt,
                            "reason": reason,
                        }
                    )
                continue

            # Expected on this rider and collected by this rider
            if col_amt != exp_amt:
                if len(cols) > 1:
                    times = ", ".join(c["collected_at"].split()[-1] for c in cols)
                    reason = (
                        f"Double collection / over-collection ({len(cols)} entries at {times} "
                        f"totaling {col_amt} vs expected {exp_amt})"
                    )
                elif col_amt < exp_amt:
                    reason = (
                        f"Under-collection / shortfall (collected {col_amt} vs "
                        f"expected {exp_amt})"
                    )
                else:
                    reason = (
                        f"Over-collection (collected {col_amt} vs expected {exp_amt})"
                    )
                mismatches.append(
                    {
                        "shipment_id": shipment_id,
                        "expected": exp_amt,
                        "collected": col_amt,
                        "difference": col_amt - exp_amt,
                        "reason": reason,
                    }
                )
            elif dup_cols:
                ts = dup_cols[0]["collected_at"]
                mismatches.append(
                    {
                        "shipment_id": shipment_id,
                        "expected": exp_amt,
                        "collected": col_amt,
                        "difference": 0,
                        "reason": (
                            f"Duplicate log entry ({len(dup_cols) + 1} identical rows at {ts}; "
                            f"counted once as {col_amt})"
                        ),
                    }
                )

        rider_reports.append(
            {
                "rider_id": rider_id,
                "total_expected": total_expected,
                "total_collected": total_collected,
                "difference": difference,
                "mismatch_count": len(mismatches),
                "mismatches": mismatches,
            }
        )

    return {
        "summary": {
            "total_riders": len(rider_reports),
            "total_expected": sum(r["total_expected"] for r in rider_reports),
            "total_collected": sum(r["total_collected"] for r in rider_reports),
            "total_difference": sum(r["difference"] for r in rider_reports),
            "total_mismatches": sum(r["mismatch_count"] for r in rider_reports),
        },
        "riders": rider_reports,
    }
