# Mzansi Bursaries AI Agent

An autonomous Artificial Intelligence pipeline designed to protect South African students from fraudulent educational funding schemes while eliminating manual data entry for administrators.

This agent crawls target bursary websites, evaluates the legitimacy of the opportunities using a Supervised Machine Learning model, extracts key details using Generative AI, and automatically syncs the verified data to a Firebase Firestore database.

---

## AI & Machine Learning Architecture

This project practically applies core Machine Learning concepts to solve a real-world problem:

- **Supervised Learning (Binary Classification):** The legitimacy engine (`classifier.py`) uses a trained Random Forest model. Supervised learning operates under guidance using labeled data. Specifically, this is a binary classification task, which sorts data into one of two distinct categories (e.g., "Legit" vs. "Scam").
- **Data Pre-processing:** The web scraper (`scraper.py`) cleans messy HTML tags into raw text before feeding it to the model. This addresses the "Garbage In, Garbage Out (GIGO)" principle, recognizing that poor-quality data leads to poor-quality predictions.
- **Scientific Computing Toolkit:** Built using industry-standard Python libraries for data analysis and model building, which makes Python the most popular programming language for machine learning.

## System Components

1. **`discover.py`**: Sitemap-based hub crawler that finds individual bursary postings and resolves each one's real outbound sponsor "apply" link (multi-threaded).
2. **`scraper.py`**: A BeautifulSoup4 web spider that securely extracts readable text from target URLs. Produces **dual text**: a clean version for the ML classifier and an annotated (`[DIRECT_LINK: ...]`) version for the LLM extractor. Guards against binary PDF links.
3. **`classifier.py`**: Loads `scam_classifier.joblib` to calculate a Scam Probability Score.

- *Score <= 0.30:* **Approved**
- *Score 0.31 - 0.60:* **Flagged for Review**
- *Score > 0.60:* **Rejected**

4. **`llm_extract.py`**: Uses the Google Gemini model (configurable, default `gemini-3.6-flash`) to extract unstructured text into a strict JSON schema. Includes retry/backoff, quota management, and a heuristic fallback application link.
5. **`deadline_utils.py`**: Fuzzy-parses deadline strings into timezone-aware datetimes, drops expired listings, and aligns with Firestore's native Timestamp schema.
6. **`firestore_client.py`**: Connects to the live Firebase database, stages AI results in `ai_bursaries` for human review, handles URL deduplication across both collections, and manages system timestamps.
7. **`ai_pipeline.py`**: The main orchestration script that ties all modules together with per-URL crash isolation.
8. **`dashboard.py`**: Streamlit UI for real-time monitoring and safe dry-run testing.
9. **`quota_tracker.py` / `logger_setup.py` / `progress_logger.py`**: Daily Gemini budget guard, dual-channel logging, and JSON run-event logging.

## Getting Started

### Prerequisites

- Python 3.11+
- A Google Gemini API Key
- A Firebase Service Account Private Key (`serviceAccountKey.json`)

### Installation

1. **Clone the repository:**

```bash
git clone https://github.com/MuziiIT/mzansi-ai-agent.git
cd mzansi-ai-agent
```

Create and activate a virtual environment:

