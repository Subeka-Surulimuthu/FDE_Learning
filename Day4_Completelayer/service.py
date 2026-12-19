from pathlib import Path
from typing import Dict, List

from pydantic import ValidationError

from model import Invoice, InvoiceCreate
from repositary import InvoiceRepository


class InvoiceService:
    def __init__(self, json_file: Path = None):
        if json_file is None:
            json_file = (
                Path(__file__).resolve().parent
                / 'data'
                / 'invoices.json'
            )
        self.repository = InvoiceRepository(str(json_file))

    def get_all_invoices(self) -> List[Invoice]:
        records = self.repository.read_all_invoices()
        return [self._validate_invoice(record) for record in records]

    def get_invoice_by_id(self, invoice_id: str) -> Invoice:
        self._validate_invoice_id(invoice_id)
        record = self.repository.read_invoice_by_id(invoice_id)
        return self._validate_invoice(record)

    def create_invoice(self, invoice: InvoiceCreate) -> Invoice:
        if not isinstance(invoice, InvoiceCreate):
            raise TypeError('invoice must be an InvoiceCreate model.')

        existing_records = self.repository.read_all_invoices()
        next_number = self._get_next_invoice_number(existing_records)
        next_invoice_id = f'INV-{next_number}'

        created_invoice = Invoice(
            invoice_id=next_invoice_id,
            **invoice.model_dump(mode='python')
        )
        existing_records.append(created_invoice.model_dump(mode='json'))
        self.repository.write_all_invoices(existing_records)
        return created_invoice

    def update_invoice(self, invoice_id: str, invoice: Invoice) -> Invoice:
        self._validate_invoice_id(invoice_id)

        if not isinstance(invoice, Invoice):
            raise TypeError('invoice must be an Invoice model.')
        if invoice.invoice_id != invoice_id:
            raise ValueError(
                'The invoice_id in the request body must match the URL invoice_id.'
            )

        records = self.repository.read_all_invoices()
        for index, record in enumerate(records):
            if record.get('invoice_id') == invoice_id:
                if (
                    invoice.invoice_id != invoice_id
                    and any(
                        other.get('invoice_id') == invoice.invoice_id
                        for other in records
                    )
                ):
                    raise ValueError(
                        f'Invoice ID already exists: {invoice.invoice_id}'
                    )

                records[index] = invoice.model_dump(mode='json')
                self.repository.write_all_invoices(records)
                return invoice

        raise LookupError(f'Invoice ID not found: {invoice_id}')

    def delete_invoice(self, invoice_id: str) -> Dict:
        self._validate_invoice_id(invoice_id)

        records = self.repository.read_all_invoices()
        for index, record in enumerate(records):
            if record.get('invoice_id') == invoice_id:
                deleted_invoice = records.pop(index)
                self.repository.write_all_invoices(records)
                return deleted_invoice

        raise LookupError(f'Invoice ID not found: {invoice_id}')

    @staticmethod
    def _validate_invoice(record: Dict) -> Invoice:
        if not isinstance(record, dict):
            raise TypeError('Each invoice must be a JSON object.')

        try:
            return Invoice.model_validate(record)
        except ValidationError as error:
            raise ValueError(f'Invalid invoice data: {error}') from error

    @staticmethod
    def _validate_invoice_id(invoice_id: str) -> None:
        if not isinstance(invoice_id, str) or not invoice_id.strip():
            raise ValueError('invoice_id must be a non-empty string.')

    @staticmethod
    def _get_next_invoice_number(records: List[Dict]) -> int:
        invoice_numbers = []

        for record in records:
            invoice_id = record.get('invoice_id')
            if isinstance(invoice_id, str) and invoice_id.startswith('INV-'):
                suffix = invoice_id.removeprefix('INV-')
                if suffix.isdigit():
                    invoice_numbers.append(int(suffix))

        return max(invoice_numbers, default=1000) + 1
