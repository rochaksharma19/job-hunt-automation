from __future__ import annotations

import json
from typing import TypedDict

from groq import Groq

from src.scraper import ScrapedJob
from src.config import Settings

# Free tier: 14,400 requests/day, 30 RPM on versatile; 6,000 RPM on the 8b model.
_MODEL = "llama-3.3-70b-versatile"


class RankedJob(TypedDict):
    url_hash: str
    title: str
    company: str
    url: str
    location: str
    score: float
    reasoning: str
    draft_subject: str
    draft_body: str


def rank_and_draft(jobs: list[ScrapedJob], settings: Settings) -> list[RankedJob]:
    if not jobs:
        return []

    n = settings.top_n_applications
    client = Groq(api_key=settings.groq_api_key)

    job_list_text = "\n\n".join(
        f"[{i + 1}] Title: {j['title']}\n"
        f"Company: {j['company']}\n"
        f"Location: {j['location']}\n"
        f"Description: {j['description'][:400]}"
        for i, j in enumerate(jobs)
    )

    prompt = (
        f"You are helping {settings.your_name} identify and apply to the best-fit job opportunities.\n\n"
        f"CANDIDATE PROFILE:\n{settings.your_profile}\n\n"
        f"JOBS TO EVALUATE ({len(jobs)} total):\n{job_list_text}\n\n"
        f"INSTRUCTIONS:\n"
        f"1. Score every job 1–10 for fit with the candidate profile.\n"
        f"2. Identify the top {n} highest-scoring jobs.\n"
        f"3. For each of the top {n} jobs, write a cold outreach email:\n"
        f"   - Subject: specific (mention company + role), under 10 words\n"
        f"   - Body: 3–4 short paragraphs — hook referencing the company's work, "
        f"connect to the candidate's background, clear value prop, ask for a 15-min call\n"
        f"   - Sign off: {settings.your_name} | {settings.your_email}\n"
        f"4. For jobs outside the top {n}, set draft_subject and draft_body to empty strings.\n\n"
        f"Return a JSON object with a single key 'rankings' whose value is an array — one entry per job:\n"
        f'{{"rankings": [{{"job_id": 1, "score": 8.5, "reasoning": "one sentence", '
        f'"draft_subject": "...", "draft_body": "..."}}, ...]}}'
    )

    response = client.chat.completions.create(
        model=_MODEL,
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
    )
    text = response.choices[0].message.content
    raw: list[dict] = json.loads(text)["rankings"]

    results: list[RankedJob] = []
    for r in raw:
        idx = int(r["job_id"]) - 1
        if idx < 0 or idx >= len(jobs):
            continue
        job = jobs[idx]
        results.append(
            RankedJob(
                url_hash=job["url_hash"],
                title=job["title"],
                company=job["company"],
                url=job["url"],
                location=job["location"],
                score=float(r["score"]),
                reasoning=r.get("reasoning", ""),
                draft_subject=r.get("draft_subject", ""),
                draft_body=r.get("draft_body", ""),
            )
        )

    results.sort(key=lambda r: r["score"], reverse=True)
    return [r for r in results if r["draft_subject"]][:n]
