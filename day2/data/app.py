from pathlib import Path

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

if __package__:
    from .read_csv_expose_api import read_invoices_from_csv
    from .read_csv_file import (
        append_invoice,
        delete_invoice_from_csv,
        update_invoice_in_csv,
    )
else:
    from read_csv_expose_api import read_invoices_from_csv
    from read_csv_file import (
        append_invoice,
        delete_invoice_from_csv,
        update_invoice_in_csv,
    )

app = FastAPI()
INVOICES_CSV_PATH = Path(__file__).with_name("invoices.csv")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:3001",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)


class InvoiceCreate(BaseModel):
    invoice_id: str = Field(min_length=1)
    invoice_vendor: str = Field(min_length=1)
    invoice_amount: int = Field(gt=0)
    invoice_status: str = Field(min_length=1)


class InvoiceUpdate(BaseModel):
    invoice_vendor: str | None = Field(default=None, min_length=1)
    invoice_amount: int | None = Field(default=None, gt=0)
    invoice_status: str | None = Field(default=None, min_length=1)


@app.get("/invoices")
def get_invoices():
    return read_invoices_from_csv()


@app.get("/invoices/{invoice_id}")
def get_invoice_by_id(invoice_id: str):
    for invoice in read_invoices_from_csv():
        if invoice.get("invoice_id") == invoice_id:
            return invoice

    raise HTTPException(
        status_code=404,
        detail=f"Invoice with ID '{invoice_id}' was not found.",
    )


@app.post("/invoices", status_code=status.HTTP_201_CREATED)
def create_invoice(invoice: InvoiceCreate):
    try:
        was_created = append_invoice(INVOICES_CSV_PATH, invoice.model_dump())
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    if not was_created:
        raise HTTPException(
            status_code=409,
            detail=f"Invoice ID '{invoice.invoice_id}' already exists.",
        )

    return invoice.model_dump()


@app.put("/invoices/{invoice_id}")
def update_invoice(invoice_id: str, updates: InvoiceUpdate):
    changes = updates.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=400, detail="Provide at least one field to update.")

    try:
        updated_invoice = update_invoice_in_csv(
            INVOICES_CSV_PATH,
            invoice_id,
            changes,
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    if updated_invoice is None:
        raise HTTPException(
            status_code=404,
            detail=f"Invoice with ID '{invoice_id}' was not found.",
        )

    return updated_invoice


@app.delete("/invoices/{invoice_id}")
def remove_invoice(invoice_id: str):
    deleted_invoice = delete_invoice_from_csv(INVOICES_CSV_PATH, invoice_id)
    if deleted_invoice is None:
        raise HTTPException(
            status_code=404,
            detail=f"Invoice with ID '{invoice_id}' was not found.",
        )

    return {"message": "Invoice deleted successfully.", "invoice": deleted_invoice}