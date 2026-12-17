
from datetime import date
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


class ExtractedProductItem(BaseModel):
    product_name: str = Field(min_length=1, max_length=150)

    quantity: int = Field(gt=0)

    unit_price: Decimal = Field(
        ge=0,
        max_digits=12,
        decimal_places=2,
    )

    discount: Decimal = Field(
        default=Decimal("0.00"),
        ge=0,
        max_digits=12,
        decimal_places=2,
    )

    line_total: Optional[Decimal] = Field(
        default=None,
        ge=0,
        max_digits=12,
        decimal_places=2,
    )

    @field_validator("product_name")
    @classmethod
    def validate_product_name(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("Product name cannot be empty.")

        return value


class DocumentPreview(BaseModel):
    document_type: Literal["sales", "purchase"]

    document_number: Optional[str] = None

    document_date: Optional[date] = None

    supplier_name: Optional[str] = None

    total_amount: Decimal = Field(
        default=Decimal("0.00"),
        ge=0,
        max_digits=12,
        decimal_places=2,
    )

    items: list[ExtractedProductItem] = Field(
        default_factory=list,
    )

    warnings: list[str] = Field(
        default_factory=list,
    )


class ConfirmUploadRequest(BaseModel):
    document_type: Literal["sales", "purchase"]

    document_number: str = Field(
        min_length=1,
        max_length=50,
    )

    document_date: date

    supplier_name: Optional[str] = Field(
        default=None,
        max_length=150,
    )

    total_amount: Decimal = Field(
        gt=0,
        max_digits=12,
        decimal_places=2,
    )

    items: list[ExtractedProductItem] = Field(
        min_length=1,
    )

    @field_validator("document_number")
    @classmethod
    def validate_document_number(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("Document number cannot be empty.")

        return value

    @field_validator("supplier_name")
    @classmethod
    def validate_supplier_name(cls, value):
        if value is not None:
            value = value.strip()

            if not value:
                return None

        return value


class UploadResponse(BaseModel):
    success: bool
    message: str
    upload_id: str
    preview: DocumentPreview
