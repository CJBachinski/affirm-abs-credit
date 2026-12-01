"""Fetch a company's latest periodic filings from SEC EDGAR.

The SEC asks automated clients to identify themselves with a User-Agent that
includes contact details. This module reads it from the SEC_USER_AGENT
environment variable and refuses to run without one; nothing is built in.
"""
import json
import os
import urllib.request

from .filing import FILINGS, html_to_text

SUBMISSIONS = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
ARCHIVE = "https://www.sec.gov/Archives/edgar/data/{cik}/{folder}/{document}"


def user_agent() -> str:
    value = os.environ.get("SEC_USER_AGENT", "").strip()
    if not value:
        raise SystemExit("Set SEC_USER_AGENT to your name and email (the SEC requires it), for example\n"
                         "  SEC_USER_AGENT='Jane Doe jane@example.com' uv run python scripts/run_monitor.py --fetch")
    return value


def get(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": user_agent(), "Accept-Encoding": "identity"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def latest(cik: int, forms=("10-Q", "10-K"), count: int = 2, fetch=get) -> list:
    """The newest `count` filings of the given forms, newest first."""
    recent = json.loads(fetch(SUBMISSIONS.format(cik=cik)))["filings"]["recent"]
    rows = []
    for form, accession, filed, period, document in zip(
            recent["form"], recent["accessionNumber"], recent["filingDate"], recent["reportDate"],
            recent["primaryDocument"]):
        if form in forms:
            rows.append({"form": form, "accession": accession, "filed": filed, "period_end": period,
                         "document": document, "cik": str(cik),
                         "url": ARCHIVE.format(cik=cik, folder=accession.replace("-", ""), document=document)})
        if len(rows) == count:
            break
    return rows


def download(row: dict, company: str, retrieved: str, fetch=get) -> str:
    """Save a filing as text under data/filings and record it in the index. Returns the file name."""
    name = f"{row['document'].rsplit('.', 1)[0]}-{row['form'].lower().replace('-', '')}.txt"
    text = html_to_text(fetch(row["url"]).decode("utf-8", errors="replace"))
    (FILINGS / name).write_text(text)
    index_path = FILINGS / "index.json"
    index = json.loads(index_path.read_text()) if index_path.exists() else {}
    index[name] = {"company": company, "cik": row["cik"], "form": row["form"], "period_end": row["period_end"],
                   "filed": row["filed"], "accession": row["accession"], "url": row["url"], "retrieved": retrieved}
    index_path.write_text(json.dumps(index, indent=2) + "\n")
    return name
