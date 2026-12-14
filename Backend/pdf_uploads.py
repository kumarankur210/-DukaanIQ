
import io
import json
import re
import shutil
from datetime import datetime, date, time
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pdfplumber
from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
)
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from database import SessionLocal
from models import (
    Product,
    Sale,
    SaleItem,
    PurchaseInvoice,
    PurchaseItem,
    InventoryMovement,
)

router = APIRouter(prefix="/uploads", tags=["PDF Uploads"])

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
PENDING_DIR = UPLOAD_DIR / "pending"
PROCESSED_DIR = UPLOAD_DIR / "processed"

MAX_FILE_SIZE = 10 * 1024 * 1024

for folder in (PENDING_DIR, PROCESSED_DIR):
    folder.mkdir(parents=True, exist_ok=True)

AMOUNT_PATTERN = re.compile(r"-?\d[\d,]*(?:\.\d+)?")

SUMMARY_WORDS = (
    "subtotal",
    "sub total",
    "grand total",
    "net total",
    "taxable amount",
    "total amount",
    "discount",
    "cgst",
    "sgst",
    "igst",
    "total tax",
)

class ConfirmUploadRequest(BaseModel):
    product_mappings: dict[str, int] = Field(default_factory=dict)
    ignored_rows: list[int] = Field(default_factory=list)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def normalize_text(value):
    value = str(value or "").lower()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())

def parse_decimal(value):
    if value is None:
        return None

    matches = AMOUNT_PATTERN.findall(
        str(value).replace(",", "")
    )

    if not matches:
        return None

    try:
        return Decimal(matches[-1])
    except Exception:
        return None

def match_product(text, products):
    normalized_row = f" {normalize_text(text)} "

    ordered_products = sorted(
        products,
        key=lambda product: len(normalize_text(product.product_name)),
        reverse=True,
    )

    for product in ordered_products:
        normalized_name = normalize_text(product.product_name)

        if normalized_name and (
            f" {normalized_name} " in normalized_row
        ):
            return product

    return None

def find_header_index(headers, keywords):
    for index, value in enumerate(headers):
        normalized = normalize_text(value)

        for keyword in keywords:
            if keyword in normalized:
                return index

    return None

def is_summary_row(cells):
    row_text = normalize_text(" ".join(cells))

    return any(word in row_text for word in SUMMARY_WORDS)

def parse_table_items(tables, products):
    items = []
    warnings = []

    for table in tables:
        if not table:
            continue

        headers = []
        quantity_index = None
        rate_index = None
        amount_index = None

        for row in table:
            cells = [
                str(cell).strip() if cell is not None else ""
                for cell in row
            ]

            if not any(cells):
                continue

            normalized_row = normalize_text(" ".join(cells))

            is_header = (
                "qty" in normalized_row
                or "quantity" in normalized_row
            ) and (
                "rate" in normalized_row
                or "price" in normalized_row
                or "amount" in normalized_row
                or "total" in normalized_row
            )

            if is_header:
                headers = cells

                quantity_index = find_header_index(
                    headers,
                    ["quantity", "qty", "units", "nos", "pcs"],
                )

                rate_index = find_header_index(
                    headers,
                    ["unit price", "rate", "price", "mrp"],
                )

                amount_index = find_header_index(
                    headers,
                    ["amount", "line total", "total", "value"],
                )

                continue

            if is_summary_row(cells):
                continue

            row_text = " ".join(cells)
            matched_product = match_product(row_text, products)

            text_cells = [
                cell for cell in cells
                if cell.strip()
                and parse_decimal(cell) is None
                and normalize_text(cell) not in [
                    "sr no",
                    "s no",
                    "description",
                    "product",
                    "item",
                    "particulars",
                ]
            ]

            if matched_product:
                product_name = matched_product.product_name
            elif text_cells:
                product_name = text_cells[0].strip()
            else:
                continue

            numeric_values = [
                parse_decimal(cell)
                for cell in cells
                if parse_decimal(cell) is not None
            ]

            quantity = None
            unit_price = None
            line_total = None

            if quantity_index is not None and quantity_index < len(cells):
                quantity = parse_decimal(cells[quantity_index])

            if rate_index is not None and rate_index < len(cells):
                unit_price = parse_decimal(cells[rate_index])

            if amount_index is not None and amount_index < len(cells):
                line_total = parse_decimal(cells[amount_index])

            # Fallback when the PDF has no recognizable column headings.
            if quantity is None and len(numeric_values) >= 2:
                if len(numeric_values) >= 3:
                    quantity = numeric_values[-3]
                    unit_price = unit_price or numeric_values[-2]
                    line_total = line_total or numeric_values[-1]
                else:
                    quantity = numeric_values[-2]
                    line_total = line_total or numeric_values[-1]

            if quantity is None or quantity <= 0:
                continue

            if quantity != quantity.to_integral_value():
                warnings.append(
                    f"Could not safely interpret quantity for {product_name}."
                )
                continue

            quantity = int(quantity)

            if line_total is None and unit_price is not None:
                line_total = unit_price * quantity

            if unit_price is None and line_total is not None:
                unit_price = line_total / quantity

            if unit_price is None or line_total is None:
                continue

            if unit_price < 0 or line_total < 0:
                continue

            items.append({
                "row_index": len(items),
                "product_name": product_name,
                "product_id": (
                    matched_product.product_id
                    if matched_product else None
                ),
                "quantity": quantity,
                "unit_price": float(unit_price),
                "line_total": float(line_total),
            })

    return items, warnings

