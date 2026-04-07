from sqlalchemy.orm import Session
from app.db import Invoice, BankStatement, Anomaly, Report, User
from app import schemas
from datetime import datetime
import logging
import hashlib
import hmac
import secrets
logger = logging.getLogger(__name__)


def _unique_ids(ids: list[int]) -> list[int]:
    seen: set[int] = set()
    ordered: list[int] = []
    for raw_id in ids:
        value = int(raw_id)
        if value in seen:
            continue
        seen.add(value)
        ordered.append(value)
    return ordered


def _hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        100000,
    )
    return f"{salt}${derived.hex()}"


def _verify_password(password: str, password_hash: str) -> bool:
    try:
        salt, stored_hash = password_hash.split("$", 1)
    except ValueError:
        return False

    computed_hash = _hash_password(password, salt).split("$", 1)[1]
    return hmac.compare_digest(computed_hash, stored_hash)

# --- Factures ---
def get_invoices(db: Session, skip: int = 0, limit: int = 100):
    return db.query(Invoice).order_by(Invoice.date.desc()).offset(skip).limit(limit).all()

def get_invoice(db: Session, invoice_id: int):
    return db.query(Invoice).filter(Invoice.id == invoice_id).first()

def create_invoice(db: Session, invoice: schemas.InvoiceCreate):
    # FIX: Utiliser 'type' au lieu de 'invoice_type' pour cohérence avec le schema
    db_invoice = Invoice(
        date=invoice.date,
        invoice_number=str(invoice.invoice_number),
        client=str(invoice.client) if invoice.client else "Client non spécifié",
        supplier=str(invoice.supplier) if invoice.supplier else "Fournisseur non spécifié",
        invoice_type=str(invoice.type) if hasattr(invoice, 'type') and invoice.type else "Facture",
        ht=float(invoice.ht) if invoice.ht else 0.0,
        tva=float(invoice.tva) if invoice.tva else 0.0,
        ttc=float(invoice.ttc) if invoice.ttc else 0.0,
        file_path=str(invoice.file_path) if invoice.file_path else ""
    )
    db.add(db_invoice)
    db.commit()
    db.refresh(db_invoice)
    return db_invoice

def update_invoice(db: Session, invoice_id: int, invoice_update: schemas.InvoiceUpdate):
    db_invoice = get_invoice(db, invoice_id)
    if not db_invoice:
        return None
    
    # Récupérer les données à mettre à jour (exclut les champs non fournis)
    # FIX: Utiliser model_dump au lieu de dict pour Pydantic v2
    try:
        update_data = invoice_update.model_dump(exclude_unset=True)
    except AttributeError:
        # Fallback pour Pydantic v1
        update_data = invoice_update.dict(exclude_unset=True)
    
    # Si le champ 'fournisseur' est présent (via alias), le convertir en 'supplier'
    if 'fournisseur' in update_data:
        update_data['supplier'] = update_data.pop('fournisseur')
    
    # Mapper 'type' vers 'invoice_type' pour la DB
    if 'type' in update_data:
        update_data['invoice_type'] = update_data.pop('type')
    
    for field, value in update_data.items():
        if hasattr(db_invoice, field):
            setattr(db_invoice, field, value)
    
    db.commit()
    db.refresh(db_invoice)
    return db_invoice

def delete_invoice(db: Session, invoice_id: int):
    result = delete_invoices(db, [invoice_id])
    return result["deleted_count"] > 0

def delete_invoices(db: Session, invoice_ids: list[int]):
    normalized_ids = _unique_ids(invoice_ids)
    if not normalized_ids:
        return {"deleted_count": 0, "missing_ids": []}

    existing_ids = {
        row_id for (row_id,) in db.query(Invoice.id).filter(Invoice.id.in_(normalized_ids)).all()
    }
    ids_to_delete = [row_id for row_id in normalized_ids if row_id in existing_ids]
    missing_ids = [row_id for row_id in normalized_ids if row_id not in existing_ids]

    if ids_to_delete:
        db.query(Anomaly).filter(
            Anomaly.document_type == "invoice",
            Anomaly.document_id.in_(ids_to_delete)
        ).delete(synchronize_session=False)
        db.query(Invoice).filter(Invoice.id.in_(ids_to_delete)).delete(synchronize_session=False)
        db.commit()

    return {"deleted_count": len(ids_to_delete), "missing_ids": missing_ids}

