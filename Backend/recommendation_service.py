
import os
import json
import logging

from pathlib import Path
from datetime import datetime, timedelta
from decimal import Decimal
from math import ceil

from dotenv import load_dotenv
from sqlalchemy.orm import Session

from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage

from models import Product, Sale, SaleItem


BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env", override=True)

logger = logging.getLogger(__name__)


def to_float(value):
    return float(value or 0)


def generate_ai_insights(recommendations, period_days=30):
    """Generate short, actionable daily business insights."""

    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        logger.warning("Groq API key missing.")
        return None

    try:
        model = ChatGroq(
            model=os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
            groq_api_key=api_key,
            temperature=0.1
        )

        context = recommendations[:30]

        system_prompt = """
You are DukaanIQ, a practical daily inventory advisor
for grocery and kirana stores in India.

Python calculations are the only source of numerical truth.

Your job is to tell the shopkeeper what needs attention.

STRICT RULES:
- Never invent products, numbers, prices or facts.
- Never change calculated reorder quantities.
- Never claim an item is out of stock unless the data says so.
- Never repeat information unnecessarily.
- Do not provide generic business advice.
- Do not recommend purchasing slow-moving products.
- Use simple language.
- Keep the response under 150 words.

PRIORITIES:

DO TODAY:
- out_of_stock: Arrange restocking immediately.
- low_stock: Place a purchase order.
- low_margin: Review selling price and purchase cost.
  Do not suggest unsupported price changes.

UPCOMING ATTENTION:
- stock_running_low: Show products with estimated stock
  remaining within 7 days. Recommend planning a restock.
- slow_moving: Review existing stock and demand before
  purchasing more.

OUTPUT FORMAT:

## Today's Actions

Show up to 3 important actions.
Include product name, reason and suggested action.
Include exact reorder quantity when provided.

If there are no immediate actions, say:
No immediate actions are required today.

## Upcoming Attention

Show up to 3 upcoming stock concerns.
Include product name and estimated stock days.
Omit this section if there are no upcoming concerns.

Do not include patterns, long explanations or conclusions.
"""

        human_prompt = f"""
ANALYSIS PERIOD: {period_days} days

CALCULATED RECOMMENDATIONS:

{json.dumps(context, indent=2, ensure_ascii=False)}

Prepare a concise daily action list.
Prioritize high-priority issues first.
Use only the supplied information.
"""

        response = model.invoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=human_prompt)
        ])

        answer = response.content

        if isinstance(answer, list):
            answer = "\n".join(
                str(block.get("text", ""))
                if isinstance(block, dict)
                else str(block)
                for block in answer
            )

        return str(answer)

    except Exception:
        logger.exception("Groq recommendation generation failed.")
        return None


