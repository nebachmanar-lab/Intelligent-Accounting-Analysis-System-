import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = BASE_DIR / "storage"
INVOICE_DIR = UPLOAD_DIR / "invoices"
STATEMENT_DIR = UPLOAD_DIR / "statements"

for d in [INVOICE_DIR, STATEMENT_DIR]:
    d.mkdir(parents=True, exist_ok=True)


DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./easycompta.db")  # Par défaut SQLite ; changez pour PostgreSQL si besoin