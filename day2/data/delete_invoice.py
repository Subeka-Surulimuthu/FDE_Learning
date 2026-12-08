import csv
from pathlib import Path

from fastapi import FastAPI, HTTPException, status

if __package__:
    from .read_csv_file import read_csv_file
else:
    from read_csv_file import read_csv_file


INVOICES_CSV_PATH = Path(__file__).with_name("invoices.csv")
CSV_FIELDNAMES = [
    "invoice_id",
    "invoice_vendor",
    "invoice_amount",
    "invoice_status",
]

app = FastAPI()


def delete_invoice_from_csv(file_path, invoice_id):
    invoices = read_csv_file(file_path)
    remaining_invoices = [
        invoice for invoice in invoices if invoice.get("invoice_id") != invoice_id
    ]

    if len(remaining_invoices) == len(invoices):
        return None

    deleted_invoice = next(
        invoice for invoice in invoices if invoice.get("invoice_id") == invoice_id
    )

    with open(file_path, mode="w", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=CSV_FIELDNAMES)
        writer.writeheader()
        writer.writerows(remaining_invoices)

    return deleted_invoice


@app.delete(
    "/invoices/{invoice_id}",
    status_code=status.HTTP_200_OK,
)
def delete_invoice(invoice_id: str):
    deleted_invoice = delete_invoice_from_csv(INVOICES_CSV_PATH, invoice_id)
    if deleted_invoice is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Invoice with ID '{invoice_id}' was not found.",
        )

    return {
        "message": f"Invoice '{invoice_id}' deleted successfully.",
        "invoice": deleted_invoice,
    }