def get_recommendations(db: Session):
    """Calculate inventory recommendations from actual database data."""

    today = datetime.now()
    cutoff_date = today - timedelta(days=30)

    products = (
        db.query(Product)
        .filter(Product.is_active == True)
        .order_by(Product.product_name)
        .all()
    )

    sales_rows = (
        db.query(
            SaleItem.product_id,
            SaleItem.quantity,
            SaleItem.unit_selling_price,
            SaleItem.unit_cost_price,
        )
        .join(Sale, Sale.sale_id == SaleItem.sale_id)
        .filter(Sale.sale_date >= cutoff_date)
        .all()
    )

    sales_summary = {}

    for row in sales_rows:
        product_id = row.product_id

        if product_id not in sales_summary:
            sales_summary[product_id] = {
                "quantity_sold": 0,
                "revenue": Decimal("0"),
                "cost": Decimal("0"),
                "cost_known": True,
            }

        summary = sales_summary[product_id]

        quantity = row.quantity or 0
        selling_price = row.unit_selling_price or Decimal("0")
        cost_price = row.unit_cost_price

        summary["quantity_sold"] += quantity
        summary["revenue"] += selling_price * quantity

        if cost_price is None:
            summary["cost_known"] = False
        else:
            summary["cost"] += cost_price * quantity

    recommendations = []

    for product in products:
        stock = product.stock_quantity or 0
        reorder_level = product.reorder_level or 0

        selling_price = to_float(product.selling_price)
        purchase_price = to_float(product.purchase_price)

        summary = sales_summary.get(
            product.product_id,
            {
                "quantity_sold": 0,
                "revenue": Decimal("0"),
                "cost": Decimal("0"),
                "cost_known": True,
            }
        )

        quantity_sold = summary["quantity_sold"]
        average_daily_sales = quantity_sold / 30

        days_of_stock = (
            stock / average_daily_sales
            if average_daily_sales > 0
            else None
        )

        base_data = {
            "product_id": product.product_id,
            "product_name": product.product_name,
            "current_stock": stock,
            "reorder_level": reorder_level,
            "quantity_sold_30_days": quantity_sold,
            "average_daily_sales": round(average_daily_sales, 2),
        }

        # 1. Out of stock
        if stock <= 0:
            recommendations.append({
                **base_data,
                "type": "out_of_stock",
                "priority": "high",
                "message": f"{product.product_name} is out of stock.",
                "action": "Restock this product immediately.",
                "suggested_reorder_quantity": max(
                    reorder_level * 2,
                    ceil(average_daily_sales * 14),
                    1
                ),
            })

        # 2. Low stock
        elif stock <= reorder_level:
            target_stock = max(
                reorder_level * 2,
                ceil(average_daily_sales * 14)
            )

            recommendations.append({
                **base_data,
                "type": "low_stock",
                "priority": "high",
                "message": (
                    f"{product.product_name} has only "
                    f"{stock} units remaining."
                ),
                "action": "Place a purchase order.",
                "suggested_reorder_quantity": max(
                    target_stock - stock,
                    1
                ),
            })

        # 3. Stock running low
        elif (
            average_daily_sales > 0
            and days_of_stock <= 7
        ):
            target_stock = max(
                reorder_level * 2,
                ceil(average_daily_sales * 14)
            )

            recommendations.append({
                **base_data,
                "type": "stock_running_low",
                "priority": "medium",
                "message": (
                    f"{product.product_name} may run out in "
                    f"approximately {days_of_stock:.1f} days."
                ),
                "action": "Plan a restock soon.",
                "days_of_stock": round(days_of_stock, 1),
                "suggested_reorder_quantity": max(
                    target_stock - stock,
                    1
                ),
            })

        # 4. Slow-moving products
        if stock > 0 and quantity_sold == 0:
            recommendations.append({
                **base_data,
                "type": "slow_moving",
                "priority": "medium",
                "message": (
                    f"{product.product_name} had no recorded "
                    "sales in the last 30 days."
                ),
                "action": (
                    "Review demand before purchasing "
                    "additional stock."
                ),
            })

        # 5. Low profit margin
        if quantity_sold > 0 and summary["revenue"] > 0:

            if summary["cost_known"]:
                total_revenue = to_float(summary["revenue"])
                total_cost = to_float(summary["cost"])

                margin = (
                    (total_revenue - total_cost)
                    / total_revenue
                ) * 100

            elif purchase_price > 0:
                margin = (
                    (selling_price - purchase_price)
                    / selling_price
                ) * 100 if selling_price > 0 else None

            else:
                margin = None

            if margin is not None and margin < 10:
                recommendations.append({
                    **base_data,
                    "type": "low_margin",
                    "priority": "medium",
                    "message": (
                        f"{product.product_name} has an estimated "
                        f"profit margin of {margin:.1f}%."
                    ),
                    "action": (
                        "Review the selling price and "
                        "purchase cost."
                    ),
                    "profit_margin": round(margin, 2),
                })

    # Sort recommendations by priority
    priority_order = {
        "high": 1,
        "medium": 2,
        "low": 3,
    }

    recommendations.sort(
        key=lambda item: (
            priority_order.get(item["priority"], 4),
            item["product_name"]
        )
    )

    # Generate AI insights
    ai_insights = generate_ai_insights(
        recommendations,
        period_days=30
    )

    return {
        "generated_at": today.isoformat(),
        "period_days": 30,
        "total_recommendations": len(recommendations),
        "recommendations": recommendations,
        "ai_enabled": ai_insights is not None,
        "ai_insights": ai_insights,
    }
