from sqlalchemy import create_engine, Column, Integer, String, Float, Date, DateTime, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime

from .config import DATABASE_URL

# ---------- Moteur et session ----------
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

# ---------- Modèle Facture ----------
class Invoice(Base):
    __tablename__ = "invoices"

    id = Column(Integer, primary_key=True, index=True)
    date = Column(Date, nullable=False)
    invoice_number = Column(String, nullable=False)
    client = Column(String, nullable=True)
    supplier = Column(String, nullable=True)
    invoice_type = Column(String, nullable=True)
    ht = Column(Float, default=0.0)
    tva = Column(Float, default=0.0)
    ttc = Column(Float, default=0.0)
    file_path = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

# ---------- Modèle Relevé Bancaire ----------
class BankStatement(Base):
    __tablename__ = "bank_statements"

    id = Column(Integer, primary_key=True, index=True)
    date = Column(Date, nullable=False)
    description = Column(String, nullable=True)
    debit = Column(Float, default=0.0)
    credit = Column(Float, default=0.0)
    balance = Column(Float, default=0.0)
    type = Column(String, nullable=True)
    file_path = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

# ---------- Modèle Anomalie ----------
class Anomaly(Base):
    __tablename__ = "anomalies"

    id = Column(Integer, primary_key=True, index=True)
    document_type = Column(String)        # "invoice" ou "statement"
    document_id = Column(Integer)
    description = Column(Text)
    date = Column(Date, nullable=True)
    severity = Column(String, default="medium")   # low, medium, high
    status = Column(String, default="pending")    # pending, resolved, ignored
    created_at = Column(DateTime, default=datetime.utcnow)

# ---------- Modèle Rapport ----------
class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, index=True)
    month = Column(Integer)
    year = Column(Integer)
    invoice_count = Column(Integer, default=0)
    statement_count = Column(Integer, default=0)
    total_ht = Column(Float, default=0.0)
    total_tva = Column(Float, default=0.0)
    total_ttc = Column(Float, default=0.0)
    total_debit = Column(Float, default=0.0)
    total_credit = Column(Float, default=0.0)
    anomaly_count = Column(Integer, default=0)
    generated_at = Column(DateTime, default=datetime.utcnow)

# ---------- Modèle Utilisateur ----------
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    first_name = Column(String, nullable=False)
    last_name = Column(String, nullable=False)
    company = Column(String, nullable=True)
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

# ---------- Dépendance pour FastAPI ----------
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
