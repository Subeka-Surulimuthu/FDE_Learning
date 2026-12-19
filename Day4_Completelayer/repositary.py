from typing import Dict, List

from psycopg2 import errors

from database import get_cursor


class InvoiceRepository:
    def __init__(self, json_file: str = None):
        # json_file is kept for compatibility with existing service calls.
        pass

    def read_all_invoices(self) -> List[Dict]:
        """Read every invoice from the json_invoices table."""
        with get_cursor() as cursor:
            cursor.execute(
                """
                SELECT status, currency, unit_price, quantity, item,
                       invoice_date, customer_name, invoice_id
                FROM json_invoices
                ORDER BY invoice_id
                """
            )
            rows = cursor.fetchall()

        return [self._row_to_invoice(row) for row in rows]

    def read_invoice_by_id(self, invoice_id: str) -> Dict:
        """Read one invoice by invoice_id using a SELECT query."""
        if not isinstance(invoice_id, str) or not invoice_id.strip():
            raise ValueError('invoice_id must be a non-empty string.')
        invoice_id = invoice_id.strip()

        with get_cursor() as cursor:
            cursor.execute(
                """
                SELECT status, currency, unit_price, quantity, item,
                       invoice_date, customer_name, invoice_id
                FROM json_invoices
                WHERE invoice_id = %s
                """,
                (invoice_id,)
            )
            row = cursor.fetchone()

        if row:
            return self._row_to_invoice(row)
        raise LookupError(f'Invoice ID not found: {invoice_id}')

    def write_all_invoices(self, invoices: List[Dict]) -> None:
        """Replace table rows using DELETE and INSERT queries."""
        if not isinstance(invoices, list):
            raise TypeError('invoices must be a list.')
        for index, invoice in enumerate(invoices, start=1):
            if not isinstance(invoice, dict):
                raise TypeError(f'Invoice record {index} must be a JSON object.')

        with get_cursor() as cursor:
            cursor.execute('DELETE FROM json_invoices')
            for invoice in invoices:
                cursor.execute(
                    """
                    INSERT INTO json_invoices (
                        invoice_id, status, currency, unit_price, quantity,
                        item, invoice_date, customer_name
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        invoice['invoice_id'],
                        invoice['status'],
                        invoice['currency'],
                        invoice['unit_price'],
                        invoice['quantity'],
                        invoice['item'],
                        invoice['invoice_date'],
                        invoice['customer_name']
                    )
                )

    def write_invoice(self, invoice: Dict) -> Dict:
        """Insert one invoice using an INSERT query."""
        if not isinstance(invoice, dict):
            raise TypeError('invoice must be a JSON object.')
        invoice_id = invoice.get('invoice_id')
        if not isinstance(invoice_id, str) or not invoice_id.strip():
            raise ValueError('invoice_id must be a non-empty string.')

        try:
            with get_cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO json_invoices (
                        invoice_id, status, currency, unit_price, quantity,
                        item, invoice_date, customer_name
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING invoice_id, status, currency, unit_price,
                              quantity, item, invoice_date, customer_name
                    """,
                    (
                        invoice_id,
                        invoice['status'],
                        invoice['currency'],
                        invoice['unit_price'],
                        invoice['quantity'],
                        invoice['item'],
                        invoice['invoice_date'],
                        invoice['customer_name']
                    )
                )
                row = cursor.fetchone()
            return self._row_to_invoice(row)
        except errors.UniqueViolation as error:
            raise ValueError(
                f'Invoice ID already exists: {invoice_id}'
            ) from error

    @staticmethod
    def _row_to_invoice(row) -> Dict:
        return {
            'status': row[0],
            'currency': row[1],
            'unit_price': str(row[2]),
            'quantity': str(row[3]),
            'item': row[4],
            'invoice_date': str(row[5]),
            'customer_name': row[6],
            'invoice_id': row[7]
        }