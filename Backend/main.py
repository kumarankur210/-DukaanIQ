from datetime import datetime, timedelta
from decimal import Decimal
from uuid import uuid4

from assistant_routes import router as assistant_router
from recommendation_routes import router as recommendation_router
from upload_routes import router as uploads_router
from upload_confirmation_routes import router as confirmation_router

from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from database import SessionLocal

from models import (
    Category,
    Product,
    InventoryMovement,
    Sale,
    SaleItem,
    PurchaseInvoice,
)

from schemas import (
    CategoryCreate,
    CategoryResponse,
    ProductCreate,
    ProductResponse,
    ProductUpdate,
    InventoryMovementCreate,
    InventoryMovementResponse,
    SaleCreate,
    SaleResponse,
    SalesDashboardResponse,
)



app = FastAPI(title="DukaanIQ API")


app.include_router(uploads_router)
app.include_router(confirmation_router)
app.include_router(recommendation_router)
app.include_router(assistant_router)

# ---------------- CORS ----------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------- DATABASE ----------------

def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


@app.get("/")
def home():
    return {"message": "Welcome to DukaanIQ API"}


# =====================================================
# CATEGORIES
# =====================================================

@app.post("/categories/", response_model=CategoryResponse)
def create_category(
    category: CategoryCreate,
    db: Session = Depends(get_db)
):
    existing = db.query(Category).filter(
        Category.category_name == category.category_name
    ).first()

    if existing:
        raise HTTPException(
            status_code=400,
            detail="Category already exists"
        )

    new_category = Category(
        category_name=category.category_name
    )

    db.add(new_category)
    db.commit()
    db.refresh(new_category)

    return new_category


@app.get("/categories/", response_model=list[CategoryResponse])
def get_categories(db: Session = Depends(get_db)):
    return db.query(Category).all()


# =====================================================
# PRODUCTS
# =====================================================

@app.post("/products/", response_model=ProductResponse)
def create_product(
    product: ProductCreate,
    db: Session = Depends(get_db)
):
    category = db.query(Category).filter(
        Category.category_id == product.category_id
    ).first()

    if not category:
        raise HTTPException(
            status_code=404,
            detail="Category not found"
        )

    new_product = Product(
        product_name=product.product_name,
        category_id=product.category_id,
        unit=product.unit,
        selling_price=product.selling_price,
        purchase_price=product.purchase_price,
        stock_quantity=product.stock_quantity,
        reorder_level=product.reorder_level,
    )

    db.add(new_product)
    db.commit()
    db.refresh(new_product)

    return new_product


@app.get("/products/", response_model=list[ProductResponse])
def get_products(db: Session = Depends(get_db)):
    return (
        db.query(Product)
        .filter(Product.is_active == True)
        .all()
    )


@app.get("/products/{product_id}", response_model=ProductResponse)
def get_product(
    product_id: int,
    db: Session = Depends(get_db)
):
    product = db.query(Product).filter(
        Product.product_id == product_id,
        Product.is_active == True
    ).first()

    if not product:
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    return product


@app.put("/products/{product_id}", response_model=ProductResponse)
def update_product(
    product_id: int,
    product_data: ProductUpdate,
    db: Session = Depends(get_db)
):
    product = db.query(Product).filter(
        Product.product_id == product_id,
        Product.is_active == True
    ).first()

    if not product:
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    update_data = product_data.model_dump(exclude_unset=True)

    if "category_id" in update_data:
        category = db.query(Category).filter(
            Category.category_id == update_data["category_id"]
        ).first()

        if not category:
            raise HTTPException(
                status_code=404,
                detail="Category not found"
            )

    for key, value in update_data.items():
        setattr(product, key, value)

    db.commit()
    db.refresh(product)

    return product


@app.delete("/products/{product_id}")
def delete_product(
    product_id: int,
    db: Session = Depends(get_db)
):
    product = db.query(Product).filter(
        Product.product_id == product_id,
        Product.is_active == True
    ).first()

    if not product:
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    product.is_active = False
    db.commit()

    return {"message": "Product deactivated successfully"}


# =====================================================
# INVENTORY MOVEMENTS
# =====================================================

