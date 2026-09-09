"""
ai_pipeline.py — the single source of truth for processing one bursary URL
(scrape -> classify -> extract -> publish).

process_one_url() is the shared engine: both the headless CLI run
(run_pipeline, below) AND dashboard.py call this exact same function.
Nothing about the actual pipeline logic should ever be duplicated in
dashboard.py again -- the dashboard's job is ONLY to render the outcome
dict this function returns, not to re-decide what happens at each step.
"""

import argparse

import config
from logger_setup import logger
from scraper import scrape_bursary_page, UnsupportedContentError
from classifier import get_scam_probability, get_verdict
from llm_extract import extract_fields
from firestore_client import bursary_exists, push_bursary, log_rejected
from discover import discover_urls
from progress_logger import start_run, log_event, finish_run
from deadline_utils import is_expired
import quota_tracker


def process_one_url(url: str, dry_run: bool) -> dict:
    """
    Runs one URL through the full pipeline and returns a result dict
    describing exactly what happened, so any caller (CLI or Streamlit UI)
    can render/log it without re-implementing any of this logic:

        {
          "url": str,
          "outcome": "duplicate" | "unsupported" | "scrape_failed" |
                     "rejected" | "quota_exhausted" | "extraction_failed" |
                     "expired" | "published" | "dry_run",
          "score": float | None,
          "verdict": "approved" | "flagged" | "rejected" | None,
          "structured": dict | None,   # Gemini's extracted fields, if reached
          "doc_id": str | None,        # Firestore doc ID, only if published
          "error": str | None,         # human-readable error, if any
          "deadline_text": str | None,
        }
    """
    result = {
        "url": url, "outcome": None, "score": None, "verdict": None,
        "structured": None, "doc_id": None, "error": None, "deadline_text": None,
    }

    if not dry_run and bursary_exists(url):
        logger.info(f"Skipping duplicate URL: {url}")
        log_event("skip", f"Duplicate, already in Firestore: {url}", status="info")
        result["outcome"] = "duplicate"
        return result

    try:
        log_event("scrape", f"Scraping: {url}")
        scraped = scrape_bursary_page(url)
        log_event("scrape", f"Scraped OK: {url}", status="success")
    except UnsupportedContentError as e:
        logger.warning(f"Skipping unsupported content at {url}: {e}")
        log_event("scrape", f"Unsupported content, skipped: {e}", status="warning")
        result["outcome"] = "unsupported"
        result["error"] = str(e)
        return result
    except Exception as e:
        logger.error(f"Scrape failed for {url}: {e}")
        log_event("scrape", f"Scrape failed for {url}: {e}", status="error")
        result["outcome"] = "scrape_failed"
        result["error"] = str(e)
        return result

    score = get_scam_probability(scraped["raw_text"])
    verdict = get_verdict(score)
    result["score"] = score
    result["verdict"] = verdict
    log_event("classify", f"Score {score:.4f} -> {verdict}", status="info",
               data={"url": url, "score": score, "verdict": verdict})

    if verdict == "rejected":
        if not dry_run:
            log_rejected(scraped, score)
        logger.info(f"REJECTED (score {score:.4f}): {url}")
        log_event("reject", f"Rejected (score {score:.4f}): {url}", status="warning",
                   data={"url": url, "score": score})
        result["outcome"] = "rejected"
        return result

    if not quota_tracker.has_budget():
        logger.warning(f"Gemini daily quota budget exhausted, skipping remaining "
                        f"extraction for: {url}")
        log_event("extract", f"Quota budget exhausted, skipped: {url}", status="warning")
        result["outcome"] = "quota_exhausted"
        return result

    log_event("extract", f"Extracting structured fields: {url}")
    structured = extract_fields(scraped["annotated_text"], scraped.get("direct_links", []))
    result["structured"] = structured

    if not structured.get("name"):
        logger.warning(f"Extraction produced no name, skipping publish: {url}")
        log_event("extract", f"Extraction incomplete (no name found), skipped: {url}",
                   status="warning", data={"url": url})
        result["outcome"] = "extraction_failed"
        return result

    log_event("extract", f"Extracted: {structured.get('name', url)}", status="success")

    deadline_text = structured.get("deadline", "")
    result["deadline_text"] = deadline_text
    if is_expired(deadline_text):
        logger.info(f"Deadline already passed ({deadline_text}), skipping publish: {url}")
        log_event("extract", f"Expired deadline ({deadline_text}), skipped: {url}",
                   status="warning", data={"url": url, "deadline": deadline_text})
        result["outcome"] = "expired"
        return result

    if dry_run:
        logger.info(f"[DRY RUN] Would publish as {verdict} (score {score:.4f}): "
                    f"{structured.get('name')}")
        log_event("publish", f"[DRY RUN] Would publish as {verdict}: {structured.get('name')}",
                   status="info")
        result["outcome"] = "dry_run"
        return result

    doc_id = push_bursary(structured, verdict, score, url)
    logger.info(f"{verdict.upper()} — pushed to DB (ID: {doc_id}). "
                f"Score ({score:.4f}): {structured.get('name')}")
    log_event("publish", f"Pushed as {verdict}: {structured.get('name')}", status="success",
               data={"doc_id": doc_id, "name": structured.get("name"), "verdict": verdict,
                     "score": score, "url": url})
    result["outcome"] = "published"
    result["doc_id"] = doc_id
    return result


def run_pipeline(dry_run: bool):
    """Headless/terminal entry point. Discovers URLs, then processes each
    one via process_one_url() -- the SAME function dashboard.py calls."""
    start_run()
    mode = "DRY RUN (no Firestore writes)" if dry_run else "LIVE (will push to Firestore)"
    logger.info(f"Pipeline run started [{mode}], "
                f"Gemini budget remaining today: {quota_tracker.remaining()}")

    log_event("discover", "Starting discovery run")
    target_urls = discover_urls()

    if not target_urls:
        logger.info("No new bursaries found this run.")
        log_event("discover", "No new bursaries found this run", status="info")
        finish_run()
        return

    processed = 0
    failed = 0

    for url in target_urls:
        try:
            process_one_url(url, dry_run)
            processed += 1
        except Exception as e:
            failed += 1
            logger.error(f"Unexpected error processing {url}, skipping and continuing: {e}",
                         exc_info=True)
            log_event("error", f"Unexpected error on {url}: {e}", status="error", data={"url": url})

    logger.info(f"Pipeline run finished [{mode}]. {processed} URLs processed, {failed} hit "
                f"unexpected errors. Gemini budget remaining today: {quota_tracker.remaining()}")
    finish_run()


def _parse_args():
    parser = argparse.ArgumentParser(
        description="Mzansi Bursaries AI pipeline: discover, classify, and publish bursaries."
    )
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--live", action="store_true",
        help="Force LIVE mode for this run (pushes to Firestore), overriding .env's DRY_RUN.",
    )
    mode_group.add_argument(
        "--dry-run", action="store_true",
        help="Force DRY RUN for this run (no Firestore writes), overriding .env's DRY_RUN.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    if args.live:
        effective_dry_run = False
    elif args.dry_run:
        effective_dry_run = True
    else:
        effective_dry_run = config.DRY_RUN

    run_pipeline(effective_dry_run)