# --- Relevés ---
def get_statements(db: Session, skip: int = 0, limit: int = 100):
    return db.query(BankStatement).order_by(BankStatement.date.desc()).offset(skip).limit(limit).all()

def get_statement(db: Session, statement_id: int):
    return db.query(BankStatement).filter(BankStatement.id == statement_id).first()

def create_statement(db: Session, statement: schemas.StatementCreate):
    db_statement = BankStatement(
        date=statement.date,
        description=str(statement.description) if statement.description else "Relevé bancaire",
        debit=float(statement.debit) if statement.debit is not None else None,
        credit=float(statement.credit) if statement.credit is not None else None,
        balance=float(statement.balance) if statement.balance is not None else None,
        type=str(statement.type) if statement.type else "Relevé bancaire",
        file_path=str(statement.file_path) if statement.file_path else ""
    )
    db.add(db_statement)
    db.commit()
    db.refresh(db_statement)
    return db_statement

def update_statement(db: Session, statement_id: int, statement_update: schemas.StatementUpdate):
    db_statement = get_statement(db, statement_id)
    if not db_statement:
        return None
    
    # FIX: Utiliser model_dump au lieu de dict pour Pydantic v2
    try:
        update_data = statement_update.model_dump(exclude_unset=True)
    except AttributeError:
        # Fallback pour Pydantic v1
        update_data = statement_update.dict(exclude_unset=True)
    
    for field, value in update_data.items():
        if hasattr(db_statement, field):
            setattr(db_statement, field, value)
    
    db.commit()
    db.refresh(db_statement)
    return db_statement

def delete_statement(db: Session, statement_id: int):
    result = delete_statements(db, [statement_id])
    return result["deleted_count"] > 0

def delete_statements(db: Session, statement_ids: list[int]):
    normalized_ids = _unique_ids(statement_ids)
    if not normalized_ids:
        return {"deleted_count": 0, "missing_ids": []}

    existing_ids = {
        row_id for (row_id,) in db.query(BankStatement.id).filter(BankStatement.id.in_(normalized_ids)).all()
    }
    ids_to_delete = [row_id for row_id in normalized_ids if row_id in existing_ids]
    missing_ids = [row_id for row_id in normalized_ids if row_id not in existing_ids]

    if ids_to_delete:
        db.query(Anomaly).filter(
            Anomaly.document_type == "statement",
            Anomaly.document_id.in_(ids_to_delete)
        ).delete(synchronize_session=False)
        db.query(BankStatement).filter(BankStatement.id.in_(ids_to_delete)).delete(synchronize_session=False)
        db.commit()

    return {"deleted_count": len(ids_to_delete), "missing_ids": missing_ids}

# --- Anomalies ---
def get_anomalies(db: Session, skip: int = 0, limit: int = 100):
    return db.query(Anomaly).order_by(Anomaly.created_at.desc()).offset(skip).limit(limit).all()

# FIX: Ajouter la fonction get_anomaly manquante
def get_anomaly(db: Session, anomaly_id: int):
    return db.query(Anomaly).filter(Anomaly.id == anomaly_id).first()

def create_anomaly(db: Session, anomaly: schemas.AnomalyCreate):
    db_anomaly = Anomaly(
        document_type=anomaly.document_type,
        document_id=anomaly.document_id,
        description=anomaly.description,
        date=anomaly.date,
        severity=anomaly.severity,
        status=anomaly.status
    )
    db.add(db_anomaly)
    db.commit()
    db.refresh(db_anomaly)
    return db_anomaly

def update_anomaly(db: Session, anomaly_id: int, anomaly_update: schemas.AnomalyUpdate):
    db_anomaly = db.query(Anomaly).filter(Anomaly.id == anomaly_id).first()
    if not db_anomaly:
        return None
    
    if anomaly_update.status:
        db_anomaly.status = anomaly_update.status
    if anomaly_update.severity:
        db_anomaly.severity = anomaly_update.severity
    
    db.commit()
    db.refresh(db_anomaly)
    return db_anomaly

def delete_anomaly(db: Session, anomaly_id: int):
    result = delete_anomalies(db, [anomaly_id])
    return result["deleted_count"] > 0

