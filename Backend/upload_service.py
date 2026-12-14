
from datetime import date
from decimal import Decimal, InvalidOperation

from pdf_processor import detect_document_type
from llm_extractor import extract_invoice_with_llm


def build_document_preview(extracted, requested_type=None):

    warnings = []

    if extracted.get("is_scanned"):
        warnings.append(
            "Scanned PDF detected. OCR processing may be required."
        )

    # LLM extraction
    result = extract_invoice_with_llm(
        extracted=extracted,
        requested_type=requested_type
    )

    document_type = result.get("document_type")

    if document_type not in ["purchase", "sales"]:
        document_type = (
            requested_type
            if requested_type in ["purchase", "sales"]
            else detect_document_type(
                extracted.get("full_text", "")
            )
        )

    if document_type not in ["purchase", "sales"]:
        raise ValueError(
            "Could not identify document type. "
            "Please select Purchase Invoice or Sales Report."
        )

    # Document number
    document_number = result.get("document_number")

    if document_number:
        document_number = str(document_number).strip()[:50]

    if not document_number:
        warnings.append("Document number was not detected.")

    # Document date
    document_date = None

    raw_date = result.get("document_date")

    if raw_date:
        try:
            document_date = date.fromisoformat(raw_date)
        except (ValueError, TypeError):
            warnings.append("Document date could not be validated.")

    if not document_date:
        warnings.append("Please enter the document date manually.")

    # Supplier
    supplier_name = result.get("supplier_name")

    if supplier_name:
        supplier_name = str(supplier_name).strip()[:150]

    if document_type == "purchase" and not supplier_name:
        warnings.append("Supplier name was not detected.")

    # Invoice total
    total_amount = None

    try:
        total_amount = Decimal(
            str(result.get("total_amount"))
        ).quantize(Decimal("0.01"))

        if not total_amount.is_finite() or total_amount < 0:
            total_amount = None

    except (InvalidOperation, ValueError, TypeError):
        total_amount = None

    if total_amount is None:
        total_amount = Decimal("0.00")
        warnings.append(
            "Invoice total was not detected. "
            "Enter and verify the actual total."
        )

    elif total_amount == Decimal("0.00"):
        warnings.append(
            "The extracted invoice total is zero. "
            "Verify it before confirmation."
        )

    # Product rows
    items = []
    seen_rows = set()

    for item in result.get("items", []):

        name = str(item.get("product_name") or "").strip()

        if not name:
            continue

        try:
            quantity = item.get("quantity")

            if (
                isinstance(quantity, bool)
                or not isinstance(quantity, int)
                or quantity <= 0
            ):
                warnings.append(
                    f"Invalid quantity for {name}. Row excluded."
                )
                continue

            unit_price = Decimal(
                str(item.get("unit_price"))
            ).quantize(Decimal("0.01"))

            if not unit_price.is_finite() or unit_price < 0:
                raise ValueError()

            raw_line_total = item.get("line_total")

            if raw_line_total is None:
                line_total = (
                    unit_price * quantity
                ).quantize(Decimal("0.01"))
            else:
                line_total = Decimal(
                    str(raw_line_total)
                ).quantize(Decimal("0.01"))

            if not line_total.is_finite() or line_total < 0:
                raise ValueError()

            # Check consistency between quantity, price and total.
            expected_total = (
                unit_price * quantity
            ).quantize(Decimal("0.01"))

            if abs(line_total - expected_total) > Decimal("0.01"):
                warnings.append(
                    f"Price and line total mismatch for {name}. "
                    "Please review this row."
                )

            row_key = (
                name.lower(),
                quantity,
                unit_price,
                line_total
            )

            if row_key in seen_rows:
                continue

            seen_rows.add(row_key)

            items.append({
                "product_name": name[:150],
                "quantity": quantity,
                "unit_price": unit_price,
                "line_total": line_total
            })

        except (InvalidOperation, ValueError, TypeError):
            warnings.append(
                f"Could not validate product row: {name}. "
                "Row excluded."
            )

    if not items:
        warnings.append(
            "No valid product rows were extracted."
        )

    calculated_total = sum(
        (item["line_total"] for item in items),
        Decimal("0.00")
    )

    if (
        total_amount > 0
        and items
        and abs(total_amount - calculated_total) > Decimal("1.00")
    ):
        warnings.append(
            "Invoice total differs from item total. "
            "Check GST, discounts and additional charges."
        )

    return {
        "document_type": document_type,
        "document_number": document_number,
        "document_date": document_date,
        "supplier_name": supplier_name,
        "total_amount": total_amount,
        "items": items,
        "warnings": warnings
    }
