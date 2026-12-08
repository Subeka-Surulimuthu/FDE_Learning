from pathlib import Path

from fastapi import FastAPI
from fastapi import HTTPException, status
from pydantic import BaseModel, Field

if __package__:
    from .read_csv_file import append_invoice
else:
    from read_csv_file import append_invoice


class Invoice(BaseModel):
    invoice_id: str = Field(min_length=1)
    invoice_vendor: str = Field(min_length=1)
    invoice_amount: int = Field(gt=0)
    invoice_status: str = Field(min_length=1)

app = FastAPI()


@app.post("/invoices", status_code=status.HTTP_201_CREATED)
def create_invoice(invoice: Invoice):
    invoices_path = Path(__file__).with_name("invoices.csv")

    try:
        was_created = append_invoice(invoices_path, invoice.model_dump())
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error

    if not was_created:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Invoice ID '{invoice.invoice_id}' already exists.",
        )

    return {
        "message": "Invoice created successfully",
        "invoice": invoice.model_dump(),
    }