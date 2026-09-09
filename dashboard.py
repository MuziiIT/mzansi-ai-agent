"""
dashboard.py — Streamlit UI for the Mzansi Bursaries AI agent.

This file does NOT re-implement any pipeline logic. Every URL is processed
by calling ai_pipeline.process_one_url() -- the exact same function the
headless `python ai_pipeline.py` run uses. This file's only job is to
render the outcome dict that function returns. If the pipeline's actual
behavior ever changes, it only needs to change in ai_pipeline.py -- this
dashboard automatically stays in sync.
"""

import streamlit as st

from ai_pipeline import process_one_url
from discover import discover_urls
from progress_logger import start_run, log_event, finish_run

st.set_page_config(
    page_title="Mzansi AI Bursary Agent - Real-Time Monitor",
    page_icon="🤖",
    layout="wide"
)

st.title("🤖 Mzansi AI Agent — Autonomous Pipeline Dashboard")
st.caption("Real-time discovery, scam screening, and direct application link extraction.")

# --- Sidebar ---------------------------------------------------------
st.sidebar.header("Pipeline Controls")
dry_run_toggle = st.sidebar.toggle("DRY RUN MODE (Safe — No DB Writes)", value=True)
max_url_limit = st.sidebar.slider("Max URLs to process for test", min_value=1, max_value=20, value=5)

if dry_run_toggle:
    st.sidebar.info("🔒 SAFE MODE ACTIVE: nothing is written to Firebase.")
else:
    st.sidebar.warning("⚠️ LIVE MODE: approved/flagged items WILL be pushed to Firestore.")

st.sidebar.caption(
    "Every run — dry or live — also writes to pipeline_run_log.json, "
    "so live_dashboard.html shows the same run if you have it open."
)

# --- Outcome -> UI rendering (display-only, no pipeline decisions here) ---

OUTCOME_LABELS = {
    "duplicate": ("ℹ️", "Already in Firestore — skipped."),
    "unsupported": ("⚠️", "Unsupported content on this page — skipped."),
    "scrape_failed": ("❌", "Scraping failed."),
    "rejected": ("🚫", "Rejected by the scam classifier."),
    "quota_exhausted": ("⏳", "Gemini daily quota exhausted — skipped."),
    "extraction_failed": ("⚠️", "Extraction produced no usable data — skipped."),
    "expired": ("📅", "Deadline already passed — skipped."),
    "dry_run": ("🔒", "Dry run — not written to Firestore."),
    "published": ("✅", "Published to Firestore."),
}


def render_result(container, result: dict):
    outcome = result["outcome"]
    icon, label = OUTCOME_LABELS.get(outcome, ("❓", outcome))

    if result["score"] is not None:
        verdict = result["verdict"]
        score = result["score"]
        if verdict == "approved":
            container.success(f"Verdict: **APPROVED** | Scam Score: `{score:.4f}`")
        elif verdict == "flagged":
            container.warning(f"Verdict: **FLAGGED FOR REVIEW** | Scam Score: `{score:.4f}`")
        else:
            container.error(f"Verdict: **REJECTED** | Scam Score: `{score:.4f}`")

    if outcome == "scrape_failed":
        container.error(f"{icon} {label} ({result.get('error')})")
        return
    if outcome in ("duplicate", "unsupported", "quota_exhausted"):
        container.info(f"{icon} {label}")
        return
    if outcome == "extraction_failed":
        container.error(f"{icon} {label}")
        return
    if outcome == "expired":
        container.warning(f"{icon} {label} (deadline: {result.get('deadline_text')})")
        return

    structured = result.get("structured")
    if structured:
        _render_bursary_card(container, structured, result["url"])

    if outcome == "dry_run":
        container.caption(f"{icon} {label}")
    elif outcome == "published":
        container.caption(f"{icon} {label} — doc ID `{result.get('doc_id')}`")


