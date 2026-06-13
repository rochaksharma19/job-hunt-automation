from __future__ import annotations

import argparse
import csv
import json
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import select

from src.scraper import ScrapedJob, fetch_jobs
from src.claude_processor import RankedJob, rank_and_draft
from src.config import get_settings
from src.database import Job, get_existing_hashes, init_db
from src.job_processor import deduplicate, filter_by_criteria

OUTPUT_DIR = Path("output")


def _mock_jobs() -> list[ScrapedJob]:
    return [
        ScrapedJob(
            url_hash="mock000001",
            title="AI Product Manager (dry-run test)",
            company="[dry-run]",
            url="https://www.linkedin.com/jobs/",
            location="Remote",
            description="This is a dry-run test job — not a real listing.",
            posted_at="2026-01-01",
            job_board="mock",
        ),
    ]


def _write_outputs(ranked: list[RankedJob], stats: dict) -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)

    applications = []
    for i, r in enumerate(ranked, 1):
        applications.append(
            {
                "rank": i,
                "score": r["score"],
                "title": r["title"],
                "company": r["company"],
                "location": r["location"],
                "url": r["url"],
                "reasoning": r["reasoning"],
                "draft_subject": r["draft_subject"],
                "draft_body": r["draft_body"],
                "applied_status": "pending",
                "applied_date": None,
            }
        )

    output = {**stats, "top_applications": applications}
    (OUTPUT_DIR / "applications.json").write_text(json.dumps(output, indent=2))

    csv_fields = ["rank", "score", "title", "company", "location", "url", "applied_status", "applied_date"]
    with open(OUTPUT_DIR / "applications.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=csv_fields)
        writer.writeheader()
        for app in applications:
            writer.writerow({k: app[k] for k in csv_fields})


def main() -> None:
    parser = argparse.ArgumentParser(description="Job hunt automation pipeline")
    parser.add_argument("--dry-run", action="store_true", help="Skip scraping; use mock jobs")
    parser.add_argument("--reprocess", action="store_true", help="Re-rank all unranked jobs already in the DB")
    args = parser.parse_args()

    settings = get_settings()
    SessionLocal = init_db(settings)

    with SessionLocal() as session:
        # 1. Scrape (or load from DB for reprocess)
        if args.reprocess:
            print("[reprocess] Loading unranked jobs from DB...")
            unranked_rows = session.execute(
                select(Job).where(Job.claude_score.is_(None))
            ).scalars().all()
            scraped = [
                ScrapedJob(
                    url_hash=r.url_hash, title=r.title, company=r.company,
                    url=r.url, location=r.location or "", description=r.description or "",
                    posted_at=r.posted_at or "", job_board=r.job_board,
                )
                for r in unranked_rows
            ]
            new_jobs = scraped
            print(f"  Unranked in DB: {len(new_jobs)}")
        elif args.dry_run:
            print("[dry-run] Using mock jobs — scraper not called")
            scraped = _mock_jobs()
            existing = get_existing_hashes(session)
            new_jobs = deduplicate(scraped, existing)
            print(f"  Scraped:  {len(scraped)}")
            print(f"  New:      {len(new_jobs)}")
        else:
            print("Fetching jobs via JobSpy...")
            scraped = fetch_jobs(settings)
            print(f"  Scraped:  {len(scraped)}")
            existing = get_existing_hashes(session)
            new_jobs = deduplicate(scraped, existing)
            print(f"  New:      {len(new_jobs)}")

        # 3. Filter by location + role
        filtered = filter_by_criteria(new_jobs, settings)
        print(f"  Filtered: {len(filtered)}")

        if not filtered:
            print("No new matching jobs this run — nothing to rank.")
            _write_outputs([], {"run_date": date.today().isoformat(), "total_scraped": len(scraped), "new_jobs": len(new_jobs), "filtered_jobs": 0})
            return

        # 4. Rank + draft with Groq
        print(f"Ranking with Groq (top {settings.top_n_applications})...")
        ranked = rank_and_draft(filtered, settings)
        print(f"  Drafted:  {len(ranked)}")

        # 5. Persist to SQLite
        now = datetime.utcnow()
        if not args.reprocess:
            for j in new_jobs:
                row = Job(
                    url_hash=j["url_hash"],
                    title=j["title"],
                    company=j["company"],
                    url=j["url"],
                    location=j["location"],
                    description=j["description"],
                    posted_at=j["posted_at"],
                    job_board=j["job_board"],
                    scraped_at=now,
                )
                session.add(row)
            session.flush()  # send INSERTs so we can update ranked rows in same session

        ranked_map = {r["url_hash"]: r for r in ranked}
        for row in session.execute(
            select(Job).where(Job.url_hash.in_(ranked_map))
        ).scalars():
            r = ranked_map[row.url_hash]
            row.claude_score = r["score"]
            row.claude_reasoning = r["reasoning"]
            row.draft_subject = r["draft_subject"]
            row.draft_body = r["draft_body"]
            row.ranked_at = now

        session.commit()

        # 6. Write output files
        stats = {
            "run_date": date.today().isoformat(),
            "total_scraped": len(scraped),
            "new_jobs": len(new_jobs),
            "filtered_jobs": len(filtered),
        }
        _write_outputs(ranked, stats)
        print(f"Output → {OUTPUT_DIR}/applications.json  |  applications.csv")


if __name__ == "__main__":
    main()
