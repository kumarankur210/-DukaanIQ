
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from sqlalchemy.orm import Session

from models import (
    Product,
    Sale,
    SaleItem,
    PurchaseInvoice,
    PurchaseItem,
    InventoryMovement,
)

from upload_routes import PENDING_UPLOADS


CENT = Decimal("0.01")


def normalize_name(value):
    return " ".join(
        str(value).strip().lower().split()
    )


def to_decimal(value, field_name):
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(f"Invalid {field_name}.")

    if not amount.is_finite() or amount < 0:
        raise ValueError(
            f"{field_name} cannot be negative or invalid."
        )

    return amount.quantize(
        CENT,
        rounding=ROUND_HALF_UP,
    )


def convert_document_date(value):

    if isinstance(value, datetime):
        return value

    if hasattr(value, "year") and hasattr(value, "month"):
        return datetime(
            value.year,
            value.month,
            value.day,
        )

    try:
        return datetime.strptime(
            str(value),
            "%Y-%m-%d",
        )
    except (ValueError, TypeError):
        raise ValueError("Invalid document date.")


def confirm_upload(
    db: Session,
    upload_id: str,
    corrected_preview=None,
):

    pending = PENDING_UPLOADS.get(upload_id)

    if not pending:
        return {
            "success": False,
            "message": "Upload not found or already processed.",
        }

    try:
        preview = corrected_preview or pending["preview"]

        document_type = preview.get("document_type")

        document_number = str(
            preview.get("document_number") or ""
        ).strip()

        document_date = convert_document_date(
            preview.get("document_date")
        )

        supplier_name = str(
            preview.get("supplier_name") or ""
        ).strip()

        total_amount = to_decimal(
            preview.get("total_amount"),
            "Document total",
        )

        items = preview.get("items") or []

        # -----------------------------------------
        # BASIC VALIDATION
        # -----------------------------------------

        if document_type not in ("sales", "purchase"):
            raise ValueError("Invalid document type.")

        if not document_number:
            raise ValueError("Document number is required.")

        if len(document_number) > 50:
            raise ValueError(
                "Document number cannot exceed 50 characters."
            )

        if total_amount <= 0:
            raise ValueError(
                "Document total must be greater than zero."
            )

        if not items:
            raise ValueError(
                "At least one product is required."
            )

        if document_type == "purchase" and not supplier_name:
            raise ValueError("Supplier name is required.")

        if len(supplier_name) > 150:
            raise ValueError(
                "Supplier name cannot exceed 150 characters."
            )

        # -----------------------------------------
        # VALIDATE AND COMBINE PRODUCT ROWS
        # -----------------------------------------

        combined_items = {}

        for item in items:

            product_name = str(
                item.get("product_name") or ""
            ).strip()

            if not product_name:
                raise ValueError(
                    "Every product must have a name."
                )

            if len(product_name) > 150:
                raise ValueError(
                    f"Product name is too long: {product_name}"
                )

            try:
                quantity_value = Decimal(
                    str(item.get("quantity"))
                )
            except (
                InvalidOperation,
                TypeError,
                ValueError,
            ):
                raise ValueError(
                    f"Invalid quantity for {product_name}."
                )

            if (
                not quantity_value.is_finite()
                or quantity_value <= 0
                or quantity_value != quantity_value.to_integral_value()
            ):
                raise ValueError(
                    f"Quantity for {product_name} "
                    "must be a positive whole number."
                )

            quantity = int(quantity_value)

            unit_price = to_decimal(
                item.get("unit_price"),
                f"Unit price for {product_name}",
            )

            discount = to_decimal(
                item.get("discount", 0),
                f"Discount for {product_name}",
            )

            gross_line_total = (
                unit_price * quantity
            ).quantize(
                CENT,
                rounding=ROUND_HALF_UP,
            )

            raw_line_total = item.get("line_total")

            if document_type == "sales":

                if discount > gross_line_total:
                    raise ValueError(
                        f"Discount exceeds gross amount "
                        f"for {product_name}."
                    )

                expected_line_total = (
                    gross_line_total - discount
                ).quantize(
                    CENT,
                    rounding=ROUND_HALF_UP,
                )

                if (
                    raw_line_total is None
                    or raw_line_total == ""
                ):
                    line_total = expected_line_total
                else:
                    line_total = to_decimal(
                        raw_line_total,
                        f"Line total for {product_name}",
                    )

                if abs(
                    line_total - expected_line_total
                ) > CENT:
                    raise ValueError(
                        f"Net line total for {product_name} "
                        "does not match gross amount minus discount."
                    )

            else:

                discount = Decimal("0.00")

                if (
                    raw_line_total is None
                    or raw_line_total == ""
                ):
                    line_total = gross_line_total
                else:
                    line_total = to_decimal(
                        raw_line_total,
                        f"Line total for {product_name}",
                    )

                if abs(
                    line_total - gross_line_total
                ) > CENT:
                    raise ValueError(
                        f"Line total for {product_name} does not "
                        "match quantity multiplied by unit price."
                    )

            if line_total <= 0:
                raise ValueError(
                    f"Line total for {product_name} "
                    "must be greater than zero."
                )

            key = normalize_name(product_name)

            if key not in combined_items:
                combined_items[key] = {
                    "product_name": product_name,
                    "quantity": 0,
                    "gross_total": Decimal("0.00"),
                    "discount": Decimal("0.00"),
                    "line_total": Decimal("0.00"),
                }

            combined_items[key]["quantity"] += quantity

            combined_items[key]["gross_total"] += (
                gross_line_total
            )

            combined_items[key]["discount"] += discount

            combined_items[key]["line_total"] += line_total

        # -----------------------------------------
        # CALCULATE DOCUMENT TOTALS
        # -----------------------------------------

        calculated_items_total = sum(
            (
                item["line_total"]
                for item in combined_items.values()
            ),
            Decimal("0.00"),
        ).quantize(
            CENT,
            rounding=ROUND_HALF_UP,
        )

        # -----------------------------------------
        # CHECK DUPLICATE DOCUMENT
        # -----------------------------------------

        if document_type == "sales":

            existing_sale = (
                db.query(Sale)
                .filter(
                    Sale.bill_number == document_number
                )
                .first()
            )

            if existing_sale:
                raise ValueError(
                    "A sales bill with this number already exists."
                )

        else:

            existing_purchase = (
                db.query(PurchaseInvoice)
                .filter(
                    PurchaseInvoice.invoice_number == document_number
                )
                .first()
            )

            if existing_purchase:
                raise ValueError(
                    "A purchase invoice with this number already exists."
                )

        # -----------------------------------------
        # MATCH EXISTING INVENTORY PRODUCTS
        # -----------------------------------------

        active_products = (
            db.query(Product)
            .filter(Product.is_active == True)
            .all()
        )

        product_lookup = {}

        for product in active_products:

            key = normalize_name(product.product_name)

            if key in product_lookup:
                raise ValueError(
                    "Duplicate product names found in inventory: "
                    f"{product.product_name}. "
                    "Resolve the duplicate before uploading."
                )

            product_lookup[key] = product

        matched_items = []

        for item in combined_items.values():

            product = product_lookup.get(
                normalize_name(item["product_name"])
            )

            if not product:
                raise ValueError(
                    f"Product '{item['product_name']}' "
                    "does not exist in inventory. Add it first."
                )

            quantity = item["quantity"]

            if document_type == "sales":

                if product.stock_quantity < quantity:
                    raise ValueError(
                        f"Insufficient stock for {product.product_name}. "
                        f"Available: {product.stock_quantity}, "
                        f"Required: {quantity}."
                    )

            unit_price = (
                item["gross_total"] / Decimal(quantity)
            ).quantize(
                CENT,
                rounding=ROUND_HALF_UP,
            )

            matched_items.append({
                "product": product,
                "quantity": quantity,
                "unit_price": unit_price,
                "gross_total": item["gross_total"],
                "discount": item["discount"],
                "line_total": item["line_total"],
            })

        # -----------------------------------------
        # PROCESS SALES DOCUMENT
        # -----------------------------------------

        if document_type == "sales":

            gross_sales_total = sum(
                (
                    item["gross_total"]
                    for item in matched_items
                ),
                Decimal("0.00"),
            ).quantize(
                CENT,
                rounding=ROUND_HALF_UP,
            )

            total_discount = sum(
                (
                    item["discount"]
                    for item in matched_items
                ),
                Decimal("0.00"),
            ).quantize(
                CENT,
                rounding=ROUND_HALF_UP,
            )

            sale = Sale(
                bill_number=document_number,
                sale_date=document_date,
                gross_total=gross_sales_total,
                discount_amount=total_discount,
                net_total=total_amount,
            )

            db.add(sale)
            db.flush()

            for item in matched_items:

                product = item["product"]
                quantity = item["quantity"]

                stock_before = int(
                    product.stock_quantity
                )

                stock_after = stock_before - quantity

                product.stock_quantity = stock_after

                db.add(
                    SaleItem(
                        sale_id=sale.sale_id,
                        product_id=product.product_id,
                        quantity=quantity,
                        unit_selling_price=item["unit_price"],
                        unit_cost_price=product.purchase_price,
                        line_total=item["line_total"],
                    )
                )

                db.add(
                    InventoryMovement(
                        product_id=product.product_id,
                        movement_type="sale",
                        quantity_change=-quantity,
                        stock_before=stock_before,
                        stock_after=stock_after,
                        notes=f"Sales upload: {document_number}",
                    )
                )

        # -----------------------------------------
        # PROCESS PURCHASE DOCUMENT
        # -----------------------------------------

        else:

            purchase = PurchaseInvoice(
                invoice_number=document_number,
                supplier_name=supplier_name,
                invoice_date=document_date,
                total_amount=total_amount,
            )

            db.add(purchase)
            db.flush()

            for item in matched_items:

                product = item["product"]
                quantity = item["quantity"]

                stock_before = int(
                    product.stock_quantity
                )

                stock_after = stock_before + quantity

                product.stock_quantity = stock_after

                product.purchase_price = item["unit_price"]

                db.add(
                    PurchaseItem(
                        purchase_invoice_id=purchase.purchase_invoice_id,
                        product_id=product.product_id,
                        product_name=product.product_name,
                        quantity=quantity,
                        unit_cost=item["unit_price"],
                        line_total=item["line_total"],
                    )
                )

                db.add(
                    InventoryMovement(
                        product_id=product.product_id,
                        movement_type="purchase",
                        quantity_change=quantity,
                        stock_before=stock_before,
                        stock_after=stock_after,
                        notes=f"Purchase upload: {document_number}",
                    )
                )

        # -----------------------------------------
        # COMMIT DATABASE TRANSACTION
        # -----------------------------------------

        db.commit()

        PENDING_UPLOADS.pop(upload_id, None)

        return {
            "success": True,
            "message": (
                "Sales document confirmed successfully."
                if document_type == "sales"
                else "Purchase invoice confirmed successfully."
            ),
            "document_type": document_type,
            "document_number": document_number,
            "total_amount": str(total_amount),
            "items_total": str(calculated_items_total),
            "products_processed": len(matched_items),
        }

    except ValueError as error:

        db.rollback()

        return {
            "success": False,
            "message": str(error),
        }

    except Exception as error:

        db.rollback()

        print(
            "UPLOAD CONFIRMATION ERROR:",
            repr(error),
        )

        return {
            "success": False,
            "message": (
                "Database confirmation failed. "
                "Check the backend terminal."
            ),
        }
