from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from sqlalchemy import extract
from typing import List
import os
import uuid
import logging
from datetime import datetime

from app.db import get_db, Invoice, BankStatement, Anomaly, Report
from app import schemas, services
from app.utils import parse_date, clean_number, clean_optional_number, validate_invoice
from ai.document_reader import DocumentReader
from ai.anomaly_model import AnomalyDetector

router = APIRouter()
reader = DocumentReader()
detector = AnomalyDetector()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ---------- INVOICES ----------
@router.get("/invoices", response_model=List[schemas.Invoice])
def read_invoices(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return services.get_invoices(db, skip, limit)


@router.get("/invoices/{invoice_id}", response_model=schemas.Invoice)
def read_invoice(invoice_id: int, db: Session = Depends(get_db)):
    invoice = services.get_invoice(db, invoice_id)
    if not invoice:
        raise HTTPException(status_code=404, detail="Facture non trouvée")
    return invoice


@router.post("/invoices/upload", response_model=schemas.UploadResponse)
async def upload_invoice(file: UploadFile = File(...), db: Session = Depends(get_db)):
    logger.info(f"📥 Upload facture: {file.filename}")
    try:
        ext = file.filename.split('.')[-1] if '.' in file.filename else 'pdf'
        filename = f"{uuid.uuid4()}.{ext}"
        file_path = f"storage/invoices/{filename}"
        os.makedirs("storage/invoices", exist_ok=True)

        content = await file.read()
        with open(file_path, "wb") as buffer:
            buffer.write(content)
        logger.info(f"✅ Fichier sauvegardé: {file_path} ({len(content)} octets)")

        extracted = reader.read_document(file_path)
        logger.info(f"📄 Données extraites: {extracted}")

        if not extracted:
            raise ValueError("Aucune donnée extraite du document")

        # Nettoyer HT
        ht_val = clean_number(extracted.get('ht', '0.0'))
        logger.info(f"🔢 HT nettoyé: {ht_val}")

        # TVA
        tva_str = extracted.get('tva', '0.0')
        if '%' in str(tva_str):
            tva_rate = clean_number(tva_str) / 100
            tva_val = ht_val * tva_rate
            logger.info(f"🔢 TVA taux détecté: {tva_str} -> {tva_val}")
        else:
            tva_val = clean_number(tva_str)
            logger.info(f"🔢 TVA montant direct: {tva_val}")
            if ht_val > 0 and tva_val > ht_val * 0.3:
                logger.warning(f"⚠️ TVA ({tva_val}) semble erronée. Recalcul à 20%.")
                tva_val = ht_val * 0.2

        # TTC
        ttc_val = clean_number(extracted.get('ttc', '0.0'))
        if ttc_val == 0 and ht_val > 0:
            ttc_val = ht_val + tva_val
            logger.info(f"🔢 TTC calculé: {ttc_val}")
        elif tva_val == 0 and ht_val > 0 and ttc_val > ht_val:
            tva_val = ttc_val - ht_val
            logger.info(f"🔢 TVA recalculée depuis TTC - HT: {tva_val}")

        # Client / fournisseur
        client_raw = extracted.get('client', '')
        supplier_raw = extracted.get('supplier', extracted.get('fournisseur', ''))
        entreprise_keywords = ['SARL', 'SA', 'EURL', 'SAS', 'ENTREPRISE', 'MON ENTREPRISE']
        if (any(kw in client_raw.upper() for kw in entreprise_keywords) and
                supplier_raw and len(supplier_raw.split()) <= 3):
            client, supplier = supplier_raw, client_raw
            logger.info("🔄 Inversion client/fournisseur effectuée")
        else:
            client, supplier = client_raw, supplier_raw

        # Date
        raw_date = extracted.get('date', datetime.now())
        date_value = parse_date(raw_date)
        if isinstance(date_value, datetime):
            date_value = date_value.date()

        invoice_data = schemas.InvoiceCreate(
            date=date_value,
            invoice_number=extracted.get('invoice_number', f"INV-{datetime.now().strftime('%Y%m%d%H%M%S')}"),
            client=client or "Client non spécifié",
            supplier=supplier or "Fournisseur non spécifié",
            invoice_type=extracted.get('type', 'Facture'),
            ht=ht_val,
            tva=tva_val,
            ttc=ttc_val,
            file_path=file_path
        )

        validate_invoice(invoice_data)

        db_invoice = services.create_invoice(db, invoice_data)
        logger.info(f"💾 Facture insérée ID: {db_invoice.id}")

        # Anomalies (optionnelles)
        created_anomalies = []
        if detector:
            anomalies_list = detector.detect_invoice_anomalies(extracted)
            for desc in anomalies_list:
                anom = schemas.AnomalyCreate(
                    document_type='invoice',
                    document_id=db_invoice.id,
                    description=desc,
                    severity='medium',
                    date=db_invoice.date,
                    status='pending'
                )
                created = services.create_anomaly(db, anom)
                created_anomalies.append({"id": created.id, "description": created.description})
                logger.info(f"⚠️ Anomalie créée: {desc}")

        return schemas.UploadResponse(
            message="Facture importée avec succès",
            document_id=db_invoice.id,
            anomalies=created_anomalies
        )

    except Exception as e:
        logger.error(f"❌ Erreur upload facture: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur interne: {str(e)}")


@router.put("/invoices/{invoice_id}", response_model=schemas.Invoice)
def update_invoice(invoice_id: int, invoice: schemas.InvoiceUpdate, db: Session = Depends(get_db)):
    updated = services.update_invoice(db, invoice_id, invoice)
    if not updated:
        raise HTTPException(status_code=404, detail="Facture non trouvée")
    return updated


@router.post("/invoices/bulk-delete", response_model=schemas.BulkDeleteResponse)
def bulk_delete_invoices(payload: schemas.BulkDeleteRequest, db: Session = Depends(get_db)):
    return services.delete_invoices(db, payload.ids)


@router.delete("/invoices/{invoice_id}")
def delete_invoice(invoice_id: int, db: Session = Depends(get_db)):
    if not services.delete_invoice(db, invoice_id):
        raise HTTPException(status_code=404, detail="Facture non trouvée")
    return {"ok": True}


# ---------- BANK STATEMENTS ----------
@router.get("/statements", response_model=List[schemas.BankStatement])
def read_statements(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return services.get_statements(db, skip, limit)


@router.get("/statements/{statement_id}", response_model=schemas.BankStatement)
def read_statement(statement_id: int, db: Session = Depends(get_db)):
    stmt = services.get_statement(db, statement_id)
    if not stmt:
        raise HTTPException(status_code=404, detail="Relevé non trouvé")
    return stmt


@router.post("/statements/upload", response_model=schemas.UploadResponse)
async def upload_statement(file: UploadFile = File(...), db: Session = Depends(get_db)):
    logger.info(f"📥 Upload relevé: {file.filename}")
    try:
        ext = file.filename.split('.')[-1] if '.' in file.filename else 'pdf'
        filename = f"{uuid.uuid4()}.{ext}"
        file_path = f"storage/statements/{filename}"
        os.makedirs("storage/statements", exist_ok=True)

        content = await file.read()
        with open(file_path, "wb") as buffer:
            buffer.write(content)
        logger.info(f"✅ Fichier sauvegardé: {file_path}")

        extracted = reader.read_document(file_path)
        logger.info(f"📄 Données extraites pour relevé: {extracted}")

        created_ids = []
        created_anomalies = []

        # Cas 1 : plusieurs transactions
        if extracted.get('transactions') and isinstance(extracted['transactions'], list):
            transactions = extracted['transactions']
            if len(transactions) == 1:
                description = (transactions[0].get('description') or '').lower()
                suspicious_keywords = ('debit', 'débit', 'credit', 'crédit', 'solde', 'balance', 'date')
                if any(keyword in description for keyword in suspicious_keywords):
                    raise ValueError("Le relevé a été OCRisé comme une seule ligne fusionnée. Réessayez avec une image plus nette.")
            logger.info(f"🔍 {len(transactions)} transactions détectées")

            for trans in transactions:
                # Date
                raw_date = trans.get('date')
                if not raw_date:
                    raw_date = datetime.now()
                date_value = parse_date(raw_date)
                if isinstance(date_value, datetime):
                    date_value = date_value.date()

                description = trans.get('description', f"Transaction du {date_value.strftime('%d/%m/%Y')}")
                debit = clean_optional_number(trans.get('debit'))
                credit = clean_optional_number(trans.get('credit'))
                balance = clean_optional_number(trans.get('balance'))
                if balance is None:
                    balance = (credit or 0.0) - (debit or 0.0)

                stmt_data = schemas.StatementCreate(
                    date=date_value,
                    description=description[:200],
                    debit=debit,
                    credit=credit,
                    balance=balance,
                    type="Relevé bancaire",
                    file_path=file_path
                )

                db_stmt = services.create_statement(db, stmt_data)
                created_ids.append(db_stmt.id)
                logger.info(f"💾 Transaction insérée ID: {db_stmt.id} (débit={debit}, crédit={credit}, solde={balance})")

                # Anomalies
                if detector:
                    anomalies_list = detector.detect_statement_anomalies(trans)
                    for desc in anomalies_list:
                        anom = schemas.AnomalyCreate(
                            document_type='statement',
                            document_id=db_stmt.id,
                            description=desc,
                            severity='medium',
                            date=db_stmt.date,
                            status='pending'
                        )
                        created = services.create_anomaly(db, anom)
                        created_anomalies.append({"id": created.id, "description": created.description})
                        logger.info(f"⚠️ Anomalie créée: {desc}")

            return schemas.UploadResponse(
                message=f"Relevé importé avec succès ({len(created_ids)} transactions)",
                document_id=created_ids[0] if created_ids else 0,
                anomalies=created_anomalies
            )

        # Cas 2 : relevé simple (fallback)
        if not any(
            extracted.get(key) not in (None, "", [], {})
            for key in ('date', 'description', 'debit', 'credit', 'balance')
        ):
            raise ValueError("Aucune transaction extraite du relevé")

        raw_date = extracted.get('date', datetime.now())
        date_value = parse_date(raw_date)
        if isinstance(date_value, datetime):
            date_value = date_value.date()

        description = extracted.get('description', f"Relevé du {date_value.strftime('%d/%m/%Y')}")
        debit = clean_optional_number(extracted.get('debit'))
        credit = clean_optional_number(extracted.get('credit'))
        balance = clean_optional_number(extracted.get('balance'))
        if balance is None:
            balance = (credit or 0.0) - (debit or 0.0)

        stmt_data = schemas.StatementCreate(
            date=date_value,
            description=description[:200],
            debit=debit,
            credit=credit,
            balance=balance,
            type="Relevé bancaire",
            file_path=file_path
        )

        db_stmt = services.create_statement(db, stmt_data)
        created_ids.append(db_stmt.id)
        logger.info(f"💾 Relevé simple inséré ID: {db_stmt.id}")

        if detector:
            anomalies_list = detector.detect_statement_anomalies(extracted)
            for desc in anomalies_list:
                anom = schemas.AnomalyCreate(
                    document_type='statement',
                    document_id=db_stmt.id,
                    description=desc,
                    severity='medium',
                    date=db_stmt.date,
                    status='pending'
                )
                created = services.create_anomaly(db, anom)
                created_anomalies.append({"id": created.id, "description": created.description})
                logger.info(f"⚠️ Anomalie créée: {desc}")

        return schemas.UploadResponse(
            message="Relevé importé avec succès",
            document_id=db_stmt.id,
            anomalies=created_anomalies
        )

    except Exception as e:
        logger.error(f"❌ Erreur upload relevé: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur interne: {str(e)}")


@router.put("/statements/{statement_id}", response_model=schemas.BankStatement)
def update_statement(statement_id: int, statement: schemas.StatementUpdate, db: Session = Depends(get_db)):
    updated = services.update_statement(db, statement_id, statement)
    if not updated:
        raise HTTPException(status_code=404, detail="Relevé non trouvé")
    return updated


@router.post("/statements/bulk-delete", response_model=schemas.BulkDeleteResponse)
def bulk_delete_statements(payload: schemas.BulkDeleteRequest, db: Session = Depends(get_db)):
    return services.delete_statements(db, payload.ids)


@router.delete("/statements/{statement_id}")
def delete_statement(statement_id: int, db: Session = Depends(get_db)):
    if not services.delete_statement(db, statement_id):
        raise HTTPException(status_code=404, detail="Relevé non trouvé")
    return {"ok": True}


# ---------- ANOMALIES ----------
@router.get("/anomalies", response_model=List[schemas.Anomaly])
def read_anomalies(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return services.get_anomalies(db, skip, limit)


@router.get("/anomalies/{anomaly_id}", response_model=schemas.Anomaly)
def read_anomaly(anomaly_id: int, db: Session = Depends(get_db)):
    anomaly = services.get_anomaly(db, anomaly_id)
    if not anomaly:
        raise HTTPException(status_code=404, detail="Anomalie non trouvée")
    return anomaly


@router.put("/anomalies/{anomaly_id}", response_model=schemas.Anomaly)
def update_anomaly(anomaly_id: int, anomaly: schemas.AnomalyUpdate, db: Session = Depends(get_db)):
    updated = services.update_anomaly(db, anomaly_id, anomaly)
    if not updated:
        raise HTTPException(status_code=404, detail="Anomalie non trouvée")
    return updated


@router.post("/anomalies/bulk-delete", response_model=schemas.BulkDeleteResponse)
def bulk_delete_anomalies(payload: schemas.BulkDeleteRequest, db: Session = Depends(get_db)):
    return services.delete_anomalies(db, payload.ids)


@router.delete("/anomalies/{anomaly_id}")
def delete_anomaly(anomaly_id: int, db: Session = Depends(get_db)):
    if not services.delete_anomaly(db, anomaly_id):
        raise HTTPException(status_code=404, detail="Anomalie non trouvée")
    return {"ok": True}


# ---------- STATISTIQUES ----------
@router.get("/stats/{month}/{year}")
def get_stats(month: int, year: int, db: Session = Depends(get_db)):
    try:
        invoices = db.query(Invoice).filter(
            extract('month', Invoice.date) == month,
            extract('year', Invoice.date) == year
        ).all()

        statements = db.query(BankStatement).filter(
            extract('month', BankStatement.date) == month,
            extract('year', BankStatement.date) == year
        ).all()

        anomalies = db.query(Anomaly).filter(
            extract('month', Anomaly.date) == month,
            extract('year', Anomaly.date) == year
        ).all()

        stats = {
            "invoice_count": len(invoices),
            "statement_count": len(statements),
            "total_ht": sum(float(i.ht) for i in invoices),
            "total_tva": sum(float(i.tva) for i in invoices),
            "total_ttc": sum(float(i.ttc) for i in invoices),
            "total_debit": sum(float(s.debit) for s in statements),
            "total_credit": sum(float(s.credit) for s in statements),
            "anomaly_count": len(anomalies)
        }
        return stats
    except Exception as e:
        logger.error(f"❌ Erreur stats: {e}")
        return {
            "invoice_count": 0,
            "statement_count": 0,
            "total_ht": 0.0,
            "total_tva": 0.0,
            "total_ttc": 0.0,
            "total_debit": 0.0,
            "total_credit": 0.0,
            "anomaly_count": 0
        }


@router.get("/reports/stats")
def get_report_stats(month: int, year: int, db: Session = Depends(get_db)):
    return services.get_stats_by_period(db, month, year)


# ---------- RAPPORTS ----------
@router.get("/reports", response_model=List[schemas.Report])
def read_reports(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return services.get_reports(db, skip, limit)


@router.get("/reports/{month}/{year}", response_model=schemas.Report)
def read_report(month: int, year: int, db: Session = Depends(get_db)):
    report = services.get_report(db, month, year)
    if not report:
        report = services.generate_monthly_report(db, month, year)
    return report


# ---------- HEALTH CHECK ----------
@router.get("/health")
def health_check():
    return {"status": "ok", "timestamp": datetime.now().isoformat()}


# ---------- AUTH ----------
@router.post("/auth/register", response_model=schemas.AuthResponse)
def register_user(user: schemas.UserCreate, db: Session = Depends(get_db)):
    if not user.first_name.strip() or not user.last_name.strip():
        raise HTTPException(status_code=400, detail="Nom et prénom requis")

    if not user.email.strip():
        raise HTTPException(status_code=400, detail="Email requis")

    if len(user.password) < 6:
        raise HTTPException(status_code=400, detail="Le mot de passe doit contenir au moins 6 caractères")

    if user.password != user.password_confirm:
        raise HTTPException(status_code=400, detail="La confirmation du mot de passe ne correspond pas")

    existing_user = services.get_user_by_email(db, user.email)
    if existing_user:
        raise HTTPException(status_code=409, detail="Un compte existe déjà avec cet email")

    created_user = services.create_user(db, user)
    return schemas.AuthResponse(
        message="Compte créé avec succès",
        user=schemas.UserResponse.model_validate(created_user)
    )


@router.post("/auth/login", response_model=schemas.AuthResponse)
def login_user(credentials: schemas.UserLogin, db: Session = Depends(get_db)):
    user = services.authenticate_user(db, credentials.email, credentials.password)
    if not user:
        raise HTTPException(status_code=401, detail="Email ou mot de passe incorrect")

    return schemas.AuthResponse(
        message="Connexion réussie",
        user=schemas.UserResponse.model_validate(user)
    )
