
from sqlalchemy import func
from database import SessionLocal
from models import Product, Sale, SaleItem, PurchaseInvoice, PurchaseItem

db = SessionLocal()

try:
    print("\n========== DUKAANIQ DATABASE CHECK ==========")

    print("\nPRODUCTS")
    print("Products:", db.query(Product).count())

    print("\nSALES")
    print("Sales records:", db.query(Sale).count())
    print("Sale item records:", db.query(SaleItem).count())

    sales_summary = db.query(
        func.min(Sale.sale_date),
        func.max(Sale.sale_date),
        func.sum(Sale.net_total),
    ).first()

    print("First sale date:", sales_summary[0])
    print("Latest sale date:", sales_summary[1])
    print("Total sales revenue:", sales_summary[2])

    print("\nPURCHASES")
    print("Purchase invoices:", db.query(PurchaseInvoice).count())
    print("Purchase item records:", db.query(PurchaseItem).count())

    purchase_total = db.query(
        func.sum(PurchaseInvoice.total_amount)
    ).scalar()

    print("Total purchase value:", purchase_total)

    print("\nRECENT SALES")
    recent_sales = (
        db.query(Sale)
        .order_by(Sale.sale_date.desc())
        .limit(5)
        .all()
    )

    for sale in recent_sales:
        print(
            sale.bill_number,
            sale.sale_date,
            sale.net_total
        )

    print("\nTOP SELLING PRODUCTS")
    top_products = (
        db.query(
            Product.product_name,
            func.sum(SaleItem.quantity).label("units_sold"),
            func.sum(SaleItem.line_total).label("revenue"),
        )
        .join(SaleItem, Product.product_id == SaleItem.product_id)
        .group_by(Product.product_name)
        .order_by(func.sum(SaleItem.quantity).desc())
        .limit(5)
        .all()
    )

    for product in top_products:
        print(product.product_name, product.units_sold, product.revenue)

    print("\n=============================================")

finally:
    db.close()