def delete_anomalies(db: Session, anomaly_ids: list[int]):
    normalized_ids = _unique_ids(anomaly_ids)
    if not normalized_ids:
        return {"deleted_count": 0, "missing_ids": []}

    existing_ids = {
        row_id for (row_id,) in db.query(Anomaly.id).filter(Anomaly.id.in_(normalized_ids)).all()
    }
    ids_to_delete = [row_id for row_id in normalized_ids if row_id in existing_ids]
    missing_ids = [row_id for row_id in normalized_ids if row_id not in existing_ids]

    if ids_to_delete:
        db.query(Anomaly).filter(Anomaly.id.in_(ids_to_delete)).delete(synchronize_session=False)
        db.commit()

    return {"deleted_count": len(ids_to_delete), "missing_ids": missing_ids}

# --- Rapports ---
def get_reports(db: Session, skip: int = 0, limit: int = 100):
    return db.query(Report).order_by(Report.year.desc(), Report.month.desc()).offset(skip).limit(limit).all()

def get_report(db: Session, month: int, year: int):
    return db.query(Report).filter(
        Report.month == month,
        Report.year == year
    ).first()

def generate_monthly_report(db: Session, month: int, year: int):
    invoices = db.query(Invoice).filter(
        db.extract('month', Invoice.date) == month,
        db.extract('year', Invoice.date) == year
    ).all()
    
    statements = db.query(BankStatement).filter(
        db.extract('month', BankStatement.date) == month,
        db.extract('year', BankStatement.date) == year
    ).all()
    
    anomalies = db.query(Anomaly).filter(
        db.extract('month', Anomaly.date) == month,
        db.extract('year', Anomaly.date) == year
    ).all()
    
    report = Report(
        month=month,
        year=year,
        invoice_count=len(invoices),
        statement_count=len(statements),
        total_ht=sum(i.ht for i in invoices),
        total_tva=sum(i.tva for i in invoices),
        total_ttc=sum(i.ttc for i in invoices),
        total_debit=sum(float(s.debit or 0) for s in statements),
        total_credit=sum(float(s.credit or 0) for s in statements),
        anomaly_count=len(anomalies)
    )
    
    db.add(report)
    db.commit()
    db.refresh(report)
    return report

def get_stats_by_period(db: Session, month: int, year: int):
    """
    FIX: Récupérer les statistiques pour un mois/année donné.
    Optimisé pour éviter les requêtes inefficaces.
    """
    try:
        # Correction : Assurer que month et year sont des entiers
        month = int(month)
        year = int(year)
        
        # Récupérer toutes les entrées (sans filtre SQL pour éviter db.extract)
        all_invoices = db.query(Invoice).all()
        all_statements = db.query(BankStatement).all()
        all_anomalies = db.query(Anomaly).all()
        
        # Filtrer en Python pour le mois et l'année, en gérant les dates None
        invoices = [
            i for i in all_invoices
            if i.date and i.date.month == month and i.date.year == year
        ]
        statements = [
            s for s in all_statements
            if s.date and s.date.month == month and s.date.year == year
        ]
        anomalies = [
            a for a in all_anomalies
            if a.date and a.date.month == month and a.date.year == year
        ]
        
        return {
            "invoice_count": len(invoices),
            "statement_count": len(statements),
            "total_ht": sum(float(i.ht or 0) for i in invoices),
            "total_tva": sum(float(i.tva or 0) for i in invoices),
            "total_ttc": sum(float(i.ttc or 0) for i in invoices),
            "total_debit": sum(float(s.debit or 0) for s in statements),
            "total_credit": sum(float(s.credit or 0) for s in statements),
            "anomaly_count": len(anomalies)
        }
    except Exception as e:
        logger.exception(f"❌ Erreur dans get_stats_by_period pour {month}/{year}: {e}")
        raise


# --- Utilisateurs / Auth ---
def get_user_by_email(db: Session, email: str):
    return db.query(User).filter(User.email == email.lower().strip()).first()


def create_user(db: Session, user: schemas.UserCreate):
    db_user = User(
        first_name=user.first_name.strip(),
        last_name=user.last_name.strip(),
        company=user.company.strip() if user.company else None,
        email=user.email.lower().strip(),
        password_hash=_hash_password(user.password),
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user


def authenticate_user(db: Session, email: str, password: str):
    user = get_user_by_email(db, email)
    if not user:
        return None
    if not _verify_password(password, user.password_hash):
        return None
    return user
