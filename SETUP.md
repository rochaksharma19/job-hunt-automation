# Setup Guide

This guide walks you through setting up the pipeline from scratch. Follow the steps in order — it takes about 10 minutes.

---

## Prerequisites

Before you start, make sure you have:

- A **GitHub account** — [github.com](https://github.com)
- A **Groq account** — free at [console.groq.com](https://console.groq.com) (no credit card required)
- A **Streamlit account** — free at [share.streamlit.io](https://share.streamlit.io) (only needed for the dashboard in Step 6)

---

## Step 1 — Fork this repo

1. Click **Fork** at the top-right of this repo page on GitHub
2. Choose your account as the destination
3. Keep the repo **private** — it will store your job data and `jobs.db`

> You can also clone it: `git clone https://github.com/YOUR_USERNAME/job-hunt-automation.git`

---

## Step 2 — Get your free Groq API key

1. Go to [console.groq.com/keys](https://console.groq.com/keys)
2. Sign up or log in (free, no credit card)
3. Click **Create API Key**
4. Copy the key — it starts with `gsk_`

Keep this key handy for the next step.

---

## Step 3 — Add GitHub Secrets

These secrets are sensitive (name, email, API key) — they're stored securely in GitHub and never exposed in your code.

**Where to add them:**
1. Open your forked repo on GitHub
2. Go to **Settings** → **Secrets and variables** → **Actions**
3. Click **New repository secret** for each one below

| Secret name | Where to get it | Example |
|---|---|---|
| `GROQ_API_KEY` | [console.groq.com/keys](https://console.groq.com/keys) | `gsk_abc123...` |
| `YOUR_NAME` | Your own name | `Jane Doe` |
| `YOUR_EMAIL` | Your email address | `jane@example.com` |
| `YOUR_PHONE` | Your phone number | `+1-555-000-0000` |
| `YOUR_PROFILE` | See example below | _(2–3 sentences)_ |

**Writing your `YOUR_PROFILE`:**

This is the most important input — the LLM uses it to score each job against your background. Be specific about your experience and what you're looking for.

Example for a software engineer:
```
Software engineer with 5 years in backend systems and distributed infrastructure.
Built high-throughput data pipelines serving millions of users at Acme Corp.
Targeting senior backend and platform engineering roles at product-led companies,
open to remote and New York-based positions.
```

Example for a data scientist:
```
Data scientist with 4 years in ML modelling and analytics at a fintech startup.
Built churn prediction and credit-scoring models deployed to production.
Looking for senior data science or ML engineer roles, preferably in finance or healthtech.
```

---

## Step 4 — Customize your job search

Open `.github/workflows/scrape_and_rank.yml` in your repo (you can edit it directly on GitHub).

Find the section marked `# ── EDIT` and update these 4 variables:

```yaml
# Broad search terms sent to job boards
SEARCH_TERMS: '["Software Engineer","Senior Software Engineer"]'  # ← EDIT

# Countries or cities to search in
SEARCH_LOCATIONS: '["United States","Remote"]'  # ← EDIT

# Title filter — only jobs whose title matches one of these come through
TARGET_ROLES: '["Software Engineer","Senior Software Engineer"]'  # ← EDIT

# Location filter — only jobs in these places come through
TARGET_LOCATIONS: '["Remote","New York","San Francisco"]'  # ← EDIT
```

**Tips:**
- `SEARCH_TERMS` should be broader than `TARGET_ROLES`. E.g., search for `"Engineer"` but filter to `"Backend Engineer"`.
- A blank `job location` field always passes through — companies that list jobs as fully remote often leave location empty.
- Use `EXCLUDE_LOCATIONS` to hard-block specific cities or countries (e.g., if you want India + Dubai but not the US).

**Examples by role:**

*Product Manager:*
```yaml
SEARCH_TERMS: '["Product Manager","Senior PM","Group Product Manager"]'
TARGET_ROLES: '["Product Manager","Senior PM","Director of Product"]'
```

*Data Scientist:*
```yaml
SEARCH_TERMS: '["Data Scientist","ML Engineer","Machine Learning"]'
TARGET_ROLES: '["Data Scientist","Senior Data Scientist","ML Engineer"]'
```

*Designer:*
```yaml
SEARCH_TERMS: '["UX Designer","Product Designer","UI Designer"]'
TARGET_ROLES: '["UX Designer","Product Designer","Senior Designer"]'
```

---

## Step 5 — Run it manually (first test)

1. Go to your repo on GitHub
2. Click **Actions** in the top nav
3. Click **Job Hunt — Scrape & Rank** in the left sidebar
4. Click **Run workflow** → **Run workflow**

The run takes 2–5 minutes. When it finishes:
- A new commit appears: `run: YYYY-MM-DD`
- `jobs.db` is updated in the repo
- `output/applications.json` and `output/applications.csv` contain your ranked results

**If you see "No new matching jobs this run":** Your filters may be too strict. Loosen `TARGET_ROLES` or `TARGET_LOCATIONS` and run again.

**To check logs:** Click the workflow run → click the **run** job → expand any step.

---

## Step 6 — Set up the Streamlit dashboard (optional)

The dashboard lets you view results, filter by score, and mark jobs as applied.

1. Go to [share.streamlit.io](https://share.streamlit.io) and sign in with GitHub
2. Click **New app** → **Deploy a public app from GitHub**
3. Set:
   - **Repository:** `your-username/job-hunt-automation`
   - **Branch:** `main`
   - **Main file path:** `src/dashboard.py`
4. Click **Advanced settings** → **Secrets** and paste:

```toml
GROQ_API_KEY = "gsk_your_key_here"
YOUR_NAME = "Your Name"
YOUR_EMAIL = "your@email.com"
YOUR_PHONE = "+1-555-000-0000"
YOUR_PROFILE = "Your 2-3 sentence profile here."
DATABASE_URL = "sqlite:///./jobs.db"
```

5. Click **Save** → **Deploy**

The dashboard auto-reloads every time a new pipeline run commits fresh data to the repo.

---

## Troubleshooting

**"No new matching jobs this run"**
Your `TARGET_ROLES` or `TARGET_LOCATIONS` filter is too strict. Try:
- Broadening `TARGET_ROLES` (e.g., `["Engineer"]` instead of `["Senior Backend Engineer"]`)
- Adding more locations to `TARGET_LOCATIONS`
- Increasing `RESULTS_PER_SEARCH` to `100`

**"Rate limit exceeded" error from Groq**
Too many jobs passed the filter. Groq free tier allows 30 requests/min. Either:
- Tighten `TARGET_ROLES` to reduce the number of jobs sent to the LLM
- The pipeline will retry automatically on the next scheduled run

**Dashboard shows no jobs**
The dashboard only displays jobs that have been ranked (i.e., have a score). Make sure:
- At least one successful pipeline run has committed `jobs.db` to the repo
- The `DATABASE_URL` secret in Streamlit is exactly `sqlite:///./jobs.db`

**Workflow fails with "refusing to allow an OAuth App to create workflow files"**
Your GitHub token needs the `workflow` scope. Run `gh auth refresh -h github.com -s workflow` in your terminal.

**Jobs from unwanted locations are showing up**
Use `EXCLUDE_LOCATIONS` to hard-block them:
```yaml
EXCLUDE_LOCATIONS: '["United States",", US","New York"]'
```
The `, US` pattern catches locations like `"Remote, US"`.
