from pydantic import BaseModel, Field


class Address(BaseModel):
    street: str = Field(min_length=1)
    city: str = Field(min_length=1)
    state: str = Field(min_length=2, max_length=2)
    zip: str = Field(min_length=1)


class Invoice(BaseModel):
    invoice_id: str = Field(pattern=r'^INV-\d+$')
    vendor_name: str = Field(min_length=1)
    amount: str = Field(pattern=r'^\d+$')
    status: str = Field(pattern=r'^PAID$|^PENDING$|^OVERDUE$')
    address: Address
