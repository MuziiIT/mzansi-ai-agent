# Mzansi Bursaries AI Agent

An autonomous pipeline that finds South African bursary opportunities on the web,
screens them for scams with a machine-learning classifier, extracts clean structured
data with an LLM, and stages the results in Firestore for human review before they
reach students.

Built as a group project for BICT332 (Artificial Intelligence).

## Why

Bursary listings are scattered across aggregator sites. Those sites mix real postings
with SEO articles and adverts, and they rarely link straight to the sponsor's
application page. Students also face fake bursary scams. This agent automates the
search and puts a scam filter in front of everything it finds.

## How it works

```
discover.py ──► scraper.py ──► classifier.py ──► llm_extract.py ──► deadline_utils.py ──► firestore_client.py
 sitemap crawl   page text +    scikit-learn      Gemini → strict     drop expired          staged in
 + link resolve  link markers   scam score        JSON schema         listings              ai_bursaries
```

| Stage | What it does |
|---|---|
| **Discovery** (`discover.py`) | Reads aggregator sitemaps, filters out guide articles and branding pages with regex and URL-depth rules, then resolves each posting to the sponsor's own application link using a thread pool. |
| **Scraping** (`scraper.py`) | Fetches each page and builds two text versions: a clean one for the classifier and one with `[DIRECT_LINK: …]` markers for the LLM. Skips PDFs and binary content. |
| **Scam screening** (`classifier.py`) | A trained scikit-learn text classifier scores each page: **approved** ≤ 0.30, **flagged** ≤ 0.60, **rejected** above that. Thresholds are configurable. |
| **Extraction** (`llm_extract.py`) | Gemini returns a strict JSON object (name, provider, description, field, deadline, application link). Transient errors are retried with exponential backoff. A local daily quota tracker (`quota_tracker.py`) is checked *before* every call so runs never hammer a rate limit. If the LLM misses the link, a heuristic fallback picks one. |
| **Validation** (`deadline_utils.py`) | Parses free-text deadlines into timezone-aware timestamps and drops expired listings. Covered by unit tests. |
| **Storage** (`firestore_client.py`) | Writes to a separate `ai_bursaries` collection. Nothing reaches the live site until an admin approves it. Duplicate URLs are skipped. |

`ai_pipeline.py` holds the single `process_one_url()` engine. Both the command line and
the Streamlit dashboard call it, so the logic lives in exactly one place.

## Design decisions

- **Safe by default.** `DRY_RUN` defaults to `true`; writing to the database needs an explicit `--live` flag or `DRY_RUN=false`.
- **Human in the loop.** AI output is staged for admin review, not published directly. This also guards against prompt injection from scraped pages (for example, a malicious page planting a fake application link).
- **Budget-aware LLM use.** Quota is checked before calling, and failed attempts count toward the budget.
- **Observable runs.** Structured logs go to `logs/`, and each run's events are recorded in `pipeline_run_log.json`.

## Tech stack

Python · scikit-learn · Google Gemini (`google-genai`) · Firebase Firestore · Streamlit ·
BeautifulSoup / lxml · pytest

## Getting started

```bash
git clone https://github.com/MuziiIT/mzansi-ai-agent.git
cd mzansi-ai-agent
python -m venv venv && venv\Scripts\activate      # Windows (use source venv/bin/activate on macOS/Linux)
pip install -r requirements.txt

cp .env.example .env    # then add your Gemini API key
```

Download a Firebase service-account key (Firebase Console → Project Settings →
Service Accounts) and save it as `serviceAccountKey.json`, or point
`SERVICE_ACCOUNT_PATH` at it. Both `.env` and the key file are gitignored.

### Run

```bash
python ai_pipeline.py              # dry run: nothing is written to Firestore
python ai_pipeline.py --live       # publish approved/flagged items to ai_bursaries
streamlit run dashboard.py         # real-time dashboard (dry-run toggle in the sidebar)
python -m pytest                   # tests
```

> The dashboard has no authentication. It is meant to run locally and should not be
> deployed publicly as-is.

> `scam_classifier.joblib` is a pickled model. Only load model files you trust.

## Team

- [MuziiIT](https://github.com/MuziiIT)
- [jaydenmanca](https://github.com/jaydenmanca)
- [lindelan1](https://github.com/lindelan1)
