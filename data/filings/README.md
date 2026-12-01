# Filings the monitor has read

Affirm Holdings, Inc. (SEC CIK 1820953). These are public filings from SEC EDGAR, saved as text so
that the monitor's quotes can be re-checked without a network connection.

| File | Form | Period end | Filed | Accession | Source |
|---|---|---|---|---|---|
| `afrm-10q-2026-09-30.md` | 10-Q | 2026-09-30 | 2026-11-05 | 0001628280-26-071153 | https://www.sec.gov/Archives/edgar/data/1820953/000162828026071153/afrm-20260930.htm |
| `afrm-10k-2026-06-30.md` | 10-K | 2026-06-30 | 2026-08-27 | 0001628280-26-059279 | https://www.sec.gov/Archives/edgar/data/1820953/000162828026059279/afrm-20260630.htm |

Those two were retrieved on 2026-11-30 as a markdown rendering of each filing's main document, and they are what the
model read in the saved run.

`afrm-20260930-10q.txt` and `afrm-20260630-10k.txt` are the same two filings fetched directly from EDGAR on 2026-11-30
with `scripts/run_monitor.py --fetch` and turned into text by `monitor/filing.py`. Every figure accepted in the saved
run is re-checked against these copies as well.

`index.json` holds the same facts in a form the code reads.