@app.post(
    "/inventory-movements/",
    response_model=InventoryMovementResponse
)
def create_inventory_movement(
    movement: InventoryMovementCreate,
    db: Session = Depends(get_db)
):
    try:
        allowed_types = [
            "purchase",
            "sale",
            "damage",
            "expired",
            "adjustment",
        ]

        movement_type = movement.movement_type.lower().strip()
        quantity_change = movement.quantity_change

        if movement_type not in allowed_types:
            raise HTTPException(
                status_code=400,
                detail="Invalid movement type"
            )

        if quantity_change == 0:
            raise HTTPException(
                status_code=400,
                detail="Quantity cannot be zero"
            )

        if movement_type == "purchase" and quantity_change < 0:
            raise HTTPException(
                status_code=400,
                detail="Purchase quantity must be positive"
            )

        if movement_type in ["sale", "damage", "expired"] and quantity_change > 0:
            raise HTTPException(
                status_code=400,
                detail="This movement must decrease stock"
            )

        product = db.query(Product).filter(
            Product.product_id == movement.product_id,
            Product.is_active == True
        ).with_for_update().first()

        if not product:
            raise HTTPException(
                status_code=404,
                detail="Product not found"
            )

        stock_before = int(product.stock_quantity)
        stock_after = stock_before + quantity_change

        if stock_after < 0:
            raise HTTPException(
                status_code=400,
                detail="Insufficient stock available"
            )

        product.stock_quantity = stock_after

        new_movement = InventoryMovement(
            product_id=movement.product_id,
            movement_type=movement_type,
            quantity_change=quantity_change,
            stock_before=stock_before,
            stock_after=stock_after,
            notes=movement.notes,
        )

        db.add(new_movement)
        db.commit()
        db.refresh(new_movement)

        return new_movement

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        db.rollback()
        print("INVENTORY MOVEMENT ERROR:", repr(e))

        raise HTTPException(
            status_code=500,
            detail="Could not save inventory movement"
        )


@app.get(
    "/inventory-movements/",
    response_model=list[InventoryMovementResponse]
)
def get_inventory_movements(db: Session = Depends(get_db)):
    return (
        db.query(InventoryMovement)
        .order_by(InventoryMovement.created_at.desc())
        .all()
    )


# =====================================================
# SALES
# =====================================================

@app.post("/sales/", response_model=SaleResponse)
def create_sale(
    sale_data: SaleCreate,
    db: Session = Depends(get_db)
):
    try:
        requested_quantities = {}

        # Combine duplicate product IDs.
        for item in sale_data.items:
            if item.quantity <= 0:
                raise HTTPException(
                    status_code=400,
                    detail="Sale quantity must be positive"
                )

            requested_quantities[item.product_id] = (
                requested_quantities.get(item.product_id, 0)
                + item.quantity
            )

        sale_lines = []
        gross_total = Decimal("0.00")

        # Validate products and stock.
        for product_id, quantity in requested_quantities.items():

            product = db.query(Product).filter(
                Product.product_id == product_id,
                Product.is_active == True
            ).with_for_update().first()

            if not product:
                raise HTTPException(
                    status_code=404,
                    detail=f"Product {product_id} not found"
                )

            if product.stock_quantity < quantity:
                raise HTTPException(
                    status_code=400,
                    detail=f"Insufficient stock for {product.product_name}"
                )

            selling_price = Decimal(str(product.selling_price))
            line_total = selling_price * quantity

            if product.purchase_price is None:
                unit_cost_price = None
            else:
                unit_cost_price = Decimal(str(product.purchase_price))

            gross_total += line_total

            sale_lines.append({
                "product": product,
                "quantity": quantity,
                "selling_price": selling_price,
                "unit_cost_price": unit_cost_price,
                "line_total": line_total,
            })

        discount = Decimal(str(sale_data.discount_amount))

        if discount < 0 or discount > gross_total:
            raise HTTPException(
                status_code=400,
                detail="Invalid discount amount"
            )

        net_total = gross_total - discount

        sale_datetime = datetime.now()

        new_sale = Sale(
            bill_number=(
                f"DI-{sale_datetime:%Y%m%d%H%M%S}-"
                f"{uuid4().hex[:6].upper()}"
            ),
            sale_date=sale_datetime,
            gross_total=gross_total,
            discount_amount=discount,
            net_total=net_total,
        )

        db.add(new_sale)
        db.flush()

        # Save sale items and update stock.
        for line in sale_lines:

            product = line["product"]
            quantity = line["quantity"]

            stock_before = int(product.stock_quantity)
            stock_after = stock_before - quantity

            product.stock_quantity = stock_after

            sale_item = SaleItem(
                sale_id=new_sale.sale_id,
                product_id=product.product_id,
                quantity=quantity,
                unit_selling_price=line["selling_price"],
                unit_cost_price=line["unit_cost_price"],
                line_total=line["line_total"],
            )

            movement = InventoryMovement(
                product_id=product.product_id,
                movement_type="sale",
                quantity_change=-quantity,
                stock_before=stock_before,
                stock_after=stock_after,
                notes=f"Sale bill {new_sale.bill_number}",
            )

            db.add(sale_item)
            db.add(movement)

        db.commit()
        db.refresh(new_sale)

        return new_sale

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        db.rollback()
        print("SALE ERROR:", repr(e))

        raise HTTPException(
            status_code=500,
            detail="Could not save sale"
        )


