# ai/anomaly_model.py

import re
from datetime import datetime


class AnomalyDetector:
    def __init__(self):
        pass

    def clean_number(self, num_str):
        """Nettoie et convertit une chaine en float."""
        if isinstance(num_str, (int, float)):
            return float(num_str)
        if not num_str:
            return 0.0
        try:
            cleaned = re.sub(r"[^\d.,-]", "", str(num_str))
            cleaned = cleaned.replace(",", ".")
            if cleaned.count(".") > 1:
                parts = cleaned.split(".")
                cleaned = "".join(parts[:-1]) + "." + parts[-1]
            return float(cleaned)
        except (ValueError, AttributeError):
            return 0.0

    def detect_invoice_anomalies(self, invoice_data):
        """Detecte les anomalies dans une facture."""
        anomalies = []

        ht = self.clean_number(invoice_data.get("ht", 0))
        tva = self.clean_number(invoice_data.get("tva", 0))
        ttc = self.clean_number(invoice_data.get("ttc", 0))

        if ttc <= 0:
            anomalies.append("TTC negatif ou nul")
        if ht < 0:
            anomalies.append("HT negatif")
        if tva < 0:
            anomalies.append("TVA negative")

        calculated_ttc = ht + tva
        if abs(calculated_ttc - ttc) > 0.01:
            anomalies.append("TTC ne correspond pas a HT + TVA")

        date_str = invoice_data.get("date")
        if date_str:
            try:
                if isinstance(date_str, str):
                    datetime.strptime(date_str, "%Y-%m-%d")
                elif not isinstance(date_str, datetime):
                    anomalies.append("Format de date invalide")
            except ValueError:
                anomalies.append("Format de date invalide")

        if not invoice_data.get("invoice_number"):
            anomalies.append("Numero de facture manquant")

        return anomalies

    def detect_statement_anomalies(self, statement_data):
        """Detecte les anomalies dans un releve bancaire."""
        anomalies = []

        debit = self.clean_number(statement_data.get("debit", 0))
        credit = self.clean_number(statement_data.get("credit", 0))
        balance = self.clean_number(statement_data.get("balance", 0))

        if debit < 0:
            anomalies.append("Debit negatif")
        if credit < 0:
            anomalies.append("Credit negatif")
        if balance < 0 and debit > credit:
            anomalies.append("Solde negatif avec debits superieurs aux credits")

        date_str = statement_data.get("date")
        if date_str:
            try:
                if isinstance(date_str, str):
                    datetime.strptime(date_str, "%Y-%m-%d")
                elif not isinstance(date_str, datetime):
                    anomalies.append("Format de date invalide")
            except ValueError:
                anomalies.append("Format de date invalide")

        return anomalies