def parse_text_items(text, products):
    items = []

    for line in text.splitlines():
        matched_product = match_product(line, products)

        if not matched_product:
            continue

        remaining = re.sub(
            re.escape(matched_product.product_name),
            " ",
            line,
            flags=re.IGNORECASE,
        )

        numbers = [
            Decimal(value.replace(",", ""))
            for value in AMOUNT_PATTERN.findall(remaining)
        ]

        if len(numbers) < 2:
            continue

        if len(numbers) >= 3:
            quantity = numbers[-3]
            unit_price = numbers[-2]
            line_total = numbers[-1]
        else:
            quantity = numbers[-2]
            line_total = numbers[-1]
            unit_price = line_total / quantity if quantity else Decimal("0")

        if (
            quantity <= 0
            or quantity != quantity.to_integral_value()
            or unit_price < 0
            or line_total < 0
        ):
            continue

        items.append({
            "row_index": len(items),
            "product_name": matched_product.product_name,
            "product_id": matched_product.product_id,
            "quantity": int(quantity),
            "unit_price": float(unit_price),
            "line_total": float(line_total),
        })

    return items

def extract_document_number(text, upload_type, upload_id):
    pattern = (
        r"\b(?:invoice|bill|receipt|voucher|reference|document)"
        r"\s*(?:no\.?|number|#)\s*[:\-]?\s*"
        r"([A-Za-z0-9][A-Za-z0-9/_-]+)"
    )

    match = re.search(pattern, text, flags=re.IGNORECASE)

    if match:
        return match.group(1).strip()

    prefix = "DIQ-S" if upload_type == "sales" else "DIQ-P"
    return f"{prefix}-{upload_id[:10].upper()}"

def extract_document_date(text):
    date_pattern = re.compile(
        r"\b("
        r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4}"
        r"|\d{4}-\d{2}-\d{2}"
        r"|\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}"
        r")\b"
    )

    match = date_pattern.search(text)

    if not match:
        return date.today()

    value = match.group(1)

    formats = [
        "%d/%m/%Y",
        "%d-%m-%Y",
        "%d/%m/%y",
        "%d-%m-%y",
        "%Y-%m-%d",
        "%d %b %Y",
        "%d %B %Y",
    ]

    for date_format in formats:
        try:
            return datetime.strptime(value, date_format).date()
        except ValueError:
            continue

    return date.today()

def extract_labeled_amount(text, labels):
    lines = text.splitlines()

    for label in labels:
        for line in lines:
            if label in line.lower():
                value = parse_decimal(line)

                if value is not None:
                    return value

    return None

def extract_supplier_name(text):
    pattern = re.compile(
        r"(?:supplier|vendor|seller|billed\s+by)"
        r"\s*[:\-]\s*(.+)",
        re.IGNORECASE,
    )

    for line in text.splitlines():
        match = pattern.search(line)

        if match:
            return match.group(1).strip()[:150]

    return "Supplier not identified"

