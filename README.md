# Job Hunt Automation

> Scrape job boards, rank matches with AI, draft cold emails, and track applications — all on autopilot, completely free.

No paid APIs. No subscriptions. Runs twice a week via GitHub Actions and shows results in a Streamlit dashboard.

---

## Why this exists

Most job-board automation tools either require paid scrapers (Apify, Phantombuster) or expensive API access. This pipeline uses only free-tier services:

| Approach | Monthly cost | Notes |
|---|---|---|
| **This repo** | **$0** | python-jobspy + Groq free tier + GitHub Actions + Streamlit Cloud |
| Apify-based scrapers | ~$5–10 | Paid actors, billed per run (~$0.33/run) |
| LinkedIn Official API | $500+ | Enterprise only, heavily restricted |
| Commercial job trackers | $10–30/mo | Manual entry, no automation |

---

## How it works

```
GitHub Actions (cron: Mon + Wed)
        │
        ▼
[SCRAPE]  python-jobspy → Indeed, LinkedIn, Glassdoor, ZipRecruiter
        │   no API key needed
        ▼
[FILTER]  title + location substring matching
        │   TARGET_ROLES, TARGET_LOCATIONS, EXCLUDE_LOCATIONS
        ▼
[RANK]    Groq API (llama-3.3-70b, free tier)
        │   scores each job 1–10 against your profile
        │   drafts a cold email for each top match
        ▼
[PERSIST] SQLite (jobs.db) — deduplicates across runs
        │
        ▼
[COMMIT]  results pushed back to the repo
        │   output/applications.json + applications.csv
        ▼
[DASHBOARD] Streamlit Cloud — view, filter, mark applied
```

---

## Stack — all free

| Component | Tool | Cost |
|---|---|---|
| Job scraping | [python-jobspy](https://github.com/Bunsly/JobSpy) | Free, no API key |
| LLM ranking + email drafts | [Groq](https://console.groq.com) (llama-3.3-70b) | Free tier: 14,400 req/day |
| Scheduling + execution | GitHub Actions | Free: 2,000 min/month |
| Data storage | SQLite (committed to repo) | Free, no server |
| Dashboard | [Streamlit Community Cloud](https://share.streamlit.io) | Free tier |

---

## What you need

1. A **GitHub account** (to fork this repo and run Actions)
2. A **Groq API key** — free at [console.groq.com/keys](https://console.groq.com/keys)
3. A **Streamlit account** — free at [share.streamlit.io](https://share.streamlit.io) (optional, for the dashboard)

No credit card required for any of these.

---

## Quick setup

See [SETUP.md](SETUP.md) for the full step-by-step guide. The short version:

1. Fork this repo
2. Add 5 GitHub Secrets (your name, email, profile, Groq key)
3. Edit 4 lines in `.github/workflows/scrape_and_rank.yml` for your role + location
4. Go to **Actions → Run workflow** — results appear in `output/` within minutes

---

## Configuration reference

### GitHub Secrets (sensitive — set in repo Settings → Secrets and variables → Actions)

| Secret | Required | What to put |
|---|---|---|
| `GROQ_API_KEY` | Yes | Your key from [console.groq.com/keys](https://console.groq.com/keys) |
| `YOUR_NAME` | Yes | Your full name (appears in email drafts) |
| `YOUR_EMAIL` | Yes | Your email address (appears in email drafts) |
| `YOUR_PHONE` | No | Your phone number |
| `YOUR_PROFILE` | Yes | 2–3 sentences: your background + what roles you're targeting |

Example `YOUR_PROFILE`:
```
Software engineer with 5 years in backend systems and distributed infrastructure.
Built high-throughput data pipelines at scale. Targeting senior backend and
platform engineering roles at product-led companies.
```

### Workflow config (edit directly in `.github/workflows/scrape_and_rank.yml`)

Every variable that needs your input is marked with `# ← EDIT` in the workflow file.

| Variable | Example | What it does |
|---|---|---|
| `SEARCH_TERMS` | `["Software Engineer","Senior SWE"]` | What JobSpy searches for on job boards (use broad terms) |
| `SEARCH_LOCATIONS` | `["United States","Remote"]` | Countries/cities where to search |
| `TARGET_ROLES` | `["Software Engineer","Backend Engineer"]` | Title filter — only jobs matching these pass through |
| `TARGET_LOCATIONS` | `["Remote","New York","Austin"]` | Location filter — only jobs here appear in results |
| `EXCLUDE_LOCATIONS` | `["London","Toronto"]` | Hard-block these, even if they match above (set `[]` to disable) |
| `RESULTS_PER_SEARCH` | `50` | Jobs fetched per search term |
| `TOP_N_APPLICATIONS` | `10` | Number of top-scored jobs that get email drafts |

**Tip:** `SEARCH_TERMS` casts a wide net; `TARGET_ROLES` is the fine-grained filter. If you're getting zero results, loosen `TARGET_ROLES` first.

---

## Dashboard

The Streamlit dashboard reads from `jobs.db` and lets you:

- Filter by minimum score, location, status, or keyword
- See why each job matched (LLM reasoning)
- Copy the pre-drafted cold email
- Mark jobs as applied (tracked in the DB)

To deploy it for free on Streamlit Community Cloud, see [SETUP.md → Step 6](SETUP.md#step-6--set-up-the-streamlit-dashboard-optional).

---

## Running locally

```bash
# Install
pip install -e ".[dashboard]"

# Run the pipeline once (uses your .env)
cp .env.example .env   # then fill in your values
python -m src.main

# Dry run (no real scraping, uses a mock job)
python -m src.main --dry-run

# Re-rank unranked jobs already in the DB
python -m src.main --reprocess

# Launch the dashboard
streamlit run src/dashboard.py
```

---

## Running tests

```bash
pip install -e ".[dev]"
pytest                          # unit tests
pytest -m integration           # integration tests (hits real APIs)
```

---

## FAQ

**Why Groq instead of OpenAI / Claude?**
Groq's free tier is generous enough for this use case (14,400 requests/day). Paid APIs work too — swap the model in `src/claude_processor.py`.

**Why isn't Apify used?**
Apify was evaluated and replaced by `python-jobspy`, which is free and covers the major job boards. The empty `src/apify_client.py` is a leftover placeholder.

**Jobs.db grows over time — is that a problem?**
Each run only inserts new jobs (deduplicated by URL hash), so growth is proportional to new postings. SQLite handles millions of rows fine for this use case.

**Can I change the scrape schedule?**
Yes — edit the `cron` line in `.github/workflows/scrape_and_rank.yml`. Remove the `schedule:` block entirely to disable automatic runs and use manual triggers only.

**The dashboard shows no jobs.**
Make sure at least one pipeline run has completed and committed `jobs.db` to the repo. The dashboard only shows jobs that have been ranked (i.e., have a score).
