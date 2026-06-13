from __future__ import annotations

import re

from src.scraper import ScrapedJob
from src.config import Settings


def deduplicate(jobs: list[ScrapedJob], existing_hashes: set[str]) -> list[ScrapedJob]:
    return [j for j in jobs if j["url_hash"] not in existing_hashes]


def _norm(text: str) -> str:
    # Remove punctuation then collapse whitespace so "Manager, AI" == "Manager AI"
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", text)).lower().strip()


def _matches_any(text: str, keywords: list[str]) -> bool:
    normalized = _norm(text)
    return any(_norm(kw) in normalized for kw in keywords)


def filter_by_criteria(jobs: list[ScrapedJob], settings: Settings) -> list[ScrapedJob]:
    result = []
    for job in jobs:
        if settings.target_roles and not _matches_any(job["title"], settings.target_roles):
            continue
        # Blank location = company didn't specify (often remote/global) — let through
        if settings.target_locations and job["location"] and not _matches_any(job["location"], settings.target_locations):
            continue
        if settings.exclude_locations and job["location"] and _matches_any(job["location"], settings.exclude_locations):
            continue
        result.append(job)
    return result
