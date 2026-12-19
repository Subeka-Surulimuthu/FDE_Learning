from pathlib import Path

from fastapi import FastAPI, HTTPException, status

from models import Address, Invoice
from service import InvoiceService


app = FastAPI(title='Invoice Address Service')
data_file = Path(__file__).resolve().parent / 'data.json'
invoice_service = InvoiceService(data_file)


@app.get('/invoices/{invoice_id}/address', response_model=Address)
def get_address_by_invoice_id(invoice_id: str):
    try:
        return invoice_service.get_address_by_invoice_id(invoice_id)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@app.post('/invoices', response_model=Invoice, status_code=status.HTTP_201_CREATED)
def create_invoice(invoice: Invoice):
    try:
        return invoice_service.create_invoice(invoice)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except OSError as error:
        raise HTTPException(status_code=500, detail=str(error)) from error
