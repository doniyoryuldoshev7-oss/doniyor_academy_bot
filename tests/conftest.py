"""Testlar uchun umumiy sozlamalar.

Bazali testlar TEST_DATABASE_URL (PostgreSQL) berilganda ishlaydi;
GitHub tekshiruvida bu alohida bo'sh test bazasi. Jonli bazaga hech qachon ulanmaydi.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

os.environ.setdefault("BOT_TOKEN", "123456:TEST")
os.environ.setdefault("ADMIN_IDS", "1")
os.environ.setdefault("WEB_APP_URL", "http://localhost")
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or "postgresql://test:test@localhost:5432/test"
