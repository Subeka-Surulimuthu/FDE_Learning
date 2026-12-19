import json
from pathlib import Path
from typing import List

from pydantic import ValidationError

from models import Invoice


class InvoiceService:
    def __init__(self, data_file: Path):
        self.data_file = data_file
        self.invoices = self.load_invoices()

    def load_invoices(self) -> List[Invoice]:
        try:
            with self.data_file.open(mode='r', encoding='utf-8') as file:
                records = json.load(file)
        except FileNotFoundError as error:
            raise FileNotFoundError(
                f'Data file not found: {self.data_file}'
            ) from error
        except json.JSONDecodeError as error:
            raise ValueError(
                f'Invalid JSON in {self.data_file}: {error.msg}'
            ) from error

        if not isinstance(records, list):
            raise TypeError('The invoice data must contain a JSON array.')

        try:
            return [Invoice.model_validate(record) for record in records]
        except ValidationError as error:
            raise ValueError(
                f'Invalid invoice data in {self.data_file}: {error}'
            ) from error

    def get_address_by_invoice_id(self, invoice_id: str):
        if not isinstance(invoice_id, str) or not invoice_id.strip():
            raise ValueError('invoice_id must be a non-empty string.')

        invoice_id = invoice_id.strip()
        if not invoice_id.startswith('INV-'):
            raise ValueError(
                'invoice_id must start with INV-, for example INV-102.'
            )

        for invoice in self.invoices:
            if invoice.invoice_id == invoice_id:
                return invoice.address

        raise LookupError(f'Invoice ID not found: {invoice_id}')

    def create_invoice(self, invoice: Invoice) -> Invoice:
        if not isinstance(invoice, Invoice):
            raise TypeError('invoice must be an Invoice model.')

        for existing_invoice in self.invoices:
            if existing_invoice.invoice_id == invoice.invoice_id:
                raise ValueError(
                    f'Invoice ID already exists: {invoice.invoice_id}'
                )

        self.invoices.append(invoice)

        try:
            with self.data_file.open(mode='w', encoding='utf-8') as file:
                json.dump(
                    [item.model_dump() for item in self.invoices],
                    file,
                    indent=2,
                    ensure_ascii=False
                )
        except OSError as error:
            self.invoices.remove(invoice)
            raise OSError(
                f'Unable to save invoice data to {self.data_file}'
            ) from error

        return invoice