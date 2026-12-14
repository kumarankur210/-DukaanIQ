
import random
from datetime import datetime, date, timedelta, time
from decimal import Decimal, ROUND_HALF_UP

from database import SessionLocal
from models import (
    Category,
    Product,
    InventoryMovement,
    Sale,
    SaleItem,
    PurchaseInvoice,
    PurchaseItem,
)

random.seed(42)


def money(value):
    return Decimal(str(value)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )


CATEGORIES = [
    "Staples",
    "Dairy",
    "Beverages",
    "Snacks",
    "Personal Care",
    "Household",
    "Fruits and Vegetables",
    "Packaged Foods",
]

# category, name, unit, selling price, purchase price, reorder level, demand
PRODUCT_DATA = [
    ("Staples", "Aashirvaad Atta 5kg", "pack", 280, 245, 12, 5),
    ("Staples", "India Gate Basmati Rice 1kg", "pack", 145, 120, 12, 4),
    ("Staples", "Fortune Sunflower Oil 1L", "bottle", 145, 125, 15, 5),
    ("Staples", "Tata Salt 1kg", "pack", 28, 20, 20, 5),
    ("Staples", "Toor Dal 1kg", "pack", 155, 132, 12, 4),
    ("Staples", "Sugar 1kg", "pack", 48, 40, 20, 4),

    ("Dairy", "Amul Gold Milk 1L", "packet", 68, 60, 25, 6),
    ("Dairy", "Amul Butter 500g", "pack", 285, 250, 10, 3),
    ("Dairy", "Amul Cheese Slices", "pack", 145, 125, 10, 3),
    ("Dairy", "Mother Dairy Curd 400g", "pack", 40, 32, 15, 4),
    ("Dairy", "Paneer 200g", "pack", 95, 80, 12, 3),

    ("Beverages", "Coca Cola 750ml", "bottle", 45, 35, 20, 5),
    ("Beverages", "Sprite 750ml", "bottle", 45, 35, 20, 4),
    ("Beverages", "Real Mango Juice 1L", "pack", 110, 90, 10, 3),
    ("Beverages", "Tata Tea Gold 500g", "pack", 280, 245, 10, 4),
    ("Beverages", "Nescafe Classic 100g", "jar", 320, 280, 8, 3),

    ("Snacks", "Lays Classic 52g", "packet", 20, 15, 30, 6),
    ("Snacks", "Kurkure Masala Munch", "packet", 20, 15, 30, 5),
    ("Snacks", "Parle-G Family Pack", "pack", 40, 32, 20, 5),
    ("Snacks", "Oreo Original 120g", "pack", 35, 27, 15, 4),
    ("Snacks", "Haldiram Bhujia 200g", "pack", 55, 43, 12, 3),

    ("Personal Care", "Dove Soap 100g", "piece", 55, 42, 15, 3),
    ("Personal Care", "Clinic Plus Shampoo 175ml", "bottle", 115, 92, 10, 3),
    ("Personal Care", "Colgate Toothpaste 150g", "pack", 105, 82, 12, 4),
    ("Personal Care", "Dettol Handwash 200ml", "bottle", 95, 75, 10, 3),

    ("Household", "Surf Excel 1kg", "pack", 210, 180, 12, 4),
    ("Household", "Vim Dishwash Bar", "piece", 20, 14, 25, 5),
    ("Household", "Harpic 500ml", "bottle", 105, 85, 12, 3),
    ("Household", "Lizol Floor Cleaner 500ml", "bottle", 110, 90, 10, 3),

    ("Fruits and Vegetables", "Potato 1kg", "kg", 30, 22, 30, 6),
    ("Fruits and Vegetables", "Onion 1kg", "kg", 40, 30, 30, 6),
    ("Fruits and Vegetables", "Tomato 1kg", "kg", 35, 25, 25, 5),
    ("Fruits and Vegetables", "Banana 1 dozen", "dozen", 60, 45, 15, 4),
    ("Fruits and Vegetables", "Apple 1kg", "kg", 160, 125, 10, 3),

    ("Packaged Foods", "Maggi 2-Minute Noodles", "pack", 14, 10, 30, 6),
    ("Packaged Foods", "Kissan Tomato Ketchup 500g", "bottle", 115, 90, 10, 3),
    ("Packaged Foods", "Tata Sampann Poha 500g", "pack", 65, 50, 12, 3),
    ("Packaged Foods", "Kelloggs Corn Flakes 250g", "pack", 120, 100, 8, 2),
    ("Packaged Foods", "MTR Ready Mix 500g", "pack", 95, 75, 10, 3),
]

