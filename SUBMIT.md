# Submission — Rider COD Cash Reconciliation (P2)

## How to run

```bash
python app.py
```

Open in browser: `http://127.0.0.1:8000`

## My first prompt

Tool: Antigravity

Prompt: Pasted the P2 problem statement (`P2. Rider COD cash reconciliation`) followed by the raw contents of `p2_collections.csv` and `p2_expected_cod.csv`.

## Assumptions I made

- **SF3005 (R1):** Exact duplicate log (`2100`, `UPI`, `2026-12-05 20:06`) — deduplicated (counted once toward `R1`) and flagged as a duplicate log.
- **SF3009 (R5):** Two `299` `CASH` entries at different timestamps (`12:56` and `19:00`) — summed both (`598`) toward `R5` and flagged as a double collection.
- **SF3022 (R3 expected `299`, R1 collected `"1,250"`):** Stripped comma formatting (`1250`), credited `1250` to `R1`, and flagged `SF3022` on both `R1` (wrong rider & amount mismatch) and `R3` (missing collection).
- **SF3007 (R3 collected `799`, R4 recorded `-200`):** Excluded `-200` from `R4`'s total and flagged `SF3007` under `R4` as an invalid negative entry; `R3`'s `799` matched.
- **SF3999 (R3 collected `650`):** Included `650` in `R3`'s total and flagged as an unscheduled shipment not in `p2_expected_cod.csv`.
- **SF3100 (R2 expected `0`):** Treated as Prepaid / matched (`0` expected, `0` collected, not flagged).
- **SF3003 (R4):** Shortfall (`399` collected vs `499` expected), flagged as under-collection.
- **SF3023 (R4) & SF3024 (R5):** No collection recorded (`0` vs `299`), flagged as missing collections.

## One thing the AI got wrong and how I caught it

*(Review/customize before final submission)*: The AI initially paused because the workspace folder was empty and asked for the CSVs; after pasting them, I had to explicitly decide each ambiguous row (`SF3005`, `SF3009`, `SF3022`, `SF3007`, `SF3999`, `SF3100`) so the reconciliation matched my business rules rather than default assumptions.

## One bug I hit and how I fixed it

During local verification of the HTTP server on Windows, `Invoke-WebRequest` failed with a Win32 `ReadConsoleOutput` error and sandboxed socket connections timed out (`WinError 10060`). Verified the HTML renderer directly via Python and ran the server outside the sandbox for live browser access.

## What I would do with more time

- Add CSV upload / date-range filtering in the UI so finance can reconcile arbitrary daily exports.
- Separate CASH vs UPI breakdowns per rider in the summary table.
- Add export-to-CSV for the flagged exceptions list.