def parse_pdf(pdf_bytes, upload_type, products, upload_id):
    all_text = []
    all_tables = []

    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            if len(pdf.pages) == 0:
                raise HTTPException(
                    status_code=400,
                    detail="The PDF has no pages."
                )

            for page in pdf.pages:
                all_text.append(page.extract_text() or "")

                for table in page.extract_tables() or []:
                    all_tables.append(table)

    except HTTPException:
        raise

    except Exception as error:
        print("PDF EXTRACTION ERROR:", repr(error))

        raise HTTPException(
            status_code=400,
            detail="Could not read this PDF. Please check that it is valid."
        )

    text = "\n".join(all_text).strip()

    if not text:
        raise HTTPException(
            status_code=400,
            detail=(
                "This PDF has no selectable text. "
                "Scanned image PDFs require OCR support."
            )
        )

    items, warnings = parse_table_items(
        all_tables,
        products
    )

    if not items:
        items = parse_text_items(text, products)

    document_date = extract_document_date(text)

    document_number = extract_document_number(
        text,
        upload_type,
        upload_id,
    )

    supplier_name = (
        extract_supplier_name(text)
        if upload_type == "purchase"
        else None
    )

    item_total = sum(
        (
            Decimal(str(item["line_total"]))
            for item in items
        ),
        Decimal("0.00")
    )

    discount = extract_labeled_amount(
        text,
        ["discount amount", "discount", "less discount"],
    ) or Decimal("0.00")

    subtotal = extract_labeled_amount(
        text,
        ["gross total", "sub total", "subtotal", "taxable amount"],
    )

    final_total = extract_labeled_amount(
        text,
        [
            "grand total",
            "net payable",
            "amount payable",
            "invoice total",
            "bill total",
            "net amount",
            "total amount",
        ],
    )

    if upload_type == "sales":
        gross_total = (
            subtotal
            if subtotal is not None
            else item_total
            if items
            else final_total or Decimal("0.00")
        )

        net_total = (
            final_total
            if final_total is not None
            else max(gross_total - discount, Decimal("0.00"))
        )

    else:
        gross_total = item_total or final_total or Decimal("0.00")
        net_total = final_total or gross_total

    if not items:
        warnings.append(
            "No product line items were extracted. "
            "This document can be saved as a summary, "
            "but stock will not change."
        )

    unmatched = [
        item for item in items
        if item["product_id"] is None
    ]

    if unmatched:
        warnings.append(
            f"{len(unmatched)} line item(s) need product matching "
            "before confirmation, or must be explicitly ignored."
        )

    if upload_type == "purchase" and supplier_name == "Supplier not identified":
        warnings.append(
            "Supplier name was not detected. Review the document before confirming."
        )

    return {
        "document_date": document_date.isoformat(),
        "document_number": document_number,
        "supplier_name": supplier_name,
        "gross_total": float(gross_total),
        "discount_amount": float(discount),
        "net_total": float(net_total),
        "items": items,
        "warnings": warnings,
    }

def load_pending_record(upload_id):
    try:
        upload_id = str(uuid4()) if not upload_id else str(upload_id)
        record_path = PENDING_DIR / f"{upload_id}.json"

        if not record_path.exists():
            raise HTTPException(
                status_code=404,
                detail="Pending upload not found or already confirmed."
            )

        return record_path, json.loads(
            record_path.read_text(encoding="utf-8")
        )

    except HTTPException:
        raise

@router.post("/preview")
async def preview_upload(
    upload_type: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    upload_type = upload_type.lower().strip()

    if upload_type not in ["sales", "purchase"]:
        raise HTTPException(
            status_code=400,
            detail="Upload type must be sales or purchase."
        )

    filename = file.filename or "document.pdf"

    if Path(filename).suffix.lower() != ".pdf":
        raise HTTPException(
            status_code=400,
            detail="Please upload a PDF file."
        )

    pdf_bytes = await file.read()

    if len(pdf_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="PDF is too large. Maximum file size is 10 MB."
        )

    if not pdf_bytes.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=400,
            detail="The uploaded file is not a valid PDF."
        )

    products = (
        db.query(Product)
        .filter(Product.is_active == True)
        .all()
    )

    upload_id = str(uuid4())

    parsed = parse_pdf(
        pdf_bytes,
        upload_type,
        products,
        upload_id,
    )

    record = {
        "upload_id": upload_id,
        "upload_type": upload_type,
        "filename": filename,
        "status": "pending",
        "created_at": datetime.now().isoformat(),
        **parsed,
    }

    (PENDING_DIR / f"{upload_id}.pdf").write_bytes(pdf_bytes)

    (PENDING_DIR / f"{upload_id}.json").write_text(
        json.dumps(record, indent=2),
        encoding="utf-8",
    )

    return {
        **record,
        "products": [
            {
                "product_id": product.product_id,
                "product_name": product.product_name,
                "stock_quantity": int(product.stock_quantity or 0),
                "selling_price": float(product.selling_price or 0),
                "purchase_price": (
                    float(product.purchase_price)
                    if product.purchase_price is not None
                    else None
                ),
            }
            for product in products
        ],
    }

