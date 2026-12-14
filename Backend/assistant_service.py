
import os
import json
import logging

from pathlib import Path
from datetime import datetime, timedelta

from dotenv import load_dotenv
from sqlalchemy.orm import Session
from sqlalchemy import func, literal_column

from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage

from models import Product, Sale, SaleItem, Customer


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env", override=True)

logger = logging.getLogger(__name__)


# --------------------------------------------------
# INITIALIZE GROQ MODEL
# --------------------------------------------------

def get_llm():

    api_key = os.getenv("GROQ_API_KEY")

    model_name = os.getenv(
        "GROQ_MODEL",
        "openai/gpt-oss-20b"
    )

    if not api_key:
        raise ValueError(
            "GROQ_API_KEY is missing from Backend/.env"
        )

    return ChatGroq(
        model=model_name,
        groq_api_key=api_key,
        temperature=0.1,
        max_tokens=1200
    )


# --------------------------------------------------
# FETCH BUSINESS DATA
# --------------------------------------------------

def get_business_data(db: Session):

    now = datetime.now()

    today_start = now.replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0
    )

    tomorrow = today_start + timedelta(days=1)
    last_30_days = now - timedelta(days=30)

    # 1. ACTIVE INVENTORY

    products = (
        db.query(Product)
        .filter(Product.is_active == True)
        .order_by(Product.product_name)
        .all()
    )

    inventory = []

    for product in products:

        selling_price = (
            float(product.selling_price)
            if product.selling_price is not None
            else None
        )

        purchase_price = (
            float(product.purchase_price)
            if product.purchase_price is not None
            else None
        )

        profit_per_unit = None
        profit_margin = None

        if (
            selling_price is not None
            and purchase_price is not None
            and selling_price > 0
        ):

            profit_per_unit = round(
                selling_price - purchase_price, 2
            )

            profit_margin = round(
                (profit_per_unit / selling_price) * 100, 2
            )

        inventory.append({
            "product": product.product_name,
            "category": (
                product.category.category_name
                if product.category else "Uncategorized"
            ),
            "stock": product.stock_quantity,
            "unit": product.unit,
            "reorder_level": product.reorder_level,
            "selling_price": selling_price,
            "purchase_price": purchase_price,
            "profit_per_unit": profit_per_unit,
            "profit_margin_percent": profit_margin,
            "low_stock": (
                product.stock_quantity <= product.reorder_level
            )
        })

    # 2. LOW-STOCK PRODUCTS

    low_stock = [
        item for item in inventory
        if item["low_stock"]
    ]

    # 3. TODAY'S SALES

    today_sales = (
        db.query(
            func.coalesce(func.sum(Sale.net_total), 0)
        )
        .filter(
            Sale.sale_date >= today_start,
            Sale.sale_date < tomorrow
        )
        .scalar()
    )

    today_transactions = (
        db.query(func.count(Sale.sale_id))
        .filter(
            Sale.sale_date >= today_start,
            Sale.sale_date < tomorrow
        )
        .scalar()
    )

    # 4. LAST 30 DAYS SALES

    monthly_sales = (
        db.query(
            func.coalesce(func.sum(Sale.net_total), 0)
        )
        .filter(
            Sale.sale_date >= last_30_days,
            Sale.sale_date < tomorrow
        )
        .scalar()
    )

    monthly_transactions = (
        db.query(func.count(Sale.sale_id))
        .filter(
            Sale.sale_date >= last_30_days,
            Sale.sale_date < tomorrow
        )
        .scalar()
    )

    average_order_value = (
        float(monthly_sales or 0) / int(monthly_transactions)
        if monthly_transactions
        else 0
    )

    # 5. TOP-SELLING PRODUCTS

    top_products = (
        db.query(
            Product.product_name,
            func.sum(SaleItem.quantity).label("units_sold"),
            func.sum(SaleItem.line_total).label("revenue")
        )
        .join(
            SaleItem,
            SaleItem.product_id == Product.product_id
        )
        .join(
            Sale,
            Sale.sale_id == SaleItem.sale_id
        )
        .filter(
            Sale.sale_date >= last_30_days,
            Sale.sale_date < tomorrow
        )
        .group_by(
            Product.product_id,
            Product.product_name
        )
        .order_by(
            func.sum(SaleItem.quantity).desc()
        )
        .limit(5)
        .all()
    )

    top_selling = []

    for row in top_products:

        top_selling.append({
            "product": row.product_name,
            "units_sold": int(row.units_sold or 0),
            "revenue": round(float(row.revenue or 0), 2)
        })

    # 6. ACTUAL PROFIT FROM RECORDED SALES

    sales_rows = (
        db.query(
            SaleItem.product_id,
            SaleItem.quantity,
            SaleItem.unit_selling_price,
            SaleItem.unit_cost_price
        )
        .join(
            Sale,
            Sale.sale_id == SaleItem.sale_id
        )
        .filter(
            Sale.sale_date >= last_30_days,
            Sale.sale_date < tomorrow
        )
        .all()
    )

    product_sales_profit = {}

    for row in sales_rows:

        product_id = row.product_id

        if product_id not in product_sales_profit:

            product_sales_profit[product_id] = {
                "units_sold": 0,
                "revenue": 0,
                "profit": 0,
                "cost_available": True
            }

        summary = product_sales_profit[product_id]

        quantity = int(row.quantity or 0)

        selling_price = (
            float(row.unit_selling_price)
            if row.unit_selling_price is not None
            else None
        )

        summary["units_sold"] += quantity

        if selling_price is not None:

            summary["revenue"] += selling_price * quantity

        if (
            row.unit_cost_price is None
            or selling_price is None
        ):

            summary["cost_available"] = False

        else:

            cost_price = float(row.unit_cost_price)

            summary["profit"] += (
                selling_price - cost_price
            ) * quantity

    # 7. PRODUCT PROFITABILITY

    profitability = []

    for product in products:

        product_id = product.product_id

        selling_price = (
            float(product.selling_price)
            if product.selling_price is not None
            else None
        )

        purchase_price = (
            float(product.purchase_price)
            if product.purchase_price is not None
            else None
        )

        sales_summary = product_sales_profit.get(
            product_id,
            {
                "units_sold": 0,
                "revenue": 0,
                "profit": 0,
                "cost_available": True
            }
        )

        profit_per_unit = None
        margin_percent = None

        if (
            selling_price is not None
            and purchase_price is not None
            and selling_price > 0
        ):

            profit_per_unit = round(
                selling_price - purchase_price, 2
            )

            margin_percent = round(
                (profit_per_unit / selling_price) * 100, 2
            )

        profitability.append({

            "product": product.product_name,
            "unit": product.unit,

            "selling_price": selling_price,
            "purchase_price": purchase_price,

            "profit_per_unit": profit_per_unit,
            "profit_margin_percent": margin_percent,

            "units_sold_last_30_days": (
                sales_summary["units_sold"]
            ),

            "revenue_last_30_days": round(
                sales_summary["revenue"], 2
            ),

            "realized_profit_last_30_days": (
                round(sales_summary["profit"], 2)
                if (
                    sales_summary["cost_available"]
                    and sales_summary["units_sold"] > 0
                )
                else None
            )
        })

    # 8. HIGHEST PROFIT PER UNIT

    highest_unit_profit = sorted(
        [
            item for item in profitability
            if item["profit_per_unit"] is not None
        ],
        key=lambda item: item["profit_per_unit"],
        reverse=True
    )[:5]

    # 9. HIGHEST TOTAL REALIZED PROFIT

    highest_total_profit = sorted(
        [
            item for item in profitability
            if (
                item["realized_profit_last_30_days"] is not None
                and item["units_sold_last_30_days"] > 0
            )
        ],
        key=lambda item: item["realized_profit_last_30_days"],
        reverse=True
    )[:5]

    # 10. PAYMENT METHOD ANALYTICS

    payment_rows = (
        db.query(
            Sale.payment_method,
            func.count(Sale.sale_id).label("transactions"),
            func.coalesce(
                func.sum(Sale.net_total), 0
            ).label("revenue")
        )
        .filter(
            Sale.sale_date >= last_30_days,
            Sale.sale_date < tomorrow
        )
        .group_by(Sale.payment_method)
        .order_by(
            func.sum(Sale.net_total).desc()
        )
        .all()
    )

    payment_breakdown = []

    for row in payment_rows:

        payment_breakdown.append({
            "payment_method": row.payment_method or "Unknown",
            "transactions": int(row.transactions or 0),
            "revenue": round(float(row.revenue or 0), 2)
        })

    # 11. CUSTOMER ANALYTICS

    customer_rows = (
        db.query(
            Customer.customer_id,
            Customer.customer_name,
            func.count(Sale.sale_id).label("total_orders"),
            func.coalesce(
                func.sum(Sale.net_total), 0
            ).label("total_spent")
        )
        .join(
            Sale,
            Sale.customer_id == Customer.customer_id
        )
        .filter(
            Sale.sale_date >= last_30_days,
            Sale.sale_date < tomorrow
        )
        .group_by(
            Customer.customer_id,
            Customer.customer_name
        )
        .order_by(
            func.sum(Sale.net_total).desc()
        )
        .all()
    )

    customer_summaries = []

    for row in customer_rows:

        customer_summaries.append({
            "customer_id": row.customer_id,
            "customer_name": row.customer_name,
            "total_orders": int(row.total_orders or 0),
            "total_spent": round(
                float(row.total_spent or 0), 2
            ),
            "average_order_value": round(
                float(row.total_spent or 0) /
                int(row.total_orders or 1),
                2
            )
        })

    top_customers = customer_summaries[:10]

    repeat_customers = [
        customer for customer in customer_summaries
        if customer["total_orders"] > 1
    ]

    unidentified_customer_transactions = (
        db.query(func.count(Sale.sale_id))
        .filter(
            Sale.sale_date >= last_30_days,
            Sale.sale_date < tomorrow,
            Sale.customer_id.is_(None)
        )
        .scalar()
    )

    # 12. SALES BY HOUR / TIME SLOT

    hour_expression = func.datepart(
        literal_column("hour"),
        Sale.sale_date
    )

    hourly_rows = (
        db.query(
            hour_expression.label("sales_hour"),
            func.count(Sale.sale_id).label("transactions"),
            func.coalesce(
                func.sum(Sale.net_total), 0
            ).label("revenue")
        )
        .filter(
            Sale.sale_date >= last_30_days,
            Sale.sale_date < tomorrow
        )
        .group_by(hour_expression)
        .order_by(
            func.sum(Sale.net_total).desc()
        )
        .all()
    )

    hourly_sales = []

    for row in hourly_rows:

        hour = int(row.sales_hour)
        next_hour = (hour + 1) % 24

        hourly_sales.append({
            "hour": hour,
            "time_slot": (
                f"{hour:02d}:00 - {next_hour:02d}:00"
            ),
            "transactions": int(row.transactions or 0),
            "revenue": round(
                float(row.revenue or 0), 2
            )
        })

    # 13. SALES BY DAY OF WEEK

    weekday_expression = func.datename(
        literal_column("weekday"),
        Sale.sale_date
    )

    weekday_rows = (
        db.query(
            weekday_expression.label("weekday_name"),
            func.count(Sale.sale_id).label("transactions"),
            func.coalesce(
                func.sum(Sale.net_total), 0
            ).label("revenue")
        )
        .filter(
            Sale.sale_date >= last_30_days,
            Sale.sale_date < tomorrow
        )
        .group_by(weekday_expression)
        .order_by(
            func.sum(Sale.net_total).desc()
        )
        .all()
    )

    weekday_sales = []

    for row in weekday_rows:

        weekday_sales.append({
            "day": row.weekday_name,
            "transactions": int(row.transactions or 0),
            "revenue": round(
                float(row.revenue or 0), 2
            )
        })

    # 14. FINAL BUSINESS DATA

    return {

        "generated_at": now.isoformat(),
        "currency": "INR",

        "inventory": inventory,
        "low_stock_products": low_stock,
        "total_active_products": len(inventory),

        "sales_today": {
            "revenue": round(
                float(today_sales or 0), 2
            ),
            "transactions": int(
                today_transactions or 0
            )
        },

        "sales_last_30_days": {
            "revenue": round(
                float(monthly_sales or 0), 2
            ),
            "transactions": int(
                monthly_transactions or 0
            ),
            "average_order_value": round(
                average_order_value, 2
            )
        },

        "top_selling_products_last_30_days": top_selling,

        "profitability_analysis": {
            "highest_profit_per_unit": highest_unit_profit,
            "highest_total_profit_last_30_days": (
                highest_total_profit
            )
        },

        "payment_analytics_last_30_days": {
            "payment_breakdown": payment_breakdown
        },

        "customer_analytics_last_30_days": {
            "identified_customers": len(customer_summaries),
            "repeat_customers": len(repeat_customers),
            "unidentified_customer_transactions": int(
                unidentified_customer_transactions or 0
            ),
            "top_customers": top_customers,
            "repeat_customer_details": repeat_customers[:10]
        },

        "hourly_sales_last_30_days": hourly_sales,

        "weekday_sales_last_30_days": weekday_sales
    }


