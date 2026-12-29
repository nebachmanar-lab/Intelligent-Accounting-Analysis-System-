# Intelligent Accounting Analysis System

A web application that reads invoices and bank statements, extracts their data and flags inconsistencies.

## How it works

```text
Upload (PDF or image) -> text extraction / OCR -> parsing -> anomaly checks -> database -> web interface
```

## Anomaly checks (rule-based)

| Document | Checks |
|---|---|
| Invoice | total equals net + VAT, no negative amounts, valid date, invoice number present |
| Bank statement | no negative debit or credit, suspicious negative balance, valid date |

## Features

- Upload, edit and bulk delete invoices and statements
- Text extraction with PyPDF2 and Tesseract
- SQLite by default, or another database through `DATABASE_URL`

**Stack:** FastAPI, SQLAlchemy, Pydantic, HTML, CSS, JavaScript

## Main files

| File | Role |
|---|---|
| `api.py` | Endpoints |
| `document_reader.py` | Extraction and parsing |
| `anomaly_model.py` | Anomaly rules |
| `services.py`, `db.py`, `schemas.py` | Data layer |

## Status

The files are in one folder, while the code imports `app.` and `ai.` packages. That structure must be restored before the project can run.
