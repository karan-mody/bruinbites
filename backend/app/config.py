"""Runtime configuration, read from environment variables."""

import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BACKEND_DIR / "data"

# SQLite by default for local development. Point this at Postgres in production,
# e.g. postgresql+psycopg://user:pass@host/dbname
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BACKEND_DIR / 'bruinbites.db'}")

# Comma-separated list of origins allowed to call the API (the Vite dev server by default).
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]

PROTEIN_ESTIMATES_PATH = DATA_DIR / "protein_estimates.json"

# Used to hash verification codes and session tokens. Set a long random value in production.
SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-secret-change-me")

# How verification emails are sent: "console" prints the code to the server log (local
# development), "resend" sends a real email through https://resend.com.
EMAIL_BACKEND = os.getenv("EMAIL_BACKEND", "console")
RESEND_API_KEY = os.getenv("RESEND_API_KEY", "")
EMAIL_FROM = os.getenv("EMAIL_FROM", "BruinBites <verify@bruinbites.dev>")
