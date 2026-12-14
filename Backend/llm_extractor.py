
import os
import json
from pathlib import Path
from decimal import Decimal, InvalidOperation

from dotenv import load_dotenv
from groq import Groq


# Load Backend/.env
load_dotenv(Path(__file__).resolve().parent / ".env", override=True)
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")


# Strict structured output schema
INVOICE_SCHEMA = {
    "type": "object",
    "properties": {
        "document_type": {
            "type": "string",
            "enum": ["purchase", "sales"]
        },
        "document_number": {
            "type": ["string", "null"]
        },
        "document_date": {
            "type": ["string", "null"]
        },
        "supplier_name": {
            "type": ["string", "null"]
        },
        "total_amount": {
            "type": ["number", "null"]
        },
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "product_name": {"type": "string"},
                    "quantity": {"type": ["integer", "null"]},
                    "unit_price": {"type": ["number", "null"]},
                    "line_total": {"type": ["number", "null"]}
                },
                "required": [
                    "product_name",
                    "quantity",
                    "unit_price",
                    "line_total"
                ],
                "additionalProperties": False
            }
        }
    },
    "required": [
        "document_type",
        "document_number",
        "document_date",
        "supplier_name",
        "total_amount",
        "items"
    ],
    "additionalProperties": False
}


def decimal_value(value):
    if value is None:
        return None

    try:
        result = Decimal(str(value))

        if not result.is_finite():
            return None

        return result.quantize(Decimal("0.01"))

    except (InvalidOperation, ValueError):
        return None


def extract_invoice_with_llm(extracted, requested_type=None):

    if not GROQ_API_KEY:
        raise RuntimeError(
            "GROQ_API_KEY is missing from Backend/.env"
        )

    full_text = extracted.get("full_text", "")

    # Include extracted tables as additional context.
    table_text = []

    for table in extracted.get("tables", []):
        for row in table.get("rows", []):
            table_text.append(" | ".join(
                str(cell or "") for cell in row
            ))

    document_text = full_text

    if table_text:
        document_text += "\n\nEXTRACTED TABLES:\n"
        document_text += "\n".join(table_text)

    if not document_text.strip():
        raise ValueError(
            "No readable text found in the PDF. OCR is required."
        )

    # Avoid sending excessively large documents.
    document_text = document_text[:30000]

    client = Groq(api_key=GROQ_API_KEY)

    system_prompt = """
You are an expert invoice and business document extraction system.

Extract information from the supplied grocery purchase invoice
or sales report.

Important rules:

1. Extract only information supported by the document.
2. Never invent supplier names, dates, quantities or prices.
3. Ignore watermarks, demo labels and document titles when
   identifying the supplier.
4. For purchase invoices, identify the actual supplier,
   not the Bill To customer.
5. Identify the final invoice amount from explicit total labels
   such as Grand Total, Invoice Total or Amount Payable.
6. Do not use subtotal as the final total when a grand total exists.
7. If the total is absent, return null. Never calculate an invoice
   total by adding products.
8. Extract every clearly identifiable product row.
9. Quantity must be a whole number.
10. If a field cannot be reliably identified, return null.
11. Preserve actual product names from the document.
12. Return the document date in YYYY-MM-DD format.
13. If the user supplied a document type, respect that type.

Return only the structured JSON required by the schema.
"""

    user_prompt = f"""
Requested document type: {requested_type or "auto-detect"}

Extract the following document:

---------------- DOCUMENT START ----------------

{document_text}

---------------- DOCUMENT END ----------------
"""

    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": user_prompt
            }
        ],
        temperature=0,
        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": "dukaaniq_invoice",
                "strict": True,
                "schema": INVOICE_SCHEMA
            }
        }
    )

    content = response.choices[0].message.content

    if not content:
        raise ValueError("The AI returned an empty response.")

    return json.loads(content)
