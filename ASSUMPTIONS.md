# Assumptions — Rider COD Cash Reconciliation (P2)

These assumptions document the decisions made on the open/ambiguous rows in `p2_expected_cod.csv` and `p2_collections.csv` before writing any application code.

1. **Exact duplicate collection log (`SF3005`, `R1`)**
   - `p2_collections.csv` contains two identical rows for `R1`, `SF3005`, `2100`, `UPI`, `2026-12-05 20:06`.
   - **Call:** Deduplicate exact duplicate rows (identical `rider_id`, `shipment_id`, `amount`, `mode`, `collected_at`). Count `2100` **once** toward `R1`'s collected total, and **flag `SF3005`** under `R1` as a duplicate log entry.

2. **Multiple collections at different timestamps (`SF3009`, `R5`)**
   - `p2_collections.csv` has two rows for `R5`, `SF3009`, `299`, `CASH` at `2026-12-05 12:56` and `2026-12-05 19:00` (expected: `299`).
   - **Call:** Sum both collections (`299 + 299 = 598`) toward `R5`'s collected total, and **flag `SF3009`** under `R5` as a double collection / over-collection (`+299` above expected).

3. **Wrong rider, amount mismatch, and comma-formatted amount (`SF3022`, `R3` vs `R1`)**
   - `p2_expected_cod.csv` expects `SF3022` on `R3` for `299`.
   - `p2_collections.csv` records `SF3022` under `R1` for `"1,250"` (`CASH`, `2026-12-05 15:30`).
   - **Call:** Strip comma separators when parsing numeric amounts (`"1,250"` -> `1250`). Credit `1250` to `R1`'s collected total, and **flag `SF3022` on both riders**:
     - Under `R1`: wrong rider & amount mismatch (expected on `R3` for `299`, collected `1250` by `R1`).
     - Under `R3`: missing collection (expected `299`, collected `0` by `R3`).

4. **Negative collection amount on another rider's shipment (`SF3007`, `R4` vs `R3`)**
   - `p2_expected_cod.csv` expects `SF3007` on `R3` for `799`.
   - `R3` collected `799` (`UPI`, `2026-12-05 19:47`), which matches.
   - `R4` recorded `-200` (`UPI`, `2026-12-05 18:00`) for `SF3007`.
   - **Call:** Exclude `-200` from `R4`'s collected total and **flag `SF3007` under `R4`** as an invalid negative entry (wrong rider & negative amount). `R3`'s `SF3007` is treated as matched.

5. **Unscheduled shipment not in expected list (`SF3999`, `R3`)**
   - `R3` collected `650` (`CASH`, `2026-12-05 14:10`) for `SF3999`, which does not appear in `p2_expected_cod.csv`.
   - **Call:** Include `650` in `R3`'s collected total and **flag `SF3999` under `R3`** as an unscheduled shipment (not in `p2_expected_cod.csv`).

6. **Zero-expected / Prepaid shipment (`SF3100`, `R2`)**
   - `p2_expected_cod.csv` lists `SF3100` for `R2` with `expected_amount = 0`, and there is no row for `SF3100` in `p2_collections.csv`.
   - **Call:** Treat `expected_amount = 0` with no collection as **Prepaid / matched** (`0` expected, `0` collected, not flagged as a mismatch).

7. **Under-collection / shortfall (`SF3003`, `R4`)**
   - `p2_expected_cod.csv` expects `SF3003` on `R4` for `499`; `p2_collections.csv` records `399` (`CASH`, `2026-12-05 14:23`).
   - **Call:** Include `399` in `R4`'s collected total and **flag `SF3003` under `R4`** as an under-collection (`-100` shortfall).

8. **Missing collections (`SF3023` on `R4`, `SF3024` on `R5`)**
   - Both `SF3023` (`R4`, expected `299`) and `SF3024` (`R5`, expected `299`) have no rows in `p2_collections.csv`.
   - **Call:** Flag both as missing / uncollected COD shipments (`0` collected vs `299` expected).
