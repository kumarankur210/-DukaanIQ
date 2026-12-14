
from io import BytesIO
from typing import Any
import re

import pdfplumber


# =====================================================
# PDF CONTENT EXTRACTION
# =====================================================

def extract_pdf_content(file_bytes: bytes) -> dict[str, Any]:
    if not file_bytes:
        raise ValueError("The uploaded PDF is empty.")

    pages_data = []
    all_text = []
    all_tables = []
    total_characters = 0

    try:
        with pdfplumber.open(BytesIO(file_bytes)) as pdf:

            if not pdf.pages:
                raise ValueError("The PDF contains no pages.")

            for page_number, page in enumerate(pdf.pages, start=1):

                page_text = page.extract_text(
                    x_tolerance=3,
                    y_tolerance=3
                ) or ""

                # Extract tables
                page_tables = page.extract_tables() or []

                cleaned_tables = []

                for table in page_tables:
                    cleaned_table = []

                    for row in table:
                        cleaned_row = [
                            str(cell).strip() if cell is not None else ""
                            for cell in row
                        ]

                        if any(cleaned_row):
                            cleaned_table.append(cleaned_row)

                    if cleaned_table:
                        cleaned_tables.append(cleaned_table)

                # Track extracted text characters
                total_characters += len(page_text.strip())

                pages_data.append({
                    "page_number": page_number,
                    "text": page_text,
                    "tables": cleaned_tables,
                })

                if page_text.strip():
                    all_text.append(page_text)

                for table in cleaned_tables:
                    all_tables.append({
                        "page_number": page_number,
                        "rows": table,
                    })

        full_text = "\n\n".join(all_text).strip()

        # Image-only PDFs generally contain no extractable text.
        # This is a detection flag, not actual OCR.
        is_scanned = (
            total_characters < 20
            and len(all_tables) == 0
        )

        return {
            "success": True,
            "page_count": len(pages_data),
            "full_text": full_text,
            "pages": pages_data,
            "tables": all_tables,
            "is_scanned": is_scanned,
            "message": (
                "PDF extracted successfully."
                if not is_scanned
                else "No readable text found. OCR processing is required."
            ),
        }

    except Exception as error:

        if isinstance(error, ValueError):
            raise

        raise ValueError(
            f"Unable to read PDF: {str(error)}"
        ) from error


# =====================================================
# DOCUMENT TYPE DETECTION
# =====================================================

def detect_document_type(full_text: str) -> str:

    text = (full_text or "").lower()

    purchase_keywords = [
        "purchase invoice",
        "supplier invoice",
        "vendor invoice",
        "purchase order",
        "goods received",
        "supplier name",
        "vendor name",
    ]

    sales_keywords = [
        "sales report",
        "daily sales",
        "sales invoice",
        "customer name",
        "cashier",
        "bill number",
        "customer invoice",
    ]

    purchase_score = sum(
        1 for keyword in purchase_keywords
        if keyword in text
    )

    sales_score = sum(
        1 for keyword in sales_keywords
        if keyword in text
    )

    if purchase_score > sales_score:
        return "purchase"

    if sales_score > purchase_score:
        return "sales"

    return "unknown"


# =====================================================
# TABLE NORMALIZATION
# =====================================================

def normalize_table_rows(
    tables: list[dict[str, Any]]
) -> list[list[str]]:

    normalized_rows = []

    for table in tables:

        for row in table.get("rows", []):

            cleaned_row = [
                str(value).strip() if value is not None else ""
                for value in row
            ]

            if any(cleaned_row):
                normalized_rows.append(cleaned_row)

    return normalized_rows


# =====================================================
# AMOUNT EXTRACTION
# =====================================================

