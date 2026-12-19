import os
import re
from pathlib import Path

import psycopg
from psycopg import errors


def load_database_url():
    env_file = Path(__file__).resolve().parent / '.env'

    for line in env_file.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if line and not line.startswith('#') and '=' in line:
            key, value = line.split('=', 1)
            os.environ.setdefault(key.strip(), value.strip())

    database_url = os.getenv('DATABASE_URL')
    if not database_url:
        raise ValueError('DATABASE_URL is missing from the .env file.')

    return database_url


invoice_record = {
    'invoice_id': 'INV-109',
    'vendor': 'Global Services Ltd',
    'amount': 185000,
    'status': 'PENDING',
    'approval': 'MANAGER_REVIEW'
}


def insert_invoice(record):
    if not re.fullmatch(r'INV-\d+', record['invoice_id']):
        raise ValueError('invoice_id must use format INV-123.')

    if not isinstance(record['amount'], (int, float)):
        raise TypeError('amount must be numeric.')
    if record['amount'] < 0:
        raise ValueError('amount cannot be negative.')

    required_fields = ['invoice_id', 'vendor', 'amount', 'status', 'approval']
    missing_fields = [field for field in required_fields if field not in record]
    if missing_fields:
        raise ValueError(
            'Missing required fields: ' + ', '.join(missing_fields)
        )

    database_url = load_database_url()
    database_url = re.sub(
        r'^postgresql(?:\+\w+)?://',
        'postgresql://',
        database_url
    )

    connection = psycopg.connect(database_url)
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO invoices (
                    invoice_id,
                    vendor,
                    amount,
                    status,
                    approval
                )
                VALUES (%s, %s, %s, %s, %s)
                RETURNING invoice_id, vendor, amount, status, approval
                """,
                (
                    record['invoice_id'],
                    record['vendor'],
                    record['amount'],
                    record['status'],
                    record['approval']
                )
            )
            inserted_record = cursor.fetchone()
            connection.commit()

        if inserted_record is None:
            raise RuntimeError('PostgreSQL did not return the inserted record.')

        column_names = [
            'invoice_id',
            'vendor',
            'amount',
            'status',
            'approval'
        ]
        return dict(zip(column_names, inserted_record))
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


if __name__ == '__main__':
    try:
        print(insert_invoice(invoice_record))
    except errors.UniqueViolation:
        print(
            f'Error: Invoice ID {invoice_record["invoice_id"]} already exists.',
            flush=True
        )