@app.get("/sales/", response_model=list[SaleResponse])
def get_sales(db: Session = Depends(get_db)):
    return (
        db.query(Sale)
        .order_by(Sale.sale_date.desc())
        .all()
    )


# =====================================================
# SALES DASHBOARD
# =====================================================

@app.get(
    "/dashboard/sales",
    response_model=SalesDashboardResponse
)
def get_sales_dashboard(
    days: int = 7,
    db: Session = Depends(get_db)
):
    if days not in [7, 30]:
        raise HTTPException(
            status_code=400,
            detail="Days must be either 7 or 30"
        )

    today = datetime.now().date()
    start_date = today - timedelta(days=days - 1)

    start_datetime = datetime.combine(
        start_date,
        datetime.min.time()
    )

    end_datetime = datetime.combine(
        today + timedelta(days=1),
        datetime.min.time()
    )

    sales = (
        db.query(Sale)
        .filter(
            Sale.sale_date >= start_datetime,
            Sale.sale_date < end_datetime
        )
        .order_by(Sale.sale_date.asc())
        .all()
    )

    revenue = Decimal("0.00")
    daily_totals = {}
    profit_total = Decimal("0.00")
    profit_available = True

    for i in range(days):
        current_date = start_date + timedelta(days=i)
        daily_totals[current_date] = Decimal("0.00")

    for sale in sales:
        sale_date = sale.sale_date.date()

        if sale_date in daily_totals:
            daily_totals[sale_date] += Decimal(str(sale.net_total))

        revenue += Decimal(str(sale.net_total))

        for item in sale.items:
            if item.unit_cost_price is None:
                profit_available = False
            else:
                profit_total += (
                    Decimal(str(item.unit_selling_price))
                    - Decimal(str(item.unit_cost_price))
                ) * item.quantity

    total_discounts = sum(
        (
            Decimal(str(sale.discount_amount))
            for sale in sales
        ),
        Decimal("0.00")
    )

    if profit_available and sales:
        profit_total -= total_discounts
        gross_profit = float(profit_total)
    else:
        gross_profit = None

    daily_sales = []

    for current_date, amount in daily_totals.items():
        daily_sales.append({
            "date": current_date.isoformat(),
            "day": current_date.strftime("%d %b"),
            "sales": float(amount),
        })

    order_count = len(sales)

    average_order_value = (
        revenue / order_count
        if order_count > 0
        else Decimal("0.00")
    )

    return {
        "days": days,
        "revenue": float(revenue),
        "orders": order_count,
        "average_order_value": float(average_order_value),
        "gross_profit": gross_profit,
        "profit_available": profit_available,
        "daily_sales": daily_sales,
    }


# =====================================================
# COMPLETE DASHBOARD OVERVIEW
# =====================================================