def extract_amount(value: str) -> float | None:

    if value is None:
        return None

    cleaned = str(value).strip()

    if not cleaned:
        return None

    # Handle accounting-style negative amounts: (500.00)
    is_negative = (
        cleaned.startswith("(")
        and cleaned.endswith(")")
    )

    cleaned = cleaned.replace(",", "")
    cleaned = cleaned.replace("₹", "")
    cleaned = cleaned.replace("Rs.", "")
    cleaned = cleaned.replace("Rs", "")
    cleaned = cleaned.replace("INR", "")
    cleaned = cleaned.replace(" ", "")

    cleaned = re.sub(r"[^0-9.\-]", "", cleaned)

    if not cleaned or cleaned in ("-", ".", "-."):
        return None

    try:
        amount = float(cleaned)

        if is_negative:
            amount = -abs(amount)

        return round(amount, 2)

    except (ValueError, TypeError):
        return None


# =====================================================
# DOCUMENT NUMBER EXTRACTION
# =====================================================

def extract_document_number(
    full_text: str
) -> str | None:

    text = full_text or ""

    patterns = [
        r"\b(?:invoice|bill|receipt)\s*(?:no\.?|number|#)\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-\/]*)",

        r"\b(?:invoice|bill|receipt)\s*[:\-]\s*([A-Z0-9][A-Z0-9\-\/]*)",

        r"\b(?:order)\s*(?:no\.?|number|#)\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-\/]*)",
    ]

    for pattern in patterns:

        match = re.search(
            pattern,
            text,
            re.IGNORECASE
        )

        if match:
            return match.group(1).strip()

    return None


# =====================================================
# INVOICE TABLE HEADER DETECTION
# =====================================================

def detect_table_header(
    rows: list[list[str]]
) -> int | None:

    header_keywords = [
        "description",
        "product",
        "item",
        "particular",
        "quantity",
        "qty",
        "rate",
        "price",
        "amount",
        "total",
        "hsn",
        "tax",
    ]

    for index, row in enumerate(rows):

        row_text = " ".join(row).lower()

        matches = sum(
            1 for keyword in header_keywords
            if keyword in row_text
        )

        if matches >= 2:
            return index

    return None


# =====================================================
# STRUCTURED INVOICE ROW EXTRACTION
# =====================================================

def extract_invoice_items(
    tables: list[dict[str, Any]]
) -> list[dict[str, Any]]:

    extracted_items = []

    for table in tables:

        rows = table.get("rows", [])

        if not rows:
            continue

        header_index = detect_table_header(rows)

        if header_index is None:
            continue

        headers = [
            str(value).strip().lower()
            for value in rows[header_index]
        ]

        # Identify useful columns
        columns = {}

        for index, header in enumerate(headers):

            if any(word in header for word in [
                "description", "product", "item", "particular"
            ]):
                columns.setdefault("product_name", index)

            elif any(word in header for word in [
                "quantity", "qty"
            ]):
                columns.setdefault("quantity", index)

            elif any(word in header for word in [
                "rate", "unit price", "price"
            ]):
                columns.setdefault("unit_price", index)

            elif any(word in header for word in [
                "amount", "total"
            ]):
                columns.setdefault("amount", index)

            elif "gst" in header or "tax" in header:
                columns.setdefault("tax", index)

        if "product_name" not in columns:
            continue

        for row in rows[header_index + 1:]:

            if len(row) <= columns["product_name"]:
                continue

            product_name = row[
                columns["product_name"]
            ].strip()

            if not product_name:
                continue

            # Skip repeated headers
            if product_name.lower() in [
                "description", "product", "item",
                "particulars", "particular"
            ]:
                continue

            def get_cell(column_name):

                column_index = columns.get(column_name)

                if column_index is None:
                    return None

                if column_index >= len(row):
                    return None

                return row[column_index].strip() or None

            quantity = extract_amount(
                get_cell("quantity")
            ) if get_cell("quantity") else None

            unit_price = extract_amount(
                get_cell("unit_price")
            ) if get_cell("unit_price") else None

            amount = extract_amount(
                get_cell("amount")
            ) if get_cell("amount") else None

            tax = extract_amount(
                get_cell("tax")
            ) if get_cell("tax") else None

            extracted_items.append({
                "product_name": product_name,
                "quantity": quantity,
                "unit_price": unit_price,
                "tax": tax,
                "amount": amount,
            })

    return extracted_items
