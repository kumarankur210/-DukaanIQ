
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from pdf_processor import detect_document_type
from llm_extractor import extract_invoice_with_llm


CENT = Decimal("0.01")


def money(value):
    amount = Decimal(str(value)).quantize(
        CENT,
        rounding=ROUND_HALF_UP,
    )

    if not amount.is_finite() or amount < 0:
        raise ValueError("Invalid amount.")

    return amount


def build_document_preview(extracted, requested_type=None):

    warnings = []

    if extracted.get("is_scanned"):
        warnings.append(
            "Scanned PDF detected. OCR processing may be required."
        )

    result = extract_invoice_with_llm(
        extracted=extracted,
        requested_type=requested_type,
    )

    document_type = result.get("document_type")

    if document_type not in ("purchase", "sales"):
        document_type = (
            requested_type
            if requested_type in ("purchase", "sales")
            else detect_document_type(
                extracted.get("full_text", "")
            )
        )

    if document_type not in ("purchase", "sales"):
        raise ValueError(
            "Could not identify document type. "
            "Please select Purchase Invoice or Sales Report."
        )

    document_number = result.get("document_number")

    if document_number:
        document_number = str(document_number).strip()[:50]
    else:
        warnings.append(
            "Document number was not detected."
        )

    document_date = None
    raw_date = result.get("document_date")

    if raw_date:
        try:
            document_date = date.fromisoformat(
                str(raw_date)
            )
        except (ValueError, TypeError):
            warnings.append(
                "Document date could not be validated."
            )

    if not document_date:
        warnings.append(
            "Please enter the document date manually."
        )

    supplier_name = result.get("supplier_name")

    if supplier_name:
        supplier_name = str(supplier_name).strip()[:150]

    if document_type == "purchase" and not supplier_name:
        warnings.append(
            "Supplier name was not detected."
        )

    try:
        total_amount = money(result.get("total_amount"))
    except (InvalidOperation, ValueError, TypeError):
        total_amount = Decimal("0.00")

    if total_amount <= 0:
        warnings.append(
            "Document total was not detected. "
            "Enter and verify the actual total."
        )

    items = []
    seen_rows = set()

    for item in result.get("items", []):

        name = str(
            item.get("product_name") or ""
        ).strip()

        if not name:
            continue

        try:
            raw_quantity = item.get("quantity")

            if (
                isinstance(raw_quantity, bool)
                or raw_quantity is None
            ):
                raise ValueError()

            quantity_decimal = Decimal(
                str(raw_quantity)
            )

            if (
                not quantity_decimal.is_finite()
                or quantity_decimal <= 0
                or quantity_decimal != quantity_decimal.to_integral_value()
            ):
                raise ValueError()

            quantity = int(quantity_decimal)

            if item.get("unit_price") is None:
                warnings.append(
                    f"Unit price missing for {name}. Row excluded."
                )
                continue

            unit_price = money(item["unit_price"])
            discount = money(item.get("discount") or 0)

            gross_total = (
                unit_price * quantity
            ).quantize(
                CENT,
                rounding=ROUND_HALF_UP,
            )

            raw_line_total = item.get("line_total")

            if document_type == "sales":

                if discount > gross_total:
                    warnings.append(
                        f"Discount exceeds gross amount for {name}. "
                        "Row excluded."
                    )
                    continue

                expected_net = (
                    gross_total - discount
                ).quantize(
                    CENT,
                    rounding=ROUND_HALF_UP,
                )

                if raw_line_total is None:
                    line_total = expected_net
                else:
                    line_total = money(raw_line_total)

                if abs(line_total - expected_net) > CENT:
                    warnings.append(
                        f"Gross amount minus discount does not match "
                        f"net line total for {name}. Please review."
                    )

            else:

                discount = Decimal("0.00")

                if raw_line_total is None:
                    line_total = gross_total
                else:
                    line_total = money(raw_line_total)

                if abs(line_total - gross_total) > CENT:
                    warnings.append(
                        f"Price and line total mismatch for {name}. "
                        "Please review."
                    )

            if line_total <= 0:
                warnings.append(
                    f"Invalid line total for {name}. Row excluded."
                )
                continue

            row_key = (
                name.lower(),
                quantity,
                unit_price,
                discount,
                line_total,
            )

            if row_key in seen_rows:
                continue

            seen_rows.add(row_key)

            items.append({
                "product_name": name[:150],
                "quantity": quantity,
                "unit_price": unit_price,
                "discount": discount,
                "line_total": line_total,
            })

        except (
            InvalidOperation,
            ValueError,
            TypeError,
        ):
            warnings.append(
                f"Could not validate product row: {name}. "
                "Row excluded."
            )

    if not items:
        warnings.append(
            "No valid product rows were extracted."
        )

    calculated_total = sum(
        (
            item["line_total"]
            for item in items
        ),
        Decimal("0.00"),
    ).quantize(
        CENT,
        rounding=ROUND_HALF_UP,
    )

    if (
        total_amount > 0
        and items
        and abs(total_amount - calculated_total) > Decimal("1.00")
    ):
        warnings.append(
            "Document total differs from item net total. "
            "Check taxes, discounts and additional charges."
        )

    return {
        "document_type": document_type,
        "document_number": document_number,
        "document_date": document_date,
        "supplier_name": supplier_name,
        "total_amount": total_amount,
        "items": items,
        "warnings": warnings,
    }