@router.post("/{upload_id}/confirm")
def confirm_upload(
    upload_id: str,
    confirmation: ConfirmUploadRequest,
    db: Session = Depends(get_db),
):
    record_path, record = load_pending_record(upload_id)

    ignored_rows = set(confirmation.ignored_rows)
    mappings = confirmation.product_mappings

    resolved_items = []

    for item in record["items"]:
        row_index = int(item["row_index"])

        if row_index in ignored_rows:
            continue

        product_id = mappings.get(
            str(row_index),
            item.get("product_id"),
        )

        if product_id is None:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Please match or explicitly ignore "
                    f"the line for {item['product_name']}."
                )
            )

        product = db.query(Product).filter(
            Product.product_id == int(product_id),
            Product.is_active == True,
        ).first()

        if not product:
            raise HTTPException(
                status_code=404,
                detail=f"Mapped product {product_id} does not exist."
            )

        quantity = int(item["quantity"])

        if quantity <= 0:
            raise HTTPException(
                status_code=400,
                detail="Line item quantities must be positive."
            )

        resolved_items.append({
            "source": item,
            "product": product,
            "quantity": quantity,
            "unit_price": Decimal(str(item["unit_price"])),
            "line_total": Decimal(str(item["line_total"])),
        })

    if record["upload_type"] == "sales":
        bill_number = record["document_number"]

        if db.query(Sale).filter(
            Sale.bill_number == bill_number
        ).first():
            raise HTTPException(
                status_code=409,
                detail="This sales bill number already exists."
            )

        net_total = Decimal(str(record["net_total"]))

        if net_total <= 0:
            raise HTTPException(
                status_code=400,
                detail="The sales document has no valid total amount."
            )

        # Validate all stock requirements before changing anything.
        required_stock = {}

        for line in resolved_items:
            product_id = line["product"].product_id
            required_stock[product_id] = (
                required_stock.get(product_id, 0)
                + line["quantity"]
            )

        for product_id, required_quantity in required_stock.items():
            product = db.query(Product).filter(
                Product.product_id == product_id
            ).with_for_update().first()

            if product.stock_quantity < required_quantity:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"Insufficient stock for {product.product_name}. "
                        f"Available: {product.stock_quantity}, "
                        f"required: {required_quantity}."
                    )
                )

        try:
            sale_date = date.fromisoformat(record["document_date"])

            new_sale = Sale(
                bill_number=bill_number,
                sale_date=datetime.combine(
                    sale_date,
                    time(hour=12, minute=0)
                ),
                gross_total=Decimal(str(record["gross_total"])),
                discount_amount=Decimal(str(record["discount_amount"])),
                net_total=net_total,
            )

            db.add(new_sale)
            db.flush()

            for line in resolved_items:
                product = db.query(Product).filter(
                    Product.product_id == line["product"].product_id
                ).with_for_update().first()

                stock_before = int(product.stock_quantity)
                stock_after = stock_before - line["quantity"]

                product.stock_quantity = stock_after

                db.add(
                    SaleItem(
                        sale_id=new_sale.sale_id,
                        product_id=product.product_id,
                        quantity=line["quantity"],
                        unit_selling_price=line["unit_price"],
                        unit_cost_price=(
                            Decimal(str(product.purchase_price))
                            if product.purchase_price is not None
                            else None
                        ),
                        line_total=line["line_total"],
                    )
                )

                db.add(
                    InventoryMovement(
                        product_id=product.product_id,
                        movement_type="sale",
                        quantity_change=-line["quantity"],
                        stock_before=stock_before,
                        stock_after=stock_after,
                        notes=f"PDF upload {bill_number}",
                    )
                )

            created_record_id = new_sale.sale_id
            created_count = 1

        except HTTPException:
            db.rollback()
            raise

        except Exception as error:
            db.rollback()
            print("SALES PDF CONFIRM ERROR:", repr(error))

            raise HTTPException(
                status_code=500,
                detail="Could not save the sales PDF data."
            )

    else:
        invoice_number = record["document_number"]

        if db.query(PurchaseInvoice).filter(
            PurchaseInvoice.invoice_number == invoice_number
        ).first():
            raise HTTPException(
                status_code=409,
                detail="This purchase invoice number already exists."
            )

        purchase_total = Decimal(str(record["net_total"]))

        if purchase_total <= 0:
            raise HTTPException(
                status_code=400,
                detail="The purchase document has no valid total amount."
            )

        try:
            invoice_date = date.fromisoformat(record["document_date"])

            new_invoice = PurchaseInvoice(
                invoice_number=invoice_number,
                supplier_name=record["supplier_name"] or "Supplier not identified",
                invoice_date=datetime.combine(
                    invoice_date,
                    time(hour=12, minute=0)
                ),
                total_amount=purchase_total,
            )

            db.add(new_invoice)
            db.flush()

            for line in resolved_items:
                product = db.query(Product).filter(
                    Product.product_id == line["product"].product_id
                ).with_for_update().first()

                stock_before = int(product.stock_quantity)
                stock_after = stock_before + line["quantity"]

                product.stock_quantity = stock_after
                product.purchase_price = line["unit_price"]

                db.add(
                    PurchaseItem(
                        purchase_invoice_id=new_invoice.purchase_invoice_id,
                        product_id=product.product_id,
                        product_name=line["source"]["product_name"],
                        quantity=line["quantity"],
                        unit_cost=line["unit_price"],
                        line_total=line["line_total"],
                    )
                )

                db.add(
                    InventoryMovement(
                        product_id=product.product_id,
                        movement_type="purchase",
                        quantity_change=line["quantity"],
                        stock_before=stock_before,
                        stock_after=stock_after,
                        notes=f"PDF upload {invoice_number}",
                    )
                )

            created_record_id = new_invoice.purchase_invoice_id
            created_count = 1

        except HTTPException:
            db.rollback()
            raise

        except Exception as error:
            db.rollback()
            print("PURCHASE PDF CONFIRM ERROR:", repr(error))

            raise HTTPException(
                status_code=500,
                detail="Could not save the purchase PDF data."
            )

    try:
        db.commit()

    except Exception as error:
        db.rollback()
        print("PDF DATABASE COMMIT ERROR:", repr(error))

        raise HTTPException(
            status_code=500,
            detail="Database update failed. No upload was confirmed."
        )

    record["status"] = "confirmed"
    record["confirmed_at"] = datetime.now().isoformat()
    record["database_record_id"] = created_record_id
    record["imported_line_items"] = len(resolved_items)
    record["ignored_line_items"] = len(ignored_rows)

    if not resolved_items and record["items"]:
        record["warnings"].append(
            "No line items were imported, so stock was not changed."
        )

    elif not record["items"]:
        record["warnings"].append(
            "This was saved as a summary only. Stock was not changed."
        )

    try:
        record_path.write_text(
            json.dumps(record, indent=2),
            encoding="utf-8",
        )

        processed_json = PROCESSED_DIR / f"{upload_id}.json"
        processed_pdf = PROCESSED_DIR / f"{upload_id}.pdf"

        shutil.move(
            str(record_path),
            str(processed_json)
        )

        pending_pdf = PENDING_DIR / f"{upload_id}.pdf"

        if pending_pdf.exists():
            shutil.move(
                str(pending_pdf),
                str(processed_pdf)
            )

    except Exception as error:
        print("UPLOAD HISTORY FILE ERROR:", repr(error))

    message = (
        "Sales PDF confirmed and database updated."
        if record["upload_type"] == "sales"
        else "Purchase invoice confirmed and inventory updated."
    )

    return {
        "message": message,
        "upload_id": upload_id,
        "upload_type": record["upload_type"],
        "database_record_id": created_record_id,
        "imported_line_items": len(resolved_items),
        "ignored_line_items": len(ignored_rows),
        "warnings": record["warnings"],
    }

@router.get("/history")
def get_upload_history():
    history = []

    for folder, status in [
        (PENDING_DIR, "pending"),
        (PROCESSED_DIR, "confirmed"),
    ]:
        for record_path in folder.glob("*.json"):
            try:
                record = json.loads(
                    record_path.read_text(encoding="utf-8")
                )

                history.append({
                    "upload_id": record.get("upload_id"),
                    "filename": record.get("filename"),
                    "upload_type": record.get("upload_type"),
                    "document_number": record.get("document_number"),
                    "document_date": record.get("document_date"),
                    "net_total": record.get("net_total"),
                    "status": status,
                    "created_at": record.get("created_at"),
                    "warnings": record.get("warnings", []),
                })

            except Exception as error:
                print("UPLOAD HISTORY READ ERROR:", repr(error))

    history.sort(
        key=lambda item: item.get("created_at") or "",
        reverse=True,
    )

    return history