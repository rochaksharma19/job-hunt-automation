from __future__ import annotations

import hashlib
from typing import TypedDict

import pandas as pd
from jobspy import scrape_jobs

from src.config import Settings


class ScrapedJob(TypedDict):
    url_hash: str
    title: str
    company: str
    url: str
    location: str
    description: str
    posted_at: str
    job_board: str


def url_hash(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()[:16]


def _str(val: object) -> str:
    if val is None:
        return ""
    try:
        if pd.isna(val):
            return ""
    except (TypeError, ValueError):
        pass
    return str(val).strip()


def _normalize(row: pd.Series) -> ScrapedJob | None:  # type: ignore[type-arg]
    url = _str(row.get("job_url") or row.get("job_url_direct", ""))
    if not url:
        return None
    return ScrapedJob(
        url_hash=url_hash(url),
        title=_str(row.get("title")),
        company=_str(row.get("company")),
        url=url,
        location=_str(row.get("location")),
        description=_str(row.get("description"))[:4000],
        posted_at=_str(row.get("date_posted")),
        job_board=_str(row.get("site")) or "unknown",
    )


def fetch_jobs(settings: Settings) -> list[ScrapedJob]:
    all_jobs: list[ScrapedJob] = []
    seen: set[str] = set()

    for location in settings.search_locations:
        for term in settings.search_terms:
            print(f"  Searching '{term}' in '{location}'...")
            try:
                df = scrape_jobs(
                    site_name=settings.job_sites,
                    search_term=term,
                    location=location,
                    results_wanted=settings.results_per_search,
                    hours_old=72,
                )
            except Exception as e:
                print(f"  Warning: '{term}' in '{location}' failed — {e}")
                continue

            if df is None or df.empty:
                continue

            for _, row in df.iterrows():
                job = _normalize(row)
                if job and job["url_hash"] not in seen:
                    all_jobs.append(job)
                    seen.add(job["url_hash"])

    return all_jobs
