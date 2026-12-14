from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


# -------------------------
# CATEGORY SCHEMAS
# -------------------------

class CategoryCreate(BaseModel):
    category_name: str = Field(min_length=1, max_length=100)


class CategoryResponse(BaseModel):
    category_id: int
    category_name: str

    model_config = ConfigDict(from_attributes=True)


# -------------------------
# PRODUCT SCHEMAS
# -------------------------

class ProductCreate(BaseModel):
    product_name: str = Field(min_length=1, max_length=150)
    category_id: int
    unit: str = Field(min_length=1, max_length=50)

    selling_price: Decimal = Field(gt=0)
    purchase_price: Optional[Decimal] = Field(default=None, ge=0)

    stock_quantity: int = Field(default=0, ge=0)
    reorder_level: int = Field(default=5, ge=0)


class ProductUpdate(BaseModel):
    product_name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    category_id: Optional[int] = None
    unit: Optional[str] = Field(default=None, min_length=1, max_length=50)

    selling_price: Optional[Decimal] = Field(default=None, gt=0)
    purchase_price: Optional[Decimal] = Field(default=None, ge=0)

    stock_quantity: Optional[int] = Field(default=None, ge=0)
    reorder_level: Optional[int] = Field(default=None, ge=0)

    is_active: Optional[bool] = None


class ProductResponse(BaseModel):
    product_id: int
    product_name: str
    category_id: int
    unit: str

    selling_price: Decimal
    purchase_price: Optional[Decimal] = None

    stock_quantity: int
    reorder_level: int

    is_active: bool
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


# -------------------------
# INVENTORY MOVEMENT SCHEMAS
# -------------------------

class InventoryMovementCreate(BaseModel):
    product_id: int
    movement_type: str
    quantity_change: int
    notes: Optional[str] = Field(default=None, max_length=255)


class InventoryMovementResponse(BaseModel):
    movement_id: int
    product_id: int
    movement_type: str

    quantity_change: int
    stock_before: int
    stock_after: int

    notes: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# -------------------------
# SALES SCHEMAS
# -------------------------

class SaleItemCreate(BaseModel):
    product_id: int
    quantity: int = Field(gt=0)


class SaleCreate(BaseModel):
    items: list[SaleItemCreate] = Field(min_length=1)
    discount_amount: Decimal = Field(default=Decimal("0"), ge=0)


class SaleResponse(BaseModel):
    sale_id: int
    bill_number: str
    sale_date: datetime
    gross_total: Decimal
    discount_amount: Decimal
    net_total: Decimal

    model_config = ConfigDict(from_attributes=True)


# -------------------------
# DASHBOARD SCHEMA
# -------------------------

class DailySalesPoint(BaseModel):
    date: str
    day: str
    sales: float


class SalesDashboardResponse(BaseModel):
    days: int
    revenue: float
    orders: int
    average_order_value: float
    gross_profit: Optional[float]
    profit_available: bool
    daily_sales: list[DailySalesPoint]