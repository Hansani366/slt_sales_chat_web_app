"""Every setting of the API. Each one is read once here with its default.

A new setting must also go in sample.env at the repo root. Other modules use
`config.NAME` (not `from config import NAME`) so tests can change a value.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# Local runs start in backend/. So read backend/.env and then the root .env.
load_dotenv(Path.cwd() / ".env")
load_dotenv(Path.cwd().parent / ".env")


def env(name: str, default: str = "") -> str:
    value = os.getenv(name, default)
    return value.strip().strip('"').strip("'")


def env_int(name: str, default: int) -> int:
    return int(env(name, str(default)))


def env_float(name: str, default: float) -> float:
    return float(env(name, str(default)))


def env_bool(name: str, default: bool) -> bool:
    return env(name, "true" if default else "false").lower() in ("1", "true", "yes")


def env_list(name: str, default: str) -> list[str]:
    return [item.strip() for item in env(name, default).split(",") if item.strip()]


# ---------- App ----------
APP_URL = env("APP_URL", "http://localhost:3000")  # used in password reset links
TIMEZONE = env("TIMEZONE", "Asia/Colombo")  # the day of the daily cost record
LOG_LEVEL = env("LOG_LEVEL", "INFO")

# ---------- Database ----------
DATABASE_URL = env("DATABASE_URL", "postgresql+psycopg://slt_chat:change-me@localhost:5432/slt_chat")

# ---------- Login (FR-001 to FR-006) ----------
JWT_SECRET = env("JWT_SECRET")
SESSION_IDLE_MINUTES = env_int("SESSION_IDLE_MINUTES", 30)  # FR-006
COOKIE_SECURE = env_bool("COOKIE_SECURE", True)  # false only for local http runs
RESET_TOKEN_MINUTES = env_int("RESET_TOKEN_MINUTES", 60)
LOGIN_TRIES_PER_MINUTE = env_int("LOGIN_TRIES_PER_MINUTE", 10)

# ---------- Email (FR-005) ----------
EMAIL_PROVIDER = env("EMAIL_PROVIDER", "console")  # console or smtp
EMAIL_FROM = env("EMAIL_FROM", "SLT Sales Chat <no-reply@example.lk>")
SMTP_HOST = env("SMTP_HOST")
SMTP_PORT = env_int("SMTP_PORT", 587)
SMTP_USER = env("SMTP_USER")
SMTP_PASSWORD = env("SMTP_PASSWORD")

# ---------- LLM (Google Gemini API) ----------
GOOGLE_API_KEY = env("GOOGLE_API_KEY")
ANSWER_MODEL = env("ANSWER_MODEL", "gemini-3.5-flash-lite")
ROUTER_MODEL = env("ROUTER_MODEL", "gemini-3.5-flash-lite")
# USD for 1 million tokens. Check the Gemini API pricing page before a release.
ANSWER_PRICE_IN = env_float("ANSWER_PRICE_IN", 0.30)
ANSWER_PRICE_OUT = env_float("ANSWER_PRICE_OUT", 2.50)
ROUTER_PRICE_IN = env_float("ROUTER_PRICE_IN", 0.30)
ROUTER_PRICE_OUT = env_float("ROUTER_PRICE_OUT", 2.50)
LLM_TIMEOUT_S = env_float("LLM_TIMEOUT_S", 30)
MAX_OUTPUT_TOKENS = env_int("MAX_OUTPUT_TOKENS", 700)
HISTORY_LIMIT = env_int("HISTORY_LIMIT", 6)  # messages sent to the LLM (diary week 13)
MAX_QUESTION_CHARS = env_int("MAX_QUESTION_CHARS", 2000)

# ---------- Cost and abuse limits (ISD-011 and ISD-012) ----------
MESSAGES_PER_MINUTE = env_int("MESSAGES_PER_MINUTE", 20)
DAILY_COST_LIMIT_USD = env_float("DAILY_COST_LIMIT_USD", 5.0)  # 0 turns the app limit off

# ---------- RAG ----------
EMBEDDING_MODEL = env("EMBEDDING_MODEL", "gemini-embedding-001")  # Gemini API, the same key as the LLM
EMBEDDING_DIM = 1024  # output_dimensionality of the model. The chunks table depends on it.
EMBED_BATCH = env_int("EMBED_BATCH", 100)  # the Gemini API takes at most 100 texts in one call
EMBEDDING_TIMEOUT_S = env_float("EMBEDDING_TIMEOUT_S", 60)
CHUNK_MAX_TOKENS = env_int("CHUNK_MAX_TOKENS", 800)  # FR-030
CHUNK_OVERLAP_TOKENS = env_int("CHUNK_OVERLAP_TOKENS", 100)
TOP_K = env_int("TOP_K", 5)
# Chunks further than this cosine distance do not count. When none is close
# enough the agent says "I don't know" and does not call the LLM (FR-010).
MAX_DISTANCE = env_float("MAX_DISTANCE", 0.40)
UPLOAD_MAX_MB = env_int("UPLOAD_MAX_MB", 20)

# ---------- Website scraper (FR-038 to FR-046) ----------
SCRAPER_SITE = env("SCRAPER_SITE", "https://www.slt.lk")
SCRAPER_START_PATH = env("SCRAPER_START_PATH", "/en/business")
SCRAPER_EXTRA_PAGES = env_list("SCRAPER_EXTRA_PAGES", "/en/Cyber%20Security")
SCRAPER_DELAY_S = env_float("SCRAPER_DELAY_S", 2.0)  # FR-040: at least 2 seconds
SCRAPER_MAX_PAGES = env_int("SCRAPER_MAX_PAGES", 300)  # FR-046
SCRAPER_MIN_WORDS = env_int("SCRAPER_MIN_WORDS", 50)  # FR-045
SCRAPER_USER_AGENT = env(
    "SCRAPER_USER_AGENT",
    "CybergateSLTSalesChatBot/1.0 (Cybergate Services; SLT Sales Chat knowledge base)",
)