# --------------------------------------------------
# SELECT RELEVANT DATA FOR EACH QUESTION
# --------------------------------------------------

def select_relevant_data(business_data, question):

    q = question.lower()

    selected = {
        "generated_at": business_data["generated_at"],
        "currency": business_data["currency"]
    }

    # TIME-BASED ANALYTICS

    if any(word in q for word in [
        "hour", "time slot", "peak time",
        "weekday", "weekend", "day of the week",
        "busiest day", "time"
    ]):

        selected["hourly_sales_last_30_days"] = (
            business_data["hourly_sales_last_30_days"]
        )

        selected["weekday_sales_last_30_days"] = (
            business_data["weekday_sales_last_30_days"]
        )

    # CUSTOMER ANALYTICS

    if any(word in q for word in [
        "customer", "repeat buyer",
        "spending", "loyal", "buyer"
    ]):

        selected["customer_analytics_last_30_days"] = (
            business_data["customer_analytics_last_30_days"]
        )

    # PAYMENT ANALYTICS

    if any(word in q for word in [
        "payment", "cash", "upi",
        "card", "method"
    ]):

        selected["payment_analytics_last_30_days"] = (
            business_data["payment_analytics_last_30_days"]
        )

    # PROFIT ANALYTICS

    if any(word in q for word in [
        "profit", "margin", "profitable",
        "cost", "earning"
    ]):

        selected["profitability_analysis"] = (
            business_data["profitability_analysis"]
        )

    # INVENTORY ANALYTICS

    if any(word in q for word in [
        "inventory", "stock", "reorder",
        "restock", "shortage", "available"
    ]):

        selected["inventory"] = business_data["inventory"]

        selected["low_stock_products"] = (
            business_data["low_stock_products"]
        )

    # PRODUCT ANALYTICS

    if any(word in q for word in [
        "product", "selling", "sold",
        "top", "popular", "demand"
    ]):

        selected["top_selling_products_last_30_days"] = (
            business_data["top_selling_products_last_30_days"]
        )

    # GENERAL SALES ANALYTICS

    if any(word in q for word in [
        "sales", "revenue", "transaction",
        "order", "aov", "average order",
        "compare", "growth"
    ]):

        selected["sales_today"] = business_data["sales_today"]

        selected["sales_last_30_days"] = (
            business_data["sales_last_30_days"]
        )

    # GENERAL QUESTIONS

    if len(selected) <= 2:

        selected.update({
            "sales_today": business_data["sales_today"],
            "sales_last_30_days": business_data["sales_last_30_days"],
            "low_stock_products": business_data["low_stock_products"],
            "top_selling_products_last_30_days": (
                business_data["top_selling_products_last_30_days"]
            )
        })

    return selected


