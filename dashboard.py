import streamlit as st
import json
import time
from scraper import scrape_bursary_page
from classifier import get_scam_probability, get_verdict
from llm_extract import extract_fields

st.set_page_config(page_title="Mzansi AI Agent", page_icon="🤖", layout="centered")

st.title("Mzansi Bursaries AI Agent 🤖")
st.markdown("An autonomous pipeline for scraping, ML vetting, and structuring educational grants.")

st.divider()

# Input area
target_url = st.text_input("Enter a Bursary URL to process:")

if st.button("Execute Pipeline", type="primary"):
    if not target_url:
        st.error("Please enter a valid URL.")
    else:
        # Step 1: Scraper
        with st.status("Scraping website...", expanded=True) as status:
            try:
                scraped = scrape_bursary_page(target_url)
                st.write(f"Extracted {len(scraped['raw_text'])} characters of raw text.")
                status.update(label="Scraping complete!", state="complete", expanded=False)
            except Exception as e:
                st.error(f"Scrape failed: {e}")
                st.stop()
                
        # Step 2: ML Classifier
        with st.status("Running Random Forest Classifier...", expanded=True) as status:
            time.sleep(1) # Small delay for visual effect
            score = get_scam_probability(scraped["raw_text"])
            verdict = get_verdict(score)
            
            st.metric(label="Scam Probability Score", value=f"{score:.4f}")
            
            if verdict == "approved":
                st.success(f"Verdict: {verdict.upper()}")
            elif verdict == "flagged":
                st.warning(f"Verdict: {verdict.upper()}")
            else:
                st.error(f"Verdict: {verdict.upper()}")
                
            status.update(label="ML Vetting complete!", state="complete", expanded=False)
            
        # Step 3: LLM Extraction
        if verdict != "rejected":
            with st.status("Extracting structured fields with Gemini...", expanded=True) as status:
                structured_data = extract_fields(scraped["raw_text"])
                st.json(structured_data)
                status.update(label="JSON Extraction complete!", state="complete", expanded=False)
