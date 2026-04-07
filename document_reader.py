# ai/document_reader.py - VERSION 7 (Parsing releves multi-transactions)

import os
import re
from pathlib import Path

try:
    from PIL import Image
    import pytesseract

    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False
    print("ATTENTION: pytesseract ou Pillow non installes. OCR desactive.")

try:
    import PyPDF2

    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False
    print("ATTENTION: PyPDF2 non installe. Extraction PDF limitee.")

try:
    from pdf2image import convert_from_path

    PDF2IMAGE_AVAILABLE = True
except ImportError:
    PDF2IMAGE_AVAILABLE = False
    print("ATTENTION: pdf2image non installe. Conversion PDF vers image desactivee.")


class DocumentReader:
    def __init__(self):
        self.tesseract_path = self._find_tesseract()
        if self.tesseract_path and OCR_AVAILABLE:
            pytesseract.pytesseract.tesseract_cmd = self.tesseract_path

    def _find_tesseract(self):
        """Trouve le chemin de Tesseract."""
        possible_paths = [
            "/usr/bin/tesseract",
            "/usr/local/bin/tesseract",
            "C:\\Program Files\\Tesseract-OCR\\tesseract.exe",
            "C:\\Program Files (x86)\\Tesseract-OCR\\tesseract.exe",
        ]
        for path in possible_paths:
            if os.path.exists(path):
                print(f"Tesseract trouve: {path}")
                return path
        print("Tesseract non trouve. OCR peut ne pas fonctionner.")
        return None

    def read_document(self, file_path):
        """Extrait les donnees d'un document (facture ou releve)."""
        try:
            print(f"Lecture du document: {file_path}")

            file_ext = Path(file_path).suffix.lower()
            if file_ext == ".pdf":
                return self._extract_from_pdf(file_path)
            if file_ext in [".png", ".jpg", ".jpeg", ".bmp", ".tiff"]:
                return self._extract_from_image(file_path)

            print(f"Format de fichier non supporte: {file_ext}")
            return {}
        except Exception as exc:
            print(f"Erreur extraction: {exc}")
            return {}

    def _extract_from_image(self, file_path):
        """Extrait le texte d'une image avec OCR."""
        try:
            if not OCR_AVAILABLE:
                print("OCR non disponible. Installez pytesseract et tesseract.")
                return {}

            print(f"Extraction OCR de l'image: {file_path}")
            image = Image.open(file_path)
            image = self._preprocess_image(image)
            text = self._ocr_image(image)

            print(f"Texte extrait ({len(text)} caracteres)")
            if not text or len(text.strip()) < 10:
                print("Aucun texte detecte dans l'image")
                return {}

            normalized_text = self._normalize_ocr_text(text)
            if self._is_invoice(normalized_text):
                return self._parse_invoice_text(normalized_text)

            best_result = self._parse_statement_text(normalized_text)
            best_score = self._score_statement_result(best_result)

            if best_score < 100:
                statement_configs = [
                    "--psm 6 -c preserve_interword_spaces=1",
                    "--psm 4 -c preserve_interword_spaces=1",
                    "--psm 11 -c preserve_interword_spaces=1",
                ]
                for config in statement_configs:
                    alt_text = self._ocr_image(image, config=config)
                    alt_normalized_text = self._normalize_ocr_text(alt_text)
                    alt_result = self._parse_statement_text(alt_normalized_text)
                    alt_score = self._score_statement_result(alt_result)
                    if alt_score > best_score:
                        print(f"Meilleur parsing relevé obtenu avec OCR config: {config}")
                        best_result = alt_result
                        best_score = alt_score

            return best_result
        except Exception as exc:
            print(f"Erreur lecture image: {exc}")
            return {}

    def _preprocess_image(self, image):
        """Pretraite l'image pour ameliorer l'OCR."""
        try:
            if image.mode != "RGB":
                image = image.convert("RGB")

            width, height = image.size
            if width < 800 or height < 600:
                scale = max(800 / width, 600 / height)
                new_size = (int(width * scale), int(height * scale))
                image = image.resize(new_size, Image.Resampling.LANCZOS)
                print(f"Image redimensionnee: {new_size}")

            return image
        except Exception as exc:
            print(f"Erreur pretraitement image: {exc}")
            return image

    def _extract_from_pdf(self, file_path):
        """Extrait le texte d'un PDF."""
        try:
            print(f"Extraction PDF: {file_path}")

            if PDF_AVAILABLE:
                try:
                    with open(file_path, "rb") as handle:
                        reader = PyPDF2.PdfReader(handle)
                        text = ""
                        for page_num, page in enumerate(reader.pages):
                            page_text = page.extract_text()
                            if page_text:
                                text += page_text + "\n"
                                print(
                                    f"Page {page_num + 1} extraite ({len(page_text)} caracteres)"
                                )

                        if text and len(text.strip()) > 10:
                            print(f"Texte extrait du PDF ({len(text)} caracteres)")
                            normalized_text = self._normalize_ocr_text(text)
                            if self._is_invoice(normalized_text):
                                return self._parse_invoice_text(normalized_text)
                            return self._parse_statement_text(normalized_text)
                except Exception as exc:
                    print(f"Extraction texte PDF echouee: {exc}")

            if PDF2IMAGE_AVAILABLE and OCR_AVAILABLE:
                print("Conversion PDF vers images pour OCR...")
                try:
                    images = convert_from_path(file_path)
                    all_text = ""
                    for page_num, image in enumerate(images):
                        image = self._preprocess_image(image)
                        page_text = pytesseract.image_to_string(image, lang="fra+eng")
                        all_text += page_text + "\n"
                        print(f"Page {page_num + 1} OCR ({len(page_text)} caracteres)")

                    if all_text and len(all_text.strip()) > 10:
                        print(f"OCR PDF termine ({len(all_text)} caracteres)")
                        normalized_text = self._normalize_ocr_text(all_text)
                        if self._is_invoice(normalized_text):
                            return self._parse_invoice_text(normalized_text)
                        return self._parse_statement_text(normalized_text)
                except Exception as exc:
                    print(f"Conversion PDF vers images echouee: {exc}")

            print("Impossible d'extraire le PDF")
            return {}
        except Exception as exc:
            print(f"Erreur lecture PDF: {exc}")
            return {}

    def _ocr_image(self, image, config=""):
        """Lance Tesseract avec une configuration optionnelle."""
        return pytesseract.image_to_string(image, lang="fra+eng", config=config)

    def _normalize_ocr_text(self, text):
        """Normalise le texte OCR pour faciliter le parsing."""
        replacements = {
            "\r": "\n",
            "\u00a0": " ",
            "\u2009": " ",
            "\u202f": " ",
            "—": "-",
            "–": "-",
            "€": "E",
        }

        normalized = text
        for source, target in replacements.items():
            normalized = normalized.replace(source, target)

        normalized = re.sub(r"[|¦]{2,}", "|", normalized)
        normalized = re.sub(r"(\d)\s*[./-]\s*(\d)", r"\1/\2", normalized)
        normalized = re.sub(r"[ \t]+", " ", normalized)
        normalized = re.sub(r"\n{2,}", "\n", normalized)
        return normalized.strip()

    def _extract_statement_date(self, text):
        """Extrait une date en debut de ligne en acceptant plusieurs separateurs."""
        match = re.match(r"^\s*(\d{1,2})\s*[./-]\s*(\d{1,2})\s*[./-]\s*(\d{2,4})", text)
        if not match:
            return None

        day, month, year = match.groups()
        if len(year) == 2:
            year = f"20{year}"
        return f"{int(day):02d}/{int(month):02d}/{int(year):04d}"

    def _is_invoice(self, text):
        """Determine si le texte est une facture ou un releve."""
        text_lower = text.lower()
        invoice_keywords = [
            "facture",
            "invoice",
            "devis",
            "ht",
            "ttc",
            "tva",
            "client",
            "fournisseur",
        ]
        statement_keywords = [
            "releve",
            "relevé",
            "statement",
            "bancaire",
            "bank",
            "debit",
            "débit",
            "credit",
            "crédit",
            "solde",
            "balance",
            "compte",
        ]

        invoice_count = sum(1 for kw in invoice_keywords if kw in text_lower)
        statement_count = sum(1 for kw in statement_keywords if kw in text_lower)
        return invoice_count > statement_count

    def _parse_invoice_text(self, text):
        """Parse le texte extrait pour les factures."""
        result = {}

        date_match = re.search(r"(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})", text)
        if date_match:
            result["date"] = date_match.group(1)

        invoice_num_match = re.search(
            r"(?:Facture|Invoice|Numero\s*de\s*facture|Num(?:ero)?|N[°ºo]?)"
            r"[\s:#-]*([A-Z0-9/-]*\d[A-Z0-9/-]*)",
            text,
            re.IGNORECASE,
        )
        if invoice_num_match:
            result["invoice_number"] = invoice_num_match.group(1).strip()

        client_match = re.search(r"(?:Client|Customer)[\s:]*(.+?)(?:\n|$)", text, re.IGNORECASE)
        if client_match:
            result["client"] = client_match.group(1).strip()

        supplier_patterns = [
            r"(?:Fournisseur|Supplier|Entreprise|Societe|Société|Emetteur|Émetteur|Vendeur)[\s:]*(.+?)(?:\n|$)",
            r"(?:De|From)[\s:]*(.+?)(?:\n|$)",
        ]
        for supplier_pattern in supplier_patterns:
            supplier_match = re.search(supplier_pattern, text, re.IGNORECASE)
            if supplier_match:
                supplier_value = supplier_match.group(1).strip(" -:")
                if supplier_value and len(supplier_value) > 2:
                    result["supplier"] = supplier_value
                    break

        ht_match = re.search(r"(?:HT|Montant HT|Subtotal)[\s:]*(\d+[.,]\d+)", text, re.IGNORECASE)
        if ht_match:
            result["ht"] = ht_match.group(1)

        tva_patterns = [
            r"(?:Montant\s+TVA|TVA\s+due|VAT\s+amount|Taxe)[^\d]{0,10}(\d+(?:[.,]\d+)?)",
            r"(?:TVA|VAT|Taxe)[^\d]{0,10}(\d{1,2}(?:[.,]\d+)?\s*%)",
            r"(?:TVA|VAT|Taxe)[^\d]{0,10}(\d+(?:[.,]\d+)?)",
        ]
        for tva_pattern in tva_patterns:
            tva_match = re.search(tva_pattern, text, re.IGNORECASE)
            if tva_match:
                result["tva"] = tva_match.group(1).strip()
                break

        ttc_match = re.search(r"(?:TTC|Total|TOTAL)[\s:]*(\d+[.,]\d+)", text, re.IGNORECASE)
        if ttc_match:
            result["ttc"] = ttc_match.group(1)

        return result

    def _parse_statement_text(self, text):
        """Parse le texte extrait pour les releves bancaires."""
        transactions = []
        previous_balance = None
        normalized_text = self._normalize_ocr_text(text)

        for raw_line in normalized_text.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            if self._is_statement_metadata_line(line):
                continue
            if line.startswith(("---", "===", "___")):
                continue

            transaction = self._parse_statement_line(line, previous_balance)
            if transaction:
                transactions.append(transaction)
                if transaction.get("balance") is not None:
                    previous_balance = transaction["balance"]

        if not transactions:
            transactions = self._parse_statement_blocks(normalized_text)

        if transactions:
            return {"transactions": transactions}
        print(f"Aucune transaction reconnue. Apercu OCR: {normalized_text[:300]}")
        return {}

    def _parse_statement_line(self, line, previous_balance=None):
        """Parse une ligne de releve bancaire."""
        try:
            date_str = self._extract_statement_date(line)
            if not date_str:
                return None

            date_match = re.match(r"^\s*\d{1,2}\s*[./-]\s*\d{1,2}\s*[./-]\s*\d{2,4}", line)
            rest = line[date_match.end() :].strip().lstrip("|").strip()
            if "|" not in rest:
                return self._parse_statement_line_fallback(line, previous_balance)

            parts = [part.strip() for part in rest.split("|")]
            if len(parts) < 4:
                return self._parse_statement_line_fallback(line, previous_balance)

            description = parts[0]
            debit_str, credit_str, balance_str = [
                self._normalize_amount_field(part) for part in parts[-3:]
            ]

            transaction = {
                "date": date_str,
                "description": description,
                "debit": self._parse_number(debit_str),
                "credit": self._parse_number(credit_str),
                "balance": self._parse_number(balance_str),
                "type": "Transaction",
            }
            return self._complete_transaction_amounts(transaction, previous_balance)
        except Exception as exc:
            print(f"Erreur parsing ligne: {line} - {exc}")
            return None

    def _parse_statement_line_fallback(self, line, previous_balance=None):
        """Fallback: parser une ligne sans pipes."""
        try:
            date_str = self._extract_statement_date(line)
            if not date_str:
                return None

            date_match = re.match(r"^\s*\d{1,2}\s*[./-]\s*\d{1,2}\s*[./-]\s*\d{2,4}", line)
            rest = line[date_match.end() :].strip()

            amount_pattern = r"(?:-|–|—|_|\d{1,3}(?:[ .]\d{3})*(?:[,.]\d{2})|\d+(?:[,.]\d{2}))"
            amount_matches = list(re.finditer(amount_pattern, rest))
            if len(amount_matches) < 2:
                return None

            trailing_amounts = amount_matches[-3:] if len(amount_matches) >= 3 else amount_matches[-2:]
            description = rest[: trailing_amounts[0].start()].strip(" |")

            if len(trailing_amounts) == 3:
                debit_str = self._normalize_amount_field(trailing_amounts[0].group(0))
                credit_str = self._normalize_amount_field(trailing_amounts[1].group(0))
                balance_str = self._normalize_amount_field(trailing_amounts[2].group(0))
                transaction = {
                    "date": date_str,
                    "description": description,
                    "debit": self._parse_number(debit_str),
                    "credit": self._parse_number(credit_str),
                    "balance": self._parse_number(balance_str),
                    "type": "Transaction",
                }
                return self._complete_transaction_amounts(transaction, previous_balance)

            amount_str = self._normalize_amount_field(trailing_amounts[0].group(0))
            balance_str = self._normalize_amount_field(trailing_amounts[1].group(0))
            transaction = {
                "date": date_str,
                "description": description,
                "debit": None,
                "credit": None,
                "balance": self._parse_number(balance_str),
                "amount": self._parse_number(amount_str),
                "type": "Transaction",
            }
            return self._complete_transaction_amounts(transaction, previous_balance)
        except Exception as exc:
            print(f"Erreur parsing fallback: {line} - {exc}")
            return None

    def _parse_statement_blocks(self, text):
        """Fallback global quand l'OCR casse les lignes du tableau."""
        transactions = []
        previous_balance = None
        date_pattern = r"\d{1,2}\s*[./-]\s*\d{1,2}\s*[./-]\s*\d{2,4}"

        for match in re.finditer(date_pattern, text):
            start = match.start()
            next_match = re.search(date_pattern, text[match.end():])
            end = match.end() + next_match.start() if next_match else len(text)
            chunk = text[start:end].strip()
            transaction = self._parse_statement_line_fallback(chunk, previous_balance)
            if transaction:
                transactions.append(transaction)
                if transaction.get("balance") is not None:
                    previous_balance = transaction["balance"]

        return transactions

    def _score_statement_result(self, result):
        """Donne un score au parsing du relevé pour choisir la meilleure passe OCR."""
        transactions = result.get("transactions") if isinstance(result, dict) else None
        if not transactions:
            return 0

        score = len(transactions) * 100
        for transaction in transactions:
            if self._is_suspicious_statement_transaction(transaction):
                score -= 120
            if transaction.get("debit") is not None or transaction.get("credit") is not None:
                score += 10
            if transaction.get("balance") is not None:
                score += 10
            description = (transaction.get("description") or "").strip()
            if description:
                score += min(len(description), 40)

        return score

    def _is_suspicious_statement_transaction(self, transaction):
        """Detecte une ligne fusionnée qui contient plusieurs transactions."""
        description = (transaction.get("description") or "").lower()
        if not description:
            return True

        table_keywords = ("debit", "débit", "credit", "crédit", "solde", "balance", "date")
        if any(keyword in description for keyword in table_keywords):
            return True

        amount_pattern = r"\d+(?:[ .]\d{3})*(?:[,.]\d{2})"
        if len(re.findall(amount_pattern, description)) >= 3:
            return True

        return False

    def _complete_transaction_amounts(self, transaction, previous_balance=None):
        """Reconstruit debit/credit quand l'OCR perd une colonne vide."""
        debit = transaction.get("debit")
        credit = transaction.get("credit")
        balance = transaction.get("balance")
        amount = transaction.pop("amount", None)
        description = (transaction.get("description") or "").lower()

        if amount is not None and debit is None and credit is None:
            inferred_debit, inferred_credit = self._infer_amount_direction(
                amount, balance, previous_balance, description
            )
            transaction["debit"] = inferred_debit
            transaction["credit"] = inferred_credit
            return transaction

        if previous_balance is not None and balance is not None:
            delta = round(balance - previous_balance, 2)
            if debit is None and credit is None and delta != 0:
                transaction["debit"] = abs(delta) if delta < 0 else None
                transaction["credit"] = delta if delta > 0 else None
            elif debit is None and credit is not None and delta < 0:
                transaction["debit"] = abs(delta)
                transaction["credit"] = None
            elif credit is None and debit is not None and delta > 0:
                transaction["credit"] = delta
                transaction["debit"] = None

        return transaction

    def _infer_amount_direction(self, amount, balance, previous_balance, description):
        """Deduit si un montant unique est un debit ou un credit."""
        if previous_balance is not None and balance is not None:
            delta = round(balance - previous_balance, 2)
            if delta > 0:
                return None, amount
            if delta < 0:
                return amount, None

        credit_keywords = (
            "report",
            "depot",
            "dépôt",
            "virement reçu",
            "versement",
            "remise",
            "encaissement",
            "salaire",
            "credit",
            "crédit",
        )
        debit_keywords = (
            "retrait",
            "paiement",
            "frais",
            "commission",
            "prelevement",
            "prélèvement",
            "loyer",
            "achat",
            "debit",
            "débit",
        )

        if any(keyword in description for keyword in debit_keywords):
            return amount, None
        if any(keyword in description for keyword in credit_keywords):
            return None, amount

        return None, amount

    def _is_statement_metadata_line(self, line):
        """Ignore les entetes du releve sans perdre les lignes de transaction."""
        normalized = re.sub(r"\s+", " ", line.lower()).strip()

        metadata_prefixes = (
            "releve",
            "relevé",
            "banque",
            "compte",
            "periode",
            "période",
            "solde au",
            "solde final",
        )
        if normalized.startswith(metadata_prefixes):
            return True

        if "|" in line:
            header_tokens = [
                "date",
                "libelle",
                "libellé",
                "description",
                "debit",
                "débit",
                "credit",
                "crédit",
                "solde",
            ]
            columns = [
                re.sub(r"[^a-zàâçéèêëîïôûùüÿñæœ]", "", part.lower())
                for part in line.split("|")
            ]
            non_empty_columns = [col for col in columns if col]
            if non_empty_columns and all(
                any(token in col for token in header_tokens) for col in non_empty_columns
            ):
                return True

        return False

    def _normalize_amount_field(self, value):
        """Conserve les champs absents comme valeurs vides."""
        if value is None:
            return None

        cleaned = str(value).strip()
        if cleaned in {"", "-", "–", "—", "_", "â€“", "â€”"}:
            return None
        return cleaned

    def _parse_number(self, num_str):
        """Parse un nombre depuis une chaine."""
        if num_str is None:
            return None
        if isinstance(num_str, (int, float)):
            return float(num_str)

        try:
            s = str(num_str).strip()
            if s in {"", "-", "–", "—", "_", "â€“", "â€”"}:
                return None

            s = s.replace(" ", "")
            sign = -1 if s.startswith("-") else 1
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
            elif comma_count > 1 and dot_count == 0:
                s = s.replace(",", "")
            elif dot_count > 1 and comma_count == 0:
                s = s.replace(".", "")

            if not s:
                return None
            return sign * float(s)
        except (TypeError, ValueError):
            return None