SUPPLIERS = [
    "Sharma Wholesale Distributors",
    "FreshMart Supply Co.",
    "National Grocery Traders",
    "City Dairy Distributors",
    "Bharat FMCG Suppliers",
    "Jamshedpur General Suppliers",
]

SUPPLIER_COUNTER = 0
SALE_COUNTER = 0


def next_purchase_number():
    global SUPPLIER_COUNTER
    SUPPLIER_COUNTER += 1
    return f"DUK-PUR-{SUPPLIER_COUNTER:05d}"


def create_purchase(
    session,
    product,
    quantity,
    timestamp,
    note="Supplier purchase"
):
    quantity = int(quantity)

    before = product.stock_quantity
    after = before + quantity

    cost = money(product.purchase_price)
    total = money(cost * quantity)

    invoice = PurchaseInvoice(
        invoice_number=next_purchase_number(),
        supplier_name=random.choice(SUPPLIERS),
        invoice_date=timestamp,
        total_amount=total,
    )

    session.add(invoice)
    session.flush()

    session.add(
        PurchaseItem(
            purchase_invoice_id=invoice.purchase_invoice_id,
            product_id=product.product_id,
            product_name=product.product_name,
            quantity=quantity,
            unit_cost=cost,
            line_total=total,
        )
    )

    product.stock_quantity = after

    session.add(
        InventoryMovement(
            product_id=product.product_id,
            movement_type="PURCHASE",
            quantity_change=quantity,
            stock_before=before,
            stock_after=after,
            notes=note,
            created_at=timestamp,
        )
    )


def create_sale(session, products, timestamp):
    global SALE_COUNTER
    SALE_COUNTER += 1

    # Select different products for the same bill.
    line_count = random.randint(1, 4)

    selected = random.choices(
        products,
        weights=[item["demand"] for item in products],
        k=line_count * 2,
    )

    unique_products = []
    seen = set()

    for item in selected:
        if item["product"].product_id not in seen:
            unique_products.append(item)
            seen.add(item["product"].product_id)

        if len(unique_products) == line_count:
            break

    gross_total = Decimal("0.00")
    sale_items = []

    for item in unique_products:
        product = item["product"]

        quantity = random.randint(1, 5)

        # Restock automatically if stock is insufficient.
        if product.stock_quantity < quantity:
            restock_quantity = max(
                50,
                product.reorder_level * 5,
                quantity + 20,
            )

            purchase_time = timestamp - timedelta(minutes=2)

            create_purchase(
                session,
                product,
                restock_quantity,
                purchase_time,
                "Automatic demo stock replenishment",
            )

        selling_price = money(product.selling_price)
        cost_price = money(product.purchase_price)

        line_total = money(selling_price * quantity)
        gross_total += line_total

        sale_items.append(
            {
                "product": product,
                "quantity": quantity,
                "selling_price": selling_price,
                "cost_price": cost_price,
                "line_total": line_total,
            }
        )

    # Small invoice-level discounts.
    gross_total = money(gross_total)

    discount_rate = random.choice([
        Decimal("0.00"),
        Decimal("0.00"),
        Decimal("0.02"),
        Decimal("0.03"),
        Decimal("0.05"),
    ])

    discount = money(gross_total * discount_rate)
    net_total = money(gross_total - discount)

    sale = Sale(
        bill_number=f"DUK-SALE-{SALE_COUNTER:06d}",
        sale_date=timestamp,
        gross_total=gross_total,
        discount_amount=discount,
        net_total=net_total,
    )

    session.add(sale)
    session.flush()

    # Allocate the invoice discount proportionally to item totals.
    for item in sale_items:
        product = item["product"]
        quantity = item["quantity"]

        before = product.stock_quantity
        after = before - quantity

        session.add(
            SaleItem(
                sale_id=sale.sale_id,
                product_id=product.product_id,
                quantity=quantity,
                unit_selling_price=item["selling_price"],
                unit_cost_price=item["cost_price"],
                line_total=item["line_total"],
            )
        )

        product.stock_quantity = after

        session.add(
            InventoryMovement(
                product_id=product.product_id,
                movement_type="SALE",
                quantity_change=-quantity,
                stock_before=before,
                stock_after=after,
                notes=f"Sold in bill {sale.bill_number}",
                created_at=timestamp,
            )
        )


