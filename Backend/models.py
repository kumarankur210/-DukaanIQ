
from sqlalchemy import (
    Column,
    Integer,
    String,
    Boolean,
    DateTime,
    Numeric,
    ForeignKey,
    func,
)
from sqlalchemy.orm import relationship

from database import Base


class Category(Base):
    __tablename__ = "Categories"

    category_id = Column(Integer, primary_key=True, index=True)
    category_name = Column(String(100), unique=True, nullable=False)

    products = relationship("Product", back_populates="category")


class Product(Base):
    __tablename__ = "Products"

    product_id = Column(Integer, primary_key=True, index=True)
    product_name = Column(String(150), nullable=False)
    category_id = Column(Integer, ForeignKey("Categories.category_id"))
    unit = Column(String(30), nullable=False)
    selling_price = Column(Numeric(12, 2), nullable=False)
    purchase_price = Column(Numeric(12, 2), nullable=True)
    stock_quantity = Column(Integer, nullable=False, default=0)
    reorder_level = Column(Integer, nullable=False, default=10)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, server_default=func.now())

    category = relationship("Category", back_populates="products")
    inventory_movements = relationship(
        "InventoryMovement", back_populates="product"
    )


class InventoryMovement(Base):
    __tablename__ = "InventoryMovements"

    movement_id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("Products.product_id"))
    movement_type = Column(String(20), nullable=False)
    quantity_change = Column(Integer, nullable=False)
    stock_before = Column(Integer, nullable=False)
    stock_after = Column(Integer, nullable=False)
    notes = Column(String(255), nullable=True)
    created_at = Column(
        DateTime, nullable=False, server_default=func.now()
    )

    product = relationship("Product", back_populates="inventory_movements")


class Customer(Base):
    __tablename__ = "Customers"

    customer_id = Column(Integer, primary_key=True, index=True)
    customer_name = Column(String(150), nullable=False)
    phone = Column(String(20), nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    sales = relationship("Sale", back_populates="customer")


class Sale(Base):
    __tablename__ = "Sales"

    sale_id = Column(Integer, primary_key=True, index=True)
    bill_number = Column(String(50), nullable=False)
    sale_date = Column(DateTime, nullable=False)
    gross_total = Column(Numeric(12, 2), nullable=False)
    discount_amount = Column(Numeric(12, 2), nullable=False)
    net_total = Column(Numeric(12, 2), nullable=False)

    customer_id = Column(
        Integer,
        ForeignKey("Customers.customer_id"),
        nullable=True
    )

    payment_method = Column(
        String(30),
        nullable=False,
        default="Cash"
    )

    customer = relationship("Customer", back_populates="sales")
    items = relationship("SaleItem", back_populates="sale")


class SaleItem(Base):
    __tablename__ = "SaleItems"

    sale_item_id = Column(Integer, primary_key=True, index=True)
    sale_id = Column(Integer, ForeignKey("Sales.sale_id"), nullable=False)
    product_id = Column(Integer, ForeignKey("Products.product_id"), nullable=False)
    quantity = Column(Integer, nullable=False)
    unit_selling_price = Column(Numeric(12, 2), nullable=False)
    unit_cost_price = Column(Numeric(12, 2), nullable=True)
    line_total = Column(Numeric(12, 2), nullable=False)

    sale = relationship("Sale", back_populates="items")
    product = relationship("Product")


class PurchaseInvoice(Base):
    __tablename__ = "PurchaseInvoices"

    purchase_invoice_id = Column(Integer, primary_key=True, index=True)
    invoice_number = Column(String(50), unique=True, nullable=False)
    supplier_name = Column(String(150), nullable=False)
    invoice_date = Column(DateTime, nullable=False)
    total_amount = Column(Numeric(12, 2), nullable=False)

    items = relationship("PurchaseItem", back_populates="invoice")


class PurchaseItem(Base):
    __tablename__ = "PurchaseItems"

    purchase_item_id = Column(Integer, primary_key=True, index=True)
    purchase_invoice_id = Column(
        Integer,
        ForeignKey("PurchaseInvoices.purchase_invoice_id"),
        nullable=False,
    )
    product_id = Column(Integer, ForeignKey("Products.product_id"), nullable=False)
    product_name = Column(String(150), nullable=False)
    quantity = Column(Integer, nullable=False)
    unit_cost = Column(Numeric(12, 2), nullable=False)
    line_total = Column(Numeric(12, 2), nullable=False)

    invoice = relationship("PurchaseInvoice", back_populates="items")
    product = relationship("Product")
