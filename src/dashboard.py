from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from typing import TypedDict

sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st
from sqlalchemy import desc, select

# Streamlit Cloud exposes secrets via st.secrets but not automatically as env
# vars that pydantic-settings can read. Load them once at import time.
for _k, _v in st.secrets.items():
    if isinstance(_v, str):
        os.environ.setdefault(_k.upper(), _v)

from src.config import get_settings
from src.database import Job, init_db


class _Row(TypedDict):
    id: int
    title: str
    company: str
    location: str
    url: str
    score: float
    reasoning: str
    draft_subject: str
    draft_body: str
    status: str
    job_board: str


st.set_page_config(page_title="Job Hunt", layout="wide")


@st.cache_resource
def _session_factory():
    return init_db(get_settings())


SessionLocal = _session_factory()
_settings = get_settings()


def _load() -> list[_Row]:
    with SessionLocal() as s:
        rows = s.execute(
            select(Job).where(Job.claude_score.is_not(None)).order_by(desc(Job.claude_score))
        ).scalars().all()
        return [
            _Row(
                id=r.id,
                title=r.title or "",
                company=r.company or "",
                location=r.location or "",
                url=r.url,
                score=r.claude_score,
                reasoning=r.claude_reasoning or "",
                draft_subject=r.draft_subject or "",
                draft_body=r.draft_body or "",
                status=r.applied_status,
                job_board=r.job_board,
            )
            for r in rows
        ]


def _matches_location(job_location: str, selected: list[str]) -> bool:
    if not selected:
        return True
    if not job_location:
        return True  # blank location = unspecified/remote, always show
    norm = re.sub(r"[^\w\s]", " ", job_location).lower()
    return any(re.sub(r"[^\w\s]", " ", kw).lower() in norm for kw in selected)


def _set_status(job_id: int, status: str) -> None:
    with SessionLocal() as s:
        row = s.get(Job, job_id)
        if row:
            row.applied_status = status
            s.commit()


# ── Sidebar ───────────────────────────────────────────────────────────────────
st.sidebar.title("Filters")

# Collect all unique locations from DB, pre-select the ones in TARGET_LOCATIONS
all_jobs = _load()
db_locations = sorted({j["location"] for j in all_jobs if j["location"]})
target = _settings.target_locations  # from .env

location_filter = st.sidebar.multiselect(
    "Locations",
    options=db_locations,
    default=[loc for loc in db_locations if _matches_location(loc, target)],
    help="Defaults to your TARGET_LOCATIONS from .env — deselect to hide a region",
)

min_score = st.sidebar.slider("Min score", 0.0, 10.0, 6.0, step=0.5)
show_statuses = st.sidebar.multiselect(
    "Status", ["pending", "applied"], default=["pending"]
)
search_query = st.sidebar.text_input("Search title / company", "")

# ── Filter ────────────────────────────────────────────────────────────────────
applied_count = sum(1 for j in all_jobs if j["status"] == "applied")

visible = [
    j for j in all_jobs
    if j["score"] >= min_score
    and j["status"] in show_statuses
    and _matches_location(j["location"], location_filter)
    and (
        not search_query
        or search_query.lower() in j["title"].lower()
        or search_query.lower() in j["company"].lower()
    )
]

# ── Metrics ───────────────────────────────────────────────────────────────────
st.title("Job Hunt")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Total ranked", len(all_jobs))
c2.metric("Showing", len(visible))
c3.metric("Applied", applied_count)
c4.metric("Pending", len(all_jobs) - applied_count)

st.divider()

if not visible:
    st.info("No jobs match the current filters.")
    st.stop()

# ── Job cards ─────────────────────────────────────────────────────────────────
for job in visible:
    loc = f" | {job['location']}" if job["location"] else ""
    tag = "  Applied" if job["status"] == "applied" else ""
    header = f"[{job['score']:.1f}/10]  {job['title']} @ {job['company']}{loc}{tag}"

    with st.expander(header):
        col_info, col_actions = st.columns([3, 1])

        with col_info:
            st.markdown("**Why it matches**")
            st.write(job["reasoning"])
            st.caption(f"Source: {job['job_board']}")

        with col_actions:
            st.link_button("Open job posting", job["url"], use_container_width=True)

            if job["status"] == "applied":
                if st.button("Undo applied", key=f"undo_{job['id']}", use_container_width=True):
                    _set_status(job["id"], "pending")
                    st.rerun()
            else:
                if st.button(
                    "Mark as applied",
                    key=f"apply_{job['id']}",
                    use_container_width=True,
                    type="primary",
                ):
                    _set_status(job["id"], "applied")
                    st.rerun()

        st.markdown("---")
        st.markdown(f"**Email subject:** `{job['draft_subject']}`")
        st.text_area(
            "Email draft (copy from here)",
            value=job["draft_body"],
            height=180,
            key=f"draft_{job['id']}",
        )
