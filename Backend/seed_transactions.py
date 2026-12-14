
import random
from datetime import datetime, timedelta, time
from decimal import Decimal

from database import SessionLocal
from models import Product, Sale, SaleItem


random.seed(20261214)


def money(value):
    return Decimal(str(value)).quantize(Decimal("0.01"))


def seed_sales_history():
    db = SessionLocal()

    try:
        products = (
            db.query(Product)
            .filter(Product.is_active == True)
            .all()
        )

        if not products:
            print("No active products found. Run seed_data.py first.")
            return

        # Check specifically for records created by this history seeder.
        existing_history = (
            db.query(Sale)
            .filter(Sale.bill_number.like("DIQ-HIST-%"))
            .count()
        )

        if existing_history > 0:
            print(
                f"Sales history already exists ({existing_history} records). "
                "No additional records created."
            )
            return

        today = datetime.now().date()
        sales_added = 0
        items_added = 0

        for day_offset in range(29, -1, -1):
            sale_day = today - timedelta(days=day_offset)
            daily_orders = random.randint(4, 7)

            for order_number in range(1, daily_orders + 1):

                selected_products = random.sample(
                    products,
                    random.randint(1, min(4, len(products)))
                )

                gross_total = Decimal("0.00")
                sale_items = []

                for product in selected_products:
                    quantity = random.randint(1, 5)

                    selling_price = money(product.selling_price)

                    if product.purchase_price is not None:
                        cost_price = money(product.purchase_price)
                    else:
                        cost_price = money(
                            selling_price * Decimal("0.75")
                        )

                    line_total = money(selling_price * quantity)
                    gross_total += line_total

                    sale_items.append({
                        "product_id": product.product_id,
                        "quantity": quantity,
                        "selling_price": selling_price,
                        "cost_price": cost_price,
                        "line_total": line_total,
                    })

                discount_rate = random.choice([
                    0, 0, 0, 0.02, 0.03, 0.05
                ])

                discount = money(
                    gross_total * Decimal(str(discount_rate))
                )

                net_total = money(gross_total - discount)

                sale_time = datetime.combine(
                    sale_day,
                    time(
                        hour=random.randint(8, 21),
                        minute=random.randint(0, 59),
                        second=random.randint(0, 59)
                    )
                )

                sale = Sale(
                    bill_number=(
                        f"DIQ-HIST-{sale_day.strftime('%Y%m%d')}-"
                        f"{order_number:02d}"
                    ),
                    sale_date=sale_time,
                    gross_total=gross_total,
                    discount_amount=discount,
                    net_total=net_total,
                )

                db.add(sale)
                db.flush()

                for item in sale_items:
                    db.add(
                        SaleItem(
                            sale_id=sale.sale_id,
                            product_id=item["product_id"],
                            quantity=item["quantity"],
                            unit_selling_price=item["selling_price"],
                            unit_cost_price=item["cost_price"],
                            line_total=item["line_total"],
                        )
                    )

                    items_added += 1

                sales_added += 1

        db.commit()

        print("\n30-day sales history created successfully.")
        print("New sales bills:", sales_added)
        print("New sale items:", items_added)
        print("Existing sales preserved.")
        print("Existing purchase records preserved.")
        print("Product stock quantities unchanged.")

    except Exception as error:
        db.rollback()
        print("Sales history creation failed:", error)
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_sales_history()