def main():
    print("\nDUKAANIQ DEMO DATA GENERATOR")
    print("--------------------------------")
    print("This script will DELETE existing records from:")
    print("Sales, SaleItems, PurchaseInvoices, PurchaseItems,")
    print("InventoryMovements, Products and Categories.")
    print("It will then create a fresh 90-day demo dataset.")
    print("\nTake a database backup before proceeding.")

    confirmation = input(
        "\nType RESET to continue: "
    ).strip()

    if confirmation != "RESET":
        print("Reset cancelled. No data was changed.")
        return

    session = SessionLocal()

    try:
        # Delete child records before parent records.
        session.query(SaleItem).delete(synchronize_session=False)
        session.query(Sale).delete(synchronize_session=False)

        session.query(PurchaseItem).delete(synchronize_session=False)
        session.query(PurchaseInvoice).delete(synchronize_session=False)

        session.query(InventoryMovement).delete(
            synchronize_session=False
        )

        session.query(Product).delete(synchronize_session=False)
        session.query(Category).delete(synchronize_session=False)

        session.flush()

        # Create categories.
        category_objects = {}

        for category_name in CATEGORIES:
            category = Category(category_name=category_name)
            session.add(category)
            session.flush()

            category_objects[category_name] = category

        # Create products.
        product_records = []

        for (
            category_name,
            name,
            unit,
            selling,
            purchase,
            reorder,
            demand,
        ) in PRODUCT_DATA:

            product = Product(
                product_name=name,
                category_id=category_objects[category_name].category_id,
                unit=unit,
                selling_price=money(selling),
                purchase_price=money(purchase),
                stock_quantity=0,
                reorder_level=reorder,
                is_active=True,
            )

            session.add(product)
            session.flush()

            product_records.append(
                {
                    "product": product,
                    "demand": demand,
                }
            )

        # Historical period: 90 complete days, ending yesterday.
        today = date.today()
        end_date = today - timedelta(days=1)
        start_date = end_date - timedelta(days=89)

        # Opening stock purchase before the sales period.
        opening_time = datetime.combine(
            start_date - timedelta(days=1),
            time(8, 0),
        )

        for item in product_records:
            product = item["product"]

            opening_quantity = random.randint(80, 150)

            create_purchase(
                session,
                product,
                opening_quantity,
                opening_time,
                "Opening inventory for demo period",
            )

        # Generate daily sales and automatic replenishments.
        current_day = start_date

        while current_day <= end_date:
            daily_orders = random.randint(8, 12)

            for _ in range(daily_orders):
                # More orders during lunch and evening hours.
                hour = random.choices(
                    list(range(8, 22)),
                    weights=[
                        1, 1, 2, 2, 2, 3, 3,
                        2, 2, 3, 4, 4, 3, 2,
                    ],
                    k=1,
                )[0]

                minute = random.randint(0, 59)

                timestamp = datetime.combine(
                    current_day,
                    time(hour, minute),
                )

                create_sale(
                    session,
                    product_records,
                    timestamp,
                )

            current_day += timedelta(days=1)

        # Commit everything together.
        session.commit()

        print("\nSUCCESS: Demo data generated.")
        print("--------------------------------")

        print(
            "Categories:",
            session.query(Category).count()
        )

        print(
            "Products:",
            session.query(Product).count()
        )

        print(
            "Sales invoices:",
            session.query(Sale).count()
        )

        print(
            "Sale items:",
            session.query(SaleItem).count()
        )

        print(
            "Purchase invoices:",
            session.query(PurchaseInvoice).count()
        )

        print(
            "Purchase items:",
            session.query(PurchaseItem).count()
        )

        print(
            "Inventory movements:",
            session.query(InventoryMovement).count()
        )

        print(
            "First sale:",
            session.query(Sale.sale_date).order_by(
                Sale.sale_date.asc()
            ).first()[0]
        )

        print(
            "Latest sale:",
            session.query(Sale.sale_date).order_by(
                Sale.sale_date.desc()
            ).first()[0]
        )

        print("\nDukaanIQ demo database is ready.")

    except Exception as error:
        session.rollback()
        print("\nERROR: Data generation failed.")
        print(error)
        print("All changes in this transaction were rolled back.")

    finally:
        session.close()


if __name__ == "__main__":
    main()
