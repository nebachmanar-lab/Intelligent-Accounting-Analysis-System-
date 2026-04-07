from __future__ import annotations

from datetime import date, datetime
from typing import Optional, List
from enum import Enum
from pydantic import BaseModel, ConfigDict, Field

# ---------- Enums ----------
class AnomalyStatusEnum(str, Enum):
    pending = "pending"
    resolved = "resolved"
    ignored = "ignored"

class AnomalySeverityEnum(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"

# ---------- Invoice ----------
class InvoiceBase(BaseModel):
    date: date
    invoice_number: str
    client: Optional[str] = None
    supplier: Optional[str] = Field(
        None,
        validation_alias='fournisseur',
        serialization_alias='supplier'
    )
    invoice_type: Optional[str] = None
    ht: float = 0.0
    tva: float = 0.0
    ttc: float = 0.0

    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True
    )

class InvoiceCreate(InvoiceBase):
    file_path: Optional[str] = None

class InvoiceUpdate(BaseModel):
    date: Optional[date] = None
    invoice_number: Optional[str] = None
    client: Optional[str] = None
    supplier: Optional[str] = Field(
        None,
        validation_alias='fournisseur',
        serialization_alias='supplier'
    )
    invoice_type: Optional[str] = None
    ht: Optional[float] = None
    tva: Optional[float] = None
    ttc: Optional[float] = None

    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True
    )

class Invoice(InvoiceBase):
    id: int
    file_path: Optional[str] = None
    created_at: datetime
    updated_at: datetime

# ---------- BankStatement ----------
class StatementBase(BaseModel):
    date: date
    description: Optional[str] = None
    debit: Optional[float] = None
    credit: Optional[float] = None
    balance: Optional[float] = None
    type: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)

class StatementCreate(StatementBase):
    file_path: Optional[str] = None

class StatementUpdate(BaseModel):
    date: Optional[date] = None
    description: Optional[str] = None
    debit: Optional[float] = None
    credit: Optional[float] = None
    balance: Optional[float] = None
    type: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)

class BankStatement(StatementBase):
    id: int
    file_path: Optional[str] = None
    created_at: datetime
    updated_at: datetime

# ---------- Anomaly ----------
class AnomalyBase(BaseModel):
    document_type: str
    document_id: int
    description: str
    date: date                                 # ← champ ajouté
    severity: AnomalySeverityEnum = AnomalySeverityEnum.medium
    status: AnomalyStatusEnum = AnomalyStatusEnum.pending

    model_config = ConfigDict(from_attributes=True)

class AnomalyCreate(AnomalyBase):
    pass

class AnomalyUpdate(BaseModel):
    status: Optional[AnomalyStatusEnum] = None
    severity: Optional[AnomalySeverityEnum] = None

    model_config = ConfigDict(from_attributes=True)

class Anomaly(AnomalyBase):
    id: int
    created_at: datetime

# ---------- Report ----------
class ReportBase(BaseModel):
    month: int
    year: int
    invoice_count: int
    statement_count: int
    total_ht: float
    total_tva: float
    total_ttc: float
    total_debit: float
    total_credit: float
    anomaly_count: int

    model_config = ConfigDict(from_attributes=True)

class ReportCreate(ReportBase):
    pass

class Report(ReportBase):
    id: int
    generated_at: datetime

# ---------- Auth ----------
class UserBase(BaseModel):
    first_name: str
    last_name: str
    company: Optional[str] = None
    email: str

    model_config = ConfigDict(from_attributes=True)

class UserCreate(UserBase):
    password: str
    password_confirm: str

class UserLogin(BaseModel):
    email: str
    password: str

class UserResponse(UserBase):
    id: int
    created_at: datetime

class AuthResponse(BaseModel):
    message: str
    user: UserResponse

class BulkDeleteRequest(BaseModel):
    ids: List[int] = Field(default_factory=list)

class BulkDeleteResponse(BaseModel):
    ok: bool = True
    deleted_count: int
    missing_ids: List[int] = Field(default_factory=list)

# ---------- Upload response ----------
class UploadResponse(BaseModel):
    message: str
    document_id: int
    anomalies: List[dict]
