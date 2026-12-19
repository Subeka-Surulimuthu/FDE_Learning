from fastapi import FastAPI, HTTPException, status

from model import Invoice, InvoiceCreate
from service import InvoiceService


app = FastAPI(title='Invoice API')
invoice_service = InvoiceService()


@app.get('/invoices', response_model=list[Invoice])
def get_all_invoices():
    return invoice_service.get_all_invoices()


@app.get('/invoices/{invoice_id}', response_model=Invoice)
def get_invoice_by_id(invoice_id: str):
    try:
        return invoice_service.get_invoice_by_id(invoice_id)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        ) from error
    except LookupError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error)
        ) from error


@app.post('/invoices', response_model=Invoice, status_code=status.HTTP_201_CREATED)
def create_invoice(invoice: InvoiceCreate):
    try:
        return invoice_service.create_invoice(invoice)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error)
        ) from error


@app.put('/invoices/{invoice_id}', response_model=Invoice)
def update_invoice(invoice_id: str, invoice: Invoice):
    try:
        return invoice_service.update_invoice(invoice_id, invoice)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        ) from error
    except LookupError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error)
        ) from error


@app.delete('/invoices/{invoice_id}')
def delete_invoice(invoice_id: str):
    try:
        return {
            'message': 'Invoice deleted successfully',
            'deleted_invoice': invoice_service.delete_invoice(invoice_id)
        }
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        ) from error
    except LookupError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error)
        ) from error