# --------------------------------------------------
# DUKAANIQ AI ASSISTANT
# --------------------------------------------------

def ask_dukaaniq(db: Session, question: str):

    try:

        business_data = get_business_data(db)

        selected_data = select_relevant_data(
            business_data,
            question
        )

        llm = get_llm()

        system_prompt = """
You are DukaanIQ, an intelligent AI business assistant
for grocery and kirana store owners in India.

Answer using only the supplied business data.

ACCURACY RULES:

1. Never invent products, prices, customers or sales figures.
2. Currency is Indian Rupees (₹).
3. Distinguish revenue from profit.
4. Use simple professional language.
5. If information is unavailable, say so clearly.
6. You are a read-only assistant.
7. Never claim to modify inventory or record transactions.
8. Customer and payment analytics cover the last 30 days.
9. Hourly and weekday analytics cover the last 30 days.

ANALYTICS RULES:

- Rank time slots by revenue for highest-revenue questions.
- Rank hours by transactions for busiest-hour questions.
- Use weekday data for day-of-week questions.
- Use payment breakdown for payment questions.
- Use customer analytics for customer questions.
- Use profitability analysis for profit questions.
- Use inventory and low-stock data for stock questions.
- Use top-selling products for product sales questions.
- Average order value = revenue divided by transactions.

FORMATTING RULES:

- Use valid Markdown.
- Use clear headings and bullet points.
- Use tables when comparing multiple items.
- Keep answers concise.
- Give practical insights only when supported by data.

Never make unsupported claims.
"""

        user_prompt = f"""
BUSINESS DATA:

{json.dumps(selected_data, ensure_ascii=False)}

SHOPKEEPER QUESTION:

{question}

Answer using only the supplied business data.
"""

        response = llm.invoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt)
        ])

        answer = response.content

        if isinstance(answer, list):

            answer = "\n".join(
                str(block.get("text", ""))
                if isinstance(block, dict)
                else str(block)
                for block in answer
            )

        answer = str(answer).strip()

        if not answer:

            answer = (
                "I couldn't generate an answer. "
                "Please try again."
            )

        return {
            "success": True,
            "answer": answer,
            "data_timestamp": business_data["generated_at"]
        }

    except Exception as e:

        logger.exception("DukaanIQ assistant failed")

        return {
            "success": False,
            "answer": (
                "I'm unable to process your question right now. "
                "Please try again in a moment."
            ),
            "error": str(e)
        }