@app.get("/dashboard/overview")
def get_dashboard_overview(
    days: int = 7,
    db: Session = Depends(get_db)
):
    if days not in [7, 30]:
        raise HTTPException(
            status_code=400,
            detail="Days must be either 7 or 30"
        )

    today = datetime.now().date()
    start_date = today - timedelta(days=days - 1)

    start_datetime = datetime.combine(
        start_date,
        datetime.min.time()
    )

    end_datetime = datetime.combine(
        today + timedelta(days=1),
        datetime.min.time()
    )

    # 1. Sales for selected period.
    sales = (
        db.query(Sale)
        .filter(
            Sale.sale_date >= start_datetime,
            Sale.sale_date < end_datetime
        )
        .order_by(Sale.sale_date.desc())
        .all()
    )

    sale_ids = [sale.sale_id for sale in sales]

    # 2. Sale items for selected period.
    if sale_ids:
        sale_items = (
            db.query(SaleItem)
            .filter(SaleItem.sale_id.in_(sale_ids))
            .all()
        )
    else:
        sale_items = []

    # 3. Daily sales totals.
    daily_totals = {}

    for i in range(days):
        current_date = start_date + timedelta(days=i)
        daily_totals[current_date] = Decimal("0.00")

    revenue = Decimal("0.00")
    total_discounts = Decimal("0.00")

    for sale in sales:
        sale_date = sale.sale_date.date()

        daily_totals[sale_date] += Decimal(
            str(sale.net_total)
        )

        revenue += Decimal(str(sale.net_total))

        total_discounts += Decimal(
            str(sale.discount_amount)
        )

    daily_sales = [
        {
            "date": date.isoformat(),
            "day": date.strftime("%d %b"),
            "sales": float(amount),
        }
        for date, amount in daily_totals.items()
    ]

    order_count = len(sales)

    average_order_value = (
        revenue / order_count
        if order_count > 0
        else Decimal("0.00")
    )

    # 4. Gross profit estimate.
    sales_with_items = {
        item.sale_id for item in sale_items
    }

    profit_available = (
        len(sales) > 0
        and len(sales_with_items) == len(sales)
        and len(sale_items) > 0
        and all(
            item.unit_cost_price is not None
            for item in sale_items
        )
    )

    if profit_available:
        profit_before_discount = sum(
            (
                Decimal(str(item.unit_selling_price))
                - Decimal(str(item.unit_cost_price))
            ) * item.quantity
            for item in sale_items
        )

        gross_profit = profit_before_discount - total_discounts
    else:
        gross_profit = None

    # 5. Active products and inventory.
    products = (
        db.query(Product)
        .filter(Product.is_active == True)
        .all()
    )

    product_map = {
        product.product_id: product
        for product in products
    }

    total_stock_units = sum(
        int(product.stock_quantity or 0)
        for product in products
    )

    out_of_stock_products = [
        product
        for product in products
        if int(product.stock_quantity or 0) <= 0
    ]

    low_stock_products = [
        product
        for product in products
        if (
            0 < int(product.stock_quantity or 0)
            <= int(product.reorder_level or 0)
        )
    ]

    attention_products = (
        out_of_stock_products + low_stock_products
    )

    inventory_alerts = [
        {
            "product_id": product.product_id,
            "product_name": product.product_name,
            "stock_quantity": int(product.stock_quantity or 0),
            "reorder_level": int(product.reorder_level or 0),
            "status": (
                "Out of Stock"
                if int(product.stock_quantity or 0) <= 0
                else "Low Stock"
            ),
        }
        for product in attention_products
    ]

    # 6. Top-selling products.
    product_sales = {}

    for item in sale_items:

        product = product_map.get(item.product_id)

        if not product:
            continue

        product_id = product.product_id

        if product_id not in product_sales:
            product_sales[product_id] = {
                "product_id": product_id,
                "product_name": product.product_name,
                "units_sold": 0,
                "revenue": Decimal("0.00"),
            }

        product_sales[product_id]["units_sold"] += int(
            item.quantity
        )

        product_sales[product_id]["revenue"] += Decimal(
            str(item.line_total)
        )

    top_products = sorted(
        product_sales.values(),
        key=lambda item: item["units_sold"],
        reverse=True
    )[:5]

    top_products = [
        {
            "product_id": item["product_id"],
            "product_name": item["product_name"],
            "units_sold": item["units_sold"],
            "revenue": float(item["revenue"]),
        }
        for item in top_products
    ]

    # 7. Purchase invoices for selected period.
    purchases = (
        db.query(PurchaseInvoice)
        .filter(
            PurchaseInvoice.invoice_date >= start_datetime,
            PurchaseInvoice.invoice_date < end_datetime
        )
        .all()
    )

    purchase_total = sum(
        (
            Decimal(str(invoice.total_amount))
            for invoice in purchases
        ),
        Decimal("0.00")
    )

    # 8. Recent inventory movements.
    recent_movements = (
        db.query(InventoryMovement)
        .order_by(InventoryMovement.created_at.desc())
        .limit(6)
        .all()
    )

    movement_data = []

    for movement in recent_movements:

        product = product_map.get(movement.product_id)

        movement_data.append({
            "movement_id": movement.movement_id,
            "product_id": movement.product_id,
            "product_name": (
                product.product_name
                if product
                else "Unknown Product"
            ),
            "movement_type": movement.movement_type,
            "quantity_change": movement.quantity_change,
            "stock_after": movement.stock_after,
            "created_at": (
                movement.created_at.isoformat()
                if movement.created_at
                else None
            ),
        })

    # 9. Recent sales.
    recent_sales = [
        {
            "sale_id": sale.sale_id,
            "bill_number": sale.bill_number,
            "sale_date": sale.sale_date.isoformat(),
            "net_total": float(sale.net_total),
        }
        for sale in sales[:6]
    ]

    # 10. Dashboard response.
    return {
        "days": days,
        "date_from": start_date.isoformat(),
        "date_to": today.isoformat(),

        "summary": {
            "revenue": float(revenue),
            "orders": order_count,
            "average_order_value": float(average_order_value),
            "gross_profit": (
                float(gross_profit)
                if gross_profit is not None
                else None
            ),
            "profit_available": profit_available,
        },

        "daily_sales": daily_sales,

        "inventory": {
            "active_products": len(products),
            "total_stock_units": total_stock_units,
            "low_stock_count": len(low_stock_products),
            "out_of_stock_count": len(out_of_stock_products),
            "low_stock_products": inventory_alerts,
        },

        "top_products": top_products,

        "purchase_summary": {
            "invoice_count": len(purchases),
            "total_amount": float(purchase_total),
        },

        "recent_sales": recent_sales,
        "recent_movements": movement_data,
    }