def _render_bursary_card(container, structured: dict, source_url: str):
    """Readable, labeled view of one extracted bursary -- name, provider,
    deadline and field up top, description below, both links clearly
    separated (the original page we scraped vs. the real place to apply)."""
    name = structured.get("name") or "(no name extracted)"
    provider = structured.get("provider") or "Unknown provider"
    field = structured.get("field") or "Not specified"
    deadline = structured.get("deadline") or "Not specified"
    description = structured.get("description") or "No description extracted."
    apply_link = structured.get("link", "")

    container.markdown("#### 🎓 " + name)

    info_col1, info_col2, info_col3 = container.columns(3)
    info_col1.markdown(f"**🏢 Provider**\n\n{provider}")
    info_col2.markdown(f"**📚 Field of Study**\n\n{field}")
    info_col3.markdown(f"**📅 Deadline**\n\n{deadline}")

    container.markdown("**📝 Description**")
    container.markdown(f"> {description}")

    link_col1, link_col2 = container.columns(2)
    link_col1.markdown("**🔗 Source Page (where we found it)**")
    link_col1.markdown(f"[{source_url}]({source_url})")
    link_col2.markdown("**🎯 Application Link (where a student should apply)**")
    if apply_link:
        display_link = apply_link if apply_link.startswith("http") else "https://" + apply_link
        link_col2.markdown(f"[{apply_link}]({display_link})")
    else:
        link_col2.caption("⚠️ Not found on source page — needs manual review before publishing.")

    with container.expander("Raw extracted JSON"):
        container.json(structured)


# --- Main run ----------------------------------------------------------
if st.button("🚀 Run Pipeline", type="primary"):
    st.divider()
    start_run()
    log_event("discover", "Streamlit run started",
               data={"dry_run": dry_run_toggle, "limit": max_url_limit})

    with st.spinner("Crawling aggregator hubs for fresh bursary links..."):
        discovered_urls = discover_urls(skip_existing=not dry_run_toggle)

    if not discovered_urls:
        st.warning("No new bursaries found on configured hub pages.")
        log_event("discover", "No new bursaries found this run", status="info")
        finish_run()
    else:
        st.success(f"Discovered {len(discovered_urls)} candidate URLs! Processing top {max_url_limit}...")
        test_batch = discovered_urls[:max_url_limit]

        col1, col2, col3, col4 = st.columns(4)
        approved_metric = col1.empty()
        flagged_metric = col2.empty()
        rejected_metric = col3.empty()
        processed_metric = col4.empty()

        counts = {"approved": 0, "flagged": 0, "rejected": 0, "total": 0}
        approved_metric.metric("Approved", counts["approved"])
        flagged_metric.metric("Flagged", counts["flagged"])
        rejected_metric.metric("Rejected", counts["rejected"])
        processed_metric.metric("Total Processed", counts["total"])

        for idx, url in enumerate(test_batch):
            st.markdown(f"### 📍 Item {idx+1}: `{url}`")

            with st.status(f"Processing URL {idx+1}/{len(test_batch)}...", expanded=True) as status:
                # The ENTIRE scrape -> classify -> extract -> publish chain
                # happens inside this one call. Nothing is duplicated here.
                result = process_one_url(url, dry_run=dry_run_toggle)
                render_result(st, result)

                if result["verdict"]:
                    counts[result["verdict"]] += 1
                    counts["total"] += 1
                    label_state = "complete" if result["outcome"] in ("published", "dry_run", "rejected") else "error"
                    status.update(
                        label=f"Done: {result['verdict'].upper()} ({result['score']:.4f})",
                        state=label_state, expanded=(label_state == "error"),
                    )
                else:
                    status.update(label=f"Skipped: {result['outcome']}", state="error", expanded=True)

            approved_metric.metric("Approved", counts["approved"])
            flagged_metric.metric("Flagged", counts["flagged"])
            rejected_metric.metric("Rejected", counts["rejected"])
            processed_metric.metric("Total Processed", counts["total"])
            st.divider()

        finish_run()
        st.info("Run complete. See pipeline_run_log.json / live_dashboard.html for the full event log.")