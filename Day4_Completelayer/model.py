from datetime import date
from typing import Optional

from pydantic import BaseModel, Field


class Invoice(BaseModel):
    status: str = Field(
        pattern=r'^Paid$|^Pending$|^Overdue$',
        description='Invoice payment status'
    )
    currency: str = Field(
        pattern=r'^[A-Z]{3}$',
        description='Three-letter ISO-style currency code'
    )
    unit_price: float = Field(
        gt=0,
        description='Unit price must be greater than zero'
    )
    quantity: int = Field(
        ge=1,
        description='Quantity must be at least one'
    )
    item: str = Field(
        min_length=1,
        description='Item name'
    )
    invoice_date: date = Field(
        description='Invoice date in YYYY-MM-DD format'
    )
    customer_name: str = Field(
        min_length=1,
        description='Customer name'
    )
    invoice_id: str = Field(
        pattern=r'^INV-\d+$',
        description='Invoice ID, for example INV-1001'
    )


class InvoiceCreate(BaseModel):
    status: str = Field(
        pattern=r'^Paid$|^Pending$|^Overdue$',
        description='Invoice payment status'
    )
    currency: str = Field(
        pattern=r'^[A-Z]{3}$',
        description='Three-letter ISO-style currency code'
    )
    unit_price: float = Field(gt=0)
    quantity: int = Field(ge=1)
    item: str = Field(min_length=1)
    invoice_date: date
    customer_name: str = Field(min_length=1)