from __future__ import annotations

import pytest

from src.job_processor import deduplicate, filter_by_criteria
from src.scraper import ScrapedJob
from src.config import Settings


def _job(**overrides) -> ScrapedJob:
    base: ScrapedJob = {
        "url_hash": "abc123",
        "title": "Senior AI Product Manager",
        "company": "Acme",
        "url": "https://example.com/job/1",
        "location": "Remote",
        "description": "Lead our LLM product suite.",
        "posted_at": "2026-06-08",
        "job_board": "greenhouse",
    }
    return {**base, **overrides}  # type: ignore[return-value]


def _settings(**overrides) -> Settings:
    defaults = dict(
        groq_api_key="test",
        your_name="Test User",
        your_email="test@example.com",
        your_profile="AI PM with LLM product experience.",
        target_locations=[],
        target_roles=[],
        top_n_applications=5,
    )
    return Settings(**{**defaults, **overrides})


# ── deduplicate ───────────────────────────────────────────────────────────────

class TestDeduplicate:
    def test_removes_jobs_with_known_hashes(self):
        jobs = [_job(url_hash="seen"), _job(url_hash="new", url="https://example.com/2")]
        result = deduplicate(jobs, {"seen"})
        assert len(result) == 1
        assert result[0]["url_hash"] == "new"

    def test_empty_existing_keeps_all(self):
        jobs = [_job(url_hash="a"), _job(url_hash="b", url="https://example.com/2")]
        assert len(deduplicate(jobs, set())) == 2

    def test_all_known_returns_empty(self):
        assert deduplicate([_job(url_hash="x")], {"x"}) == []

    def test_empty_jobs_returns_empty(self):
        assert deduplicate([], {"x", "y"}) == []


# ── filter_by_criteria ────────────────────────────────────────────────────────

class TestFilterByCriteria:
    def test_no_filters_keeps_all(self):
        jobs = [_job(), _job(url_hash="b", title="Software Engineer")]
        assert len(filter_by_criteria(jobs, _settings())) == 2

    def test_role_keyword_substring_match(self):
        jobs = [
            _job(title="Senior AI Product Manager"),
            _job(url_hash="b", title="Software Engineer"),
        ]
        result = filter_by_criteria(jobs, _settings(target_roles=["AI Product Manager"]))
        assert len(result) == 1
        assert "AI Product Manager" in result[0]["title"]

    def test_role_match_is_case_insensitive(self):
        jobs = [_job(title="ai product manager")]
        result = filter_by_criteria(jobs, _settings(target_roles=["AI Product Manager"]))
        assert len(result) == 1

    def test_location_substring_match(self):
        jobs = [
            _job(location="Remote, USA"),
            _job(url_hash="b", location="Bengaluru, India"),
        ]
        result = filter_by_criteria(jobs, _settings(target_locations=["Remote"]))
        assert len(result) == 1
        assert result[0]["location"] == "Remote, USA"

    def test_both_filters_must_match(self):
        # Right role, wrong location → excluded
        job = _job(title="AI Product Manager", location="London")
        result = filter_by_criteria(
            [job],
            _settings(target_roles=["AI Product Manager"], target_locations=["Remote"]),
        )
        assert result == []

    def test_both_filters_match_includes_job(self):
        job = _job(title="AI Product Manager", location="Remote")
        result = filter_by_criteria(
            [job],
            _settings(target_roles=["AI Product Manager"], target_locations=["Remote"]),
        )
        assert len(result) == 1

    @pytest.mark.parametrize("location,keyword,expect_match", [
        ("Pune, India", "Pune", True),
        ("Hyderabad", "Hyderabad", True),
        ("New York City", "NYC", False),   # NYC is not a substring of "New York City"
        ("NYC", "NYC", True),
    ])
    def test_location_keyword_parametrized(self, location, keyword, expect_match):
        job = _job(location=location)
        result = filter_by_criteria(
            [job], _settings(target_locations=[keyword])
        )
        assert (len(result) == 1) == expect_match
