# app/utils.py
from datetime import date, datetime
import re


def parse_date(date_input):
    """
    Parse une date depuis differents formats.
    Retourne toujours un objet date.
    """
    if isinstance(date_input, date):
        return date_input

    if isinstance(date_input, datetime):
        return date_input.date()

    if isinstance(date_input, str):
        s = date_input.strip()

        if "/" in s:
            try:
                parts = s.split("/")
                if len(parts) == 3:
                    day, month, year = int(parts[0]), int(parts[1]), int(parts[2])
                    return date(year, month, day)
            except (ValueError, IndexError):
                pass

        if "-" in s:
            try:
                return datetime.fromisoformat(s).date()
            except ValueError:
                pass

    return date.today()


def normalize_date(date_value):
    """Alias de parse_date pour compatibilite."""
    return parse_date(date_value)


def clean_number(num_str):
    """Nettoie et convertit une chaine en float."""
    if isinstance(num_str, (int, float)):
        return float(num_str)
    if not num_str:
        return 0.0

    try:
        s = str(num_str).strip()
        s = re.sub(r"[^\d.,-]", "", s)
        if not s:
            return 0.0

        negative = s.startswith("-")
        s = s.lstrip("-")

        dot_count = s.count(".")
        comma_count = s.count(",")

        if dot_count > 0 and comma_count > 0:
            if s.rfind(",") > s.rfind("."):
                s = s.replace(".", "").replace(",", ".")
            else:
                s = s.replace(",", "")
        elif comma_count == 1 and dot_count == 0:
            s = s.replace(",", ".")
        elif dot_count > 1 and comma_count == 0:
            s = s.replace(".", "")
        elif comma_count > 1 and dot_count == 0:
            s = s.replace(",", "")

        value = float(s)
        return -value if negative else value
    except (ValueError, AttributeError):
        return 0.0


def clean_optional_number(num_str):
    """Nettoie un montant en conservant les champs absents."""
    if num_str is None:
        return None
    if isinstance(num_str, str):
        stripped = num_str.strip()
        if not stripped or stripped in {"-", "–", "—", "_"}:
            return None

    return clean_number(num_str)


def validate_invoice(invoice_data):
    """Valide les donnees de la facture."""
    if not invoice_data.invoice_number:
        raise ValueError("Numero de facture requis")

    try:
        ht = float(invoice_data.ht)
        tva = float(invoice_data.tva)
        ttc = float(invoice_data.ttc)
    except (ValueError, TypeError):
        raise ValueError("Les montants doivent etre des nombres valides")

    if ht < 0 or tva < 0 or ttc < 0:
        raise ValueError("Les montants ne peuvent pas etre negatifs")

    if ht > 0 and tva > ht * 0.3:
        raise ValueError(
            f"TVA ({tva}) semble trop elevee par rapport a HT ({ht}). Verifiez l'extraction OCR."
        )
