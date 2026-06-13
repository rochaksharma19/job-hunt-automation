from __future__ import annotations

import json

import pytest

from src.claude_processor import rank_and_draft, RankedJob
from src.scraper import ScrapedJob
from src.config import Settings


def _job(i: int = 1, **overrides) -> ScrapedJob:
    base: ScrapedJob = {
        "url_hash": f"hash{i:04d}",
        "title": f"AI Product Manager {i}",
        "company": f"Company {i}",
        "url": f"https://example.com/job/{i}",
        "location": "Remote",
        "description": f"Description for job {i}.",
        "posted_at": "2026-06-08",
        "job_board": "greenhouse",
    }
    return {**base, **overrides}  # type: ignore[return-value]


@pytest.fixture
def settings() -> Settings:
    return Settings(
        groq_api_key="test",
        your_name="Test User",
        your_email="test@example.com",
        your_profile="AI PM with LLM product experience.",
        target_locations=["Remote"],
        target_roles=["AI Product Manager"],
        top_n_applications=2,
    )


def _mock_groq(mocker, rankings: list[dict]):
    mock_cls = mocker.patch("src.claude_processor.Groq")
    mock_cls.return_value.chat.completions.create.return_value.choices[0].message.content = (
        json.dumps({"rankings": rankings})
    )
    return mock_cls


# ── rank_and_draft ────────────────────────────────────────────────────────────

class TestRankAndDraft:
    def test_empty_input_returns_empty_without_api_call(self, settings, mocker):
        mock = mocker.patch("src.claude_processor.Groq")
        result = rank_and_draft([], settings)
        assert result == []
        mock.assert_not_called()

    def test_job_fields_are_populated_from_scraped_job(self, settings, mocker):
        _mock_groq(mocker, [
            {"job_id": 1, "score": 8.5, "reasoning": "great fit",
             "draft_subject": "Subj", "draft_body": "Body"},
        ])
        result = rank_and_draft([_job(1)], settings)
        assert len(result) == 1
        r = result[0]
        assert r["url_hash"] == "hash0001"
        assert r["title"] == "AI Product Manager 1"
        assert r["score"] == 8.5
        assert r["draft_subject"] == "Subj"

    def test_results_sorted_by_score_descending(self, settings, mocker):
        _mock_groq(mocker, [
            {"job_id": 1, "score": 6.0, "reasoning": "ok",
             "draft_subject": "A", "draft_body": "B"},
            {"job_id": 2, "score": 9.0, "reasoning": "great",
             "draft_subject": "C", "draft_body": "D"},
        ])
        result = rank_and_draft([_job(1), _job(2)], settings)
        assert result[0]["score"] == 9.0
        assert result[1]["score"] == 6.0

    def test_jobs_without_draft_subject_are_excluded(self, settings, mocker):
        _mock_groq(mocker, [
            {"job_id": 1, "score": 9.0, "reasoning": "top",
             "draft_subject": "Subj", "draft_body": "Body"},
            {"job_id": 2, "score": 3.0, "reasoning": "weak",
             "draft_subject": "", "draft_body": ""},
        ])
        result = rank_and_draft([_job(1), _job(2)], settings)
        assert len(result) == 1
        assert result[0]["score"] == 9.0

    def test_returns_at_most_top_n(self, settings, mocker):
        # settings.top_n_applications == 2; send 4 jobs all with drafts
        _mock_groq(mocker, [
            {"job_id": i, "score": float(10 - i), "reasoning": "r",
             "draft_subject": "S", "draft_body": "B"}
            for i in range(1, 5)
        ])
        result = rank_and_draft([_job(i) for i in range(1, 5)], settings)
        assert len(result) == 2

    def test_invalid_job_id_is_skipped(self, settings, mocker):
        _mock_groq(mocker, [
            {"job_id": 99, "score": 9.0, "reasoning": "r",
             "draft_subject": "S", "draft_body": "B"},  # out of range
            {"job_id": 1, "score": 7.0, "reasoning": "r",
             "draft_subject": "S", "draft_body": "B"},
        ])
        result = rank_and_draft([_job(1)], settings)
        assert len(result) == 1
        assert result[0]["url_hash"] == "hash0001"