```bash
# Windows
python -m venv venv
source venv/Scripts/activate

# macOS/Linux
python3 -m venv venv
source venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

### Configuration

Place your trained model (`scam_classifier.joblib`) into the root directory.

Place your Firebase credentials file (`serviceAccountKey.json`) into the root directory.

Create a `.env` file in the root directory and add your Gemini API key:

```javascript
GEMINI_API_KEY=your_actual_api_key_here
```

(Note: Both `.env` and `serviceAccountKey.json` are strictly ignored by Git to prevent credential leakage).

### Usage

**Testing (Dry-Run Mode)**

It is highly recommended to test new target URLs before pushing data to the live database. Set `DRY_RUN=true` in your `.env` (or use the Streamlit dashboard toggle) and run:

```bash
python ai_pipeline.py
```

This will print the AI's verdict, the scam score, and the generated JSON directly to your terminal without altering Firebase.

**Live Production**

Once you verify the JSON output is correct, set `DRY_RUN=false` and run the script. Approved/flagged items are staged in `ai_bursaries` for admin review — nothing reaches the public site until a human approves it.

Built for the BICT332 Group Project.

---

# Mzansi Bursaries AI Engine (RECAB) — Architecture & Roadmap

This technical document outlines the architecture, current implementation progress, component inventory, and future roadmap for the Mzansi Bursaries AI Engine, and appends the historical change log of pipeline fixes.

## 1. Project Overview & Architecture

The Mzansi Bursaries AI Engine is an autonomous pipeline designed to discover, vet, extract, and categorize South African bursary opportunities in real time. It eliminates manual link searching by crawling aggregator sitemaps, filtering out noise, running machine learning-based scam detection, extracting structured JSON via Gemini LLMs, and pushing verified listings to Google Cloud Firestore.

### End-to-End Pipeline Flow

- **Discovery (`discover.py`)**: Crawls aggregator sitemaps (e.g., `zabursaries.co.za`, `allbursaries.co.za`), applies depth/skip regex patterns, and concurrently resolves outbound direct sponsor application links using a multi-threaded worker pool.
- **Scraping (`scraper.py`)**: Fetches target pages, strips non-essential markup, guards against binary PDF links, and generates dual text versions: a clean text block for scam classification and an annotated text block (`[DIRECT_LINK: ...]`) for LLM link-extraction.
- **Classification (`classifier.py`)**: Computes a scam probability risk score using a trained machine learning model. System thresholds classify records into:
- **Approved**: Score <= 0.30
- **Flagged**: Score 0.31 - 0.60
- **Rejected**: Score > 0.60
- **Extraction (`llm_extract.py`)**: Sends text to the Gemini API with a strict JSON schema prompt to extract the bursary name, provider, description, fields of study, deadline text, and official direct application link.
- **Validation & Filtering (`deadline_utils.py`)**: Parses human-readable deadline strings into timezone-aware datetimes and drops expired opportunities to prevent publishing stale listings.
- **Storage (`firestore_client.py`)**: Pushes validated structured JSON records with native Firestore Timestamp fields into the staging collection.

## 2. File Inventory & Component Status

| Component | File | Status | Description |
| --- | --- | --- | --- |
| Discovery | `discover.py` | Completed | Sitemap-based discovery crawler with multi-threaded outbound link resolution. |
| Scraping | `scraper.py` | Completed | Dual-text extraction scraper (classifier vs. LLM) with PDF and junk-tag guards. |
| Classification | `classifier.py` | Completed | ML model interface returning scam probability risk scores. |
| Extraction | `llm_extract.py` | Completed | Link-aware Gemini structured JSON extractor with retry logic and quota management. |
| Validation | `deadline_utils.py` | Completed | Fuzzy date parsing, expiry checking, and Firestore Timestamp alignment. |
| Orchestrator | `ai_pipeline.py` | Completed | Main orchestrator managing batch processing, crash isolation, and logging. |
| Configuration | `config.py` | Completed | Centralized settings manager with fail-fast secret validation. |
| Quota Manager | `quota_tracker.py` | Completed | Local daily API budget manager to prevent hitting provider rate limits. |
| Logging | `logger_setup.py` | Completed | Dual-channel logger writing to console and persistent files (`logs/pipeline.log`). |
| Dashboard | `dashboard.py` | Completed | Local Streamlit UI for real-time monitoring and safe dry-run testing. |
| Tests | `test_deadline_utils.py` | Completed | Comprehensive unit test suite (all 8 tests passing). |
| Git Ignore | `.gitignore` | Completed | Protects sensitive keys (`serviceAccountKey.json`, `.env`) and local state files. |

## 3. Security & Operational Hardening

- **Credential Protection**: Following an early-stage service account key exposure, credentials have been revoked, regenerated via the Firebase Console, and bound strictly to `.gitignore` to prevent repository leakage.
- **Database Safety Isolation**: A `DRY_RUN` configuration flag enables safe testing via the Streamlit dashboard (`dashboard.py`) and terminal runs without writing to production Firestore collections.
- **Human-in-the-loop Publishing**: AI output is staged in `ai_bursaries`, never written straight to the public `bursaries` collection. An admin approves/rejects before anything goes live.
- **Quota Management**: Integrated local budgeting tracking (`quota_tracker.py`) paired with an optimized model selection ensures daily API limits are respected.

## 4. Teammate Reference: AI Firestore Schema & Admin Requirements

### The Collections (Where to Look)

| Collection | Purpose |
| --- | --- |
| `ai_bursaries` | **Staging collection.** Your AI Review page fetches all data only from here. |
| `bursaries` | **Live, public-facing collection.** The AI pipeline reads this to prevent duplicates, but never writes to it. |

### The Split-Screen Logic (The `status` Field)

When rendering the two columns on the Admin page, split documents based on the `status` field:

| Column | Query |
| --- | --- |
| **Left Column** (Approved by AI) | `status == "legit"` *(Note: Python maps the AI's "approved" verdict to `"legit"` in the DB)* |
| **Right Column** (Needs Review) | `status == "flagged"` |

> **Rejected items** never make it to Firestore; they are logged to a local CSV file, so you won't see them in the DB.

### The Document Schema (Available Fields for HTML)

Every document in `ai_bursaries` contains these exact keys for UI cards:

| Field | Description |
| --- | --- |
| `name` | The bursary title. |
| `provider` | The sponsor/company name. |
| `description` | The extracted text description. |
| `field` | The fields of study. |
| `link` | The direct application URL. |
| `deadline_text` | Original human-readable date string (e.g., `"31 August 2026"`). |
| `deadline` | Native Firestore Timestamp object. |
| `source_url` | The aggregator page where the AI found this listing. |
| `scam_score` | Float number (e.g., `0.2867`) representing the AI's risk assessment. |
| `createdAt` | Native Firestore Server Timestamp. |

### Admin Button Actions (JS/Backend Requirements)

| Button | Action |
| --- | --- |
| **Approve** | Copy the full document from `ai_bursaries` into `bursaries`, then delete the original from `ai_bursaries`. |
| **Reject** | Permanently delete the document from `ai_bursaries`. |

## 5. Roadmap & Pending Implementation Items

- **Flask Admin Integration**: Build and integrate the AI Flagged Review tab inside the admin panel (`admin.html`) so human moderators can review, approve, or reject borderline listings.
- **Public Service Query Filtering**: Update `bursaries_service.py` data queries to restrict public-facing views strictly to records where `status == "approved"` (or `"legit"`).
- **Legacy Document Strategy**: Backfill pre-AI legacy Firestore documents that lack a `status` field (default `"legit"`), or update queries to treat missing status as active.
- **Production Automation**: Configure Windows Task Scheduler or a cron job to handle automated nightly unattended runs.

---

# Technical Change Log (fix/deadline-timestamp-conversion session)

This log summarizes the debugging, fixes, and enhancements made to the scraping and AI validation pipeline in the session that produced the `fix/deadline-timestamp-conversion` branch. Items marked **[ported]** have been merged into the main pipeline; items marked **[superseded]** were later implemented in a stronger form on the Secure branch.

## 1. Background

The system crawls bursary "directory" sites (e.g. `zabursaries.co.za`, `mybursaries.com`) to discover individual bursary postings, then follows each posting to find the **real, official application link** offered by the actual funding provider (a bank, corporate sponsor, government department, etc.) — not the directory site itself.

Once a link is found, it's run through the pipeline:

```javascript
discover.py → scraper.py → classifier.py (scam_classifier.joblib) → llm_extract.py (Gemini) → firestore_client.py
```

## 2. `scraper.py` / discovery — filter fixes

### 2.1 Expanded CTA keywords **[ported into `discover.py` + `llm_extract.py`]**

The original keyword list only matched `"apply"`, `"apply now"`, `"register"`. Real pages used different wording: `"Application link portal"` (Sasol Bursary) and `"complete an online application form"` (Old Mutual, mid-sentence, not a button). Fixed by expanding keywords to include `"application"`, `"application form"`, `"application link"`, `"application portal"`, `"online application"`, `"portal"`, verified against real fetched HTML.

### 2.2 `RELEVANT_PATH` regex — substring bug **[ported into `discover.py` KEYWORD_PATTERN]**

The original regex had no word boundaries, so `"fund"` matched inside **"Fundi"** (a sponsor/platform brand), pulling in an unrelated page. Fixed with word-boundaried patterns.

### 2.3 `GUIDE_ARTICLE_PATTERN` — guide-article blacklist **[ported into `discover.py`]**

Directory sites publish SEO blog articles ("Where To Find Economics And Business Science Bursaries", "Your Bursary Guide") that legitimately contain "bursary". Added a phrase blacklist to skip guide/how-to content.

### 2.4 URL path-depth filter **[superseded]**

Single-segment root pages (`/fundi/`, `/nsfas/`) are sitewide branding/info pages. Secure branch's `_is_valid_bursary_path()` already requires >= 2 path segments.

## 3. Fallback application link **[superseded]**

`llm_extract.extract_fields()` gained a `fallback_link` argument so an empty LLM `"link"` doesn't silently drop the URL. The Secure branch implements this more robustly as `_pick_fallback_link(direct_links)`, which also strips aggregator domains.

## 4. Firestore schema alignment — deadline as Timestamp **[superseded]**

The LLM returned `deadline` as a plain string while the live schema uses a Firestore **Timestamp**. The fix branch proposed parsing with `dateutil` inside `push_bursary`. The Secure branch ships the stronger version: `deadline_utils.deadline_to_timestamp()` (with a 2099 sentinel for rolling deadlines so they still pass "future deadline" queries) plus an `is_expired()` gate in the pipeline that drops stale listings before they are ever staged.

## 5. Dependency updates

- `duckduckgo_search` → `ddgs` rename handled upstream **[superseded — `discover.py` replaced search-based discovery with free sitemap crawling]**.
- `python-dateutil` and `lxml` **[ported into `requirements.txt`]**. Note: Secure branch's own `deadline_utils.py` imports `dateutil` but its requirements.txt omitted it — a latent crash for fresh installs, now fixed.

## 6. Verification performed (fix branch session)

All fixes were tested against real, live-fetched HTML from `mybursaries.com`:

- `https://mybursaries.com/` — only genuine bursary posts survive the filter (Sasol, Old Mutual); Coca-Cola learnership, pagination, tag and category links correctly excluded.
- `https://mybursaries.com/post/sasol-bursary-2027.html` — correctly finds `https://www.sasolbursaries.com/portal/register/` from anchor text "Application link portal".
- `https://mybursaries.com/post/old-mutual-accounting-bursary-2027.html` — correctly finds the Workday application URL from an inline sentence link, not a button.

A synthetic mock replicating `zabursaries.co.za`'s structure (branding suffix "Bursaries Portal", `/fundi/` sponsor page, guide articles) was used to isolate the substring-matching bug and confirm the path-depth fix.

## 7. Outstanding / not yet done

- **`field` schema drift**: earlier prompt drafts showed `fields_of_study` as an array, but the live schema uses a single string. Confirm what the Flask front-end expects before the next LLM prompt revision.
- **Deep-crawl cost**: fetching every detail page on a directory's listing page costs N+1 requests per site; `DEFAULT_LISTING_LIMIT=150` caps this but there is no per-site cap.
- **Discovery-layer alternatives (RSS/category-queue/Scrapy)**: discussed, not implemented.