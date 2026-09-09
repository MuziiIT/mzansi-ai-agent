"""
config.py — centralized configuration for the Mzansi Bursaries AI pipeline.
"""

import os
import sys
from dotenv import load_dotenv

load_dotenv()


def _require(value, name: str, hint: str):
    if not value:
        print(f"[CONFIG ERROR] Missing required setting: {name}")
        print(f"  {hint}")
        sys.exit(1)
    return value


# --- Required secrets ------------------------------------------------------

GEMINI_API_KEY = _require(
    os.getenv("GEMINI_API_KEY"),
    "GEMINI_API_KEY",
    "Set this in your .env file: GEMINI_API_KEY=your-key-here",
)

SERVICE_ACCOUNT_PATH = os.getenv("SERVICE_ACCOUNT_PATH", "serviceAccountKey.json")
if not os.path.isfile(SERVICE_ACCOUNT_PATH):
    print(f"[CONFIG ERROR] Firebase service account file not found: {SERVICE_ACCOUNT_PATH}")
    print("  Download a fresh key from Firebase Console -> Project Settings -> Service Accounts")
    sys.exit(1)

# --- Classifier thresholds --------------------------------------------------

APPROVED_MAX = float(os.getenv("APPROVED_MAX", "0.30"))
FLAGGED_MAX = float(os.getenv("FLAGGED_MAX", "0.60"))

# --- Discovery settings ------------------------------------------------------

HUB_URLS = [
    "https://allbursaries.co.za/",
    "https://www.zabursaries.co.za/",
    "https://mybursaries.com/",
]
DEFAULT_LISTING_LIMIT = int(os.getenv("DEFAULT_LISTING_LIMIT", "150"))
RESOLVE_WORKERS = int(os.getenv("RESOLVE_WORKERS", "8"))

# --- Pipeline mode -----------------------------------------------------------
# SAFE BY DEFAULT: if DRY_RUN is not set at all in .env, this now defaults
# to True (no Firestore writes). You must explicitly set DRY_RUN=false in
# .env, OR pass --live on the command line, to actually push to production.
DRY_RUN = os.getenv("DRY_RUN", "true").strip().lower() == "true"

# --- Gemini model + quota safety --------------------------------------------

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.6-flash")
GEMINI_DAILY_REQUEST_BUDGET = int(os.getenv("GEMINI_DAILY_REQUEST_BUDGET", "18"))

# --- Logging -----------------------------------------------------------------

LOG_DIR = os.getenv("LOG_DIR", "logs")
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")