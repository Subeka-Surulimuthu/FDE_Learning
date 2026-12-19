import json
from pathlib import Path
from typing import Dict, List


class InvoiceRepository:
    def __init__(self, json_file: str = 'invoices.json'):
        self.json_file = Path(__file__).resolve().parent / json_file

    def read_all_invoices(self) -> List[Dict]:
        """Read and return every invoice."""
        try:
            with self.json_file.open(mode='r', encoding='utf-8') as file:
                invoices = json.load(file)
        except FileNotFoundError as error:
            raise FileNotFoundError(
                f'Invoice file not found: {self.json_file}'
            ) from error
        except json.JSONDecodeError as error:
            raise ValueError(
                f'Invalid JSON in {self.json_file}: {error.msg}'
            ) from error

        if not isinstance(invoices, list):
            raise TypeError('The invoice JSON must contain an array.')

        return invoices

    def read_invoice_by_id(self, invoice_id: str) -> Dict:
        """Read one invoice by invoice_id."""
        if not isinstance(invoice_id, str) or not invoice_id.strip():
            raise ValueError('invoice_id must be a non-empty string.')

        invoice_id = invoice_id.strip()

        for invoice in self.read_all_invoices():
            if not isinstance(invoice, dict):
                raise TypeError('Each invoice must be a JSON object.')
            if invoice.get('invoice_id') == invoice_id:
                return invoice

        raise LookupError(f'Invoice ID not found: {invoice_id}')

    def write_all_invoices(self, invoices: List[Dict]) -> None:
        """Replace the JSON file with all supplied invoices."""
        if not isinstance(invoices, list):
            raise TypeError('invoices must be a list.')

        for index, invoice in enumerate(invoices, start=1):
            if not isinstance(invoice, dict):
                raise TypeError(f'Invoice record {index} must be a JSON object.')

        try:
            with self.json_file.open(mode='w', encoding='utf-8') as file:
                json.dump(invoices, file, indent=2, ensure_ascii=False)
        except OSError as error:
            raise OSError(
                f'Unable to write invoice file: {self.json_file}'
            ) from error

    def write_invoice(self, invoice: Dict) -> Dict:
        """Create or update an invoice and write it into the JSON file."""
        if not isinstance(invoice, dict):
            raise TypeError('invoice must be a JSON object.')

        invoice_id = invoice.get('invoice_id')
        if not isinstance(invoice_id, str) or not invoice_id.strip():
            raise ValueError('invoice_id must be a non-empty string.')

        invoices = self.read_all_invoices()
        for index, existing_invoice in enumerate(invoices):
            if existing_invoice.get('invoice_id') == invoice_id:
                invoices[index] = invoice
                self.write_all_invoices(invoices)
                return invoice

        invoices.append(invoice)
        self.write_all_invoices(invoices)
        return invoice


if __name__ == '__main__':
    repository = InvoiceRepository()

    print(repository.read_all_invoices())
    print(repository.read_invoice_by_id('INV-1002'))