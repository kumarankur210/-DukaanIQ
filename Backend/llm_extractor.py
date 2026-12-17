
import os
import json
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq


load_dotenv(
    Path(__file__).resolve().parent / ".env",
    override=True,
)

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv(
    "GROQ_MODEL",
    "openai/gpt-oss-20b",
)


INVOICE_SCHEMA = {
    "type": "object",
    "properties": {
        "document_type": {
            "type": "string",
            "enum": ["purchase", "sales"],
        },
        "document_number": {
            "type": ["string", "null"],
        },
        "document_date": {
            "type": ["string", "null"],
        },
        "supplier_name": {
            "type": ["string", "null"],
        },
        "total_amount": {
            "type": ["number", "null"],
        },
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "product_name": {
                        "type": "string",
                    },
                    "quantity": {
                        "type": ["integer", "null"],
                    },
                    "unit_price": {
                        "type": ["number", "null"],
                    },
                    "discount": {
                        "type": ["number", "null"],
                    },
                    "line_total": {
                        "type": ["number", "null"],
                    },
                },
                "required": [
                    "product_name",
                    "quantity",
                    "unit_price",
                    "discount",
                    "line_total",
                ],
                "additionalProperties": False,
            },
        },
    },
    "required": [
        "document_type",
        "document_number",
        "document_date",
        "supplier_name",
        "total_amount",
        "items",
    ],
    "additionalProperties": False,
}


def extract_invoice_with_llm(extracted, requested_type=None):

    if not GROQ_API_KEY:
        raise RuntimeError(
            "GROQ_API_KEY is missing from Backend/.env"
        )

    full_text = extracted.get("full_text", "")

    table_text = []

    for table in extracted.get("tables", []):
        for row in table.get("rows", []):
            table_text.append(
                " | ".join(
                    str(cell or "")
                    for cell in row
                )
            )

    document_text = full_text

    if table_text:
        document_text += "\n\nEXTRACTED TABLES:\n"
        document_text += "\n".join(table_text)

    if not document_text.strip():
        raise ValueError(
            "No readable text found in the PDF. OCR is required."
        )

    document_text = document_text[:30000]

    if requested_type == "sales":

        document_instructions = """
The user selected SALES REPORT. Treat this as a sales report.

DOCUMENT INFORMATION:
- document_number: report number, daily sales report number,
  or sales document number.
- document_date: report date or sales date.
- supplier_name: always null for a sales report.
- total_amount: final NET sales total, not gross sales.

PRODUCT ROWS:
Extract only actual product rows.

For every product row:
- product_name: exact product name.
- quantity: total units sold, as a whole number.
- unit_price: gross selling price per unit before discount.
- discount: total discount for the complete product row.
- line_total: final NET amount for the complete product row.

When the report contains gross amount, discount and net amount
columns, map them as follows:

gross amount = quantity * unit_price
discount = total row discount
line_total = gross amount - discount

If the report explicitly provides a net row total, use that value.
If there is no product discount, use zero.

Do not confuse a product's total row amount with its unit price.
If only a gross row amount is available, derive unit_price by
dividing the gross row amount by quantity when the division is
clear and reliable.

Do not include:
- Payment summary rows.
- Cash, UPI or card totals as products.
- Grand total or subtotal rows as products.
- Transaction count as product quantity.
- Total units summary as a product row.

Do not invent individual bills from an aggregated daily report.
"""

    elif requested_type == "purchase":

        document_instructions = """
The user selected PURCHASE INVOICE.

DOCUMENT INFORMATION:
- document_number: invoice number or bill number.
- document_date: invoice date.
- supplier_name: actual supplier or vendor, not the buyer.
- total_amount: final invoice grand total or amount payable.

PRODUCT ROWS:
Extract every actual product row.

For each product:
- product_name: exact product name.
- quantity: purchased quantity as a whole number.
- unit_price: purchase price per unit.
- discount: zero unless a product-level discount is explicitly shown.
- line_total: actual product row amount.

Do not use subtotal if a grand total exists.
Do not include tax summary or payment summary as product rows.
"""

    else:

        document_instructions = """
Identify whether the document is a purchase invoice or sales report.
Use the corresponding rules.

Extract only information supported by the document.
Do not invent missing values.
"""

    system_prompt = f"""
You are an accurate grocery business document extraction system.

GENERAL RULES:
1. Extract only information supported by the document.
2. Never invent document numbers, dates, quantities or prices.
3. Preserve actual product names.
4. Quantity must be a positive whole number.
5. Return document_date in YYYY-MM-DD format.
6. If a field cannot be identified reliably, return null.
7. Extract actual product rows, not summary rows.
8. Never treat transaction count as product quantity.
9. Never treat payment totals as product rows.
10. Return only JSON matching the supplied schema.

DOCUMENT-SPECIFIC INSTRUCTIONS:
{document_instructions}
"""

    user_prompt = f"""
Requested document type: {requested_type or "auto-detect"}

Read the following document carefully.
Use both the extracted text and table rows.

---------------- DOCUMENT START ----------------

{document_text}

---------------- DOCUMENT END ----------------
"""

    client = Groq(api_key=GROQ_API_KEY)

    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {
                "role": "system",
                "content": system_prompt,
            },
            {
                "role": "user",
                "content": user_prompt,
            },
        ],
        temperature=0,
        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": "dukaaniq_document",
                "strict": True,
                "schema": INVOICE_SCHEMA,
            },
        },
    )

    content = response.choices[0].message.content

    if not content:
        raise ValueError(
            "The AI returned an empty response."
        )

    try:
        return json.loads(content)
    except json.JSONDecodeError as error:
        raise ValueError(
            "The AI returned invalid JSON."
        ) from error
