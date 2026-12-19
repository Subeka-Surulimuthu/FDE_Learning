import argparse
import json
import os
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote, urlparse


def load_database_url() -> str:
    env_file = Path(__file__).resolve().parent / '.env'
    if not env_file.exists():
        raise ValueError(f'.env file not found: {env_file}')

    for line in env_file.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if line and not line.startswith('#') and '=' in line:
            key, value = line.split('=', 1)
            os.environ.setdefault(key.strip(), value.strip())

    database_url = os.getenv('DATABASE_URL')
    if not database_url:
        raise ValueError('DATABASE_URL is missing from the .env file.')

    return database_url


def validate_table_name(table_name: str) -> str:
    if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', table_name):
        raise ValueError(
            'Table name must contain only letters, numbers, and underscores.'
        )
    return table_name


def fetch_records(table_name: str, limit: int = None):
    table_name = validate_table_name(table_name)
    database_url = load_database_url()
    database_url = re.sub(
        r'^postgresql(?:\+\w+)?://',
        'postgresql://',
        database_url
    )
    parsed_url = urlparse(database_url)

    host = parsed_url.hostname or 'localhost'
    port = parsed_url.port or 5432
    username = unquote(parsed_url.username or '')
    password = unquote(parsed_url.password or '')
    database = unquote(parsed_url.path.lstrip('/'))

    query = f'Select row_to_json(record) From "{table_name}" AS record'
    if limit is not None:
        query += f' Limit {limit}'
    query += ';'
    environment = os.environ.copy()
    environment['PGPASSWORD'] = password

    try:
        result = subprocess.run(
            [
                'psql',
                '-h', host,
                '-p', str(port),
                '-U', username,
                '-d', database,
                '-t',
                '-A',
                '-c', query
            ],
            capture_output=True,
            text=True,
            env=environment,
            check=True
        )
    except subprocess.CalledProcessError as error:
        error_text = error.stderr.strip()
        if 'does not exist' in error_text:
            raise LookupError(
                f'Table "{table_name}" does not exist in {database}.'
            ) from error
        raise ConnectionError(error_text or 'PostgreSQL query failed.') from error

    records = []
    for line in result.stdout.splitlines():
        if line.strip():
            records.append(json.loads(line))
    return records


def insert_record(table_name: str, record: dict):
    table_name = validate_table_name(table_name)
    database_url = load_database_url()
    database_url = re.sub(
        r'^postgresql(?:\+\w+)?://',
        'postgresql://',
        database_url
    )
    parsed_url = urlparse(database_url)

    host = parsed_url.hostname or 'localhost'
    port = parsed_url.port or 5432
    username = unquote(parsed_url.username or '')
    password = unquote(parsed_url.password or '')
    database = unquote(parsed_url.path.lstrip('/'))

    allowed_columns = [
        'invoice_id',
        'vendor',
        'amount',
        'status',
        'approval'
    ]
    missing_columns = [
        column for column in allowed_columns
        if column not in record
    ]
    if missing_columns:
        raise ValueError(
            'Missing required fields: ' + ', '.join(missing_columns)
        )

    extra_columns = [
        column for column in record
        if column not in allowed_columns
    ]
    if extra_columns:
        raise ValueError(
            'Unexpected fields: ' + ', '.join(extra_columns)
        )

    if not re.fullmatch(r'INV-\d+', str(record['invoice_id'])):
        raise ValueError('invoice_id must use format INV-123.')

    try:
        amount = float(record['amount'])
    except (TypeError, ValueError) as error:
        raise ValueError('amount must be numeric.') from error
    if amount < 0:
        raise ValueError('amount cannot be negative.')

    def sql_literal(value):
        return "'" + str(value).replace("'", "''") + "'"

    query = (
        'WITH inserted AS ('
        f'INSERT INTO "{table_name}" '
        '(invoice_id, vendor, amount, status, approval) '
        'VALUES ('
        f'{sql_literal(record["invoice_id"])}, '
        f'{sql_literal(record["vendor"])}, '
        f'{amount}, '
        f'{sql_literal(record["status"])}, '
        f'{sql_literal(record["approval"])}) '
        'RETURNING *'
        ') SELECT row_to_json(inserted) FROM inserted;'
    )

    command = [
        'psql',
        '-h', host,
        '-p', str(port),
        '-U', username,
        '-d', database,
        '-t',
        '-A',
        '-c', query
    ]

    environment = os.environ.copy()
    environment['PGPASSWORD'] = password

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            env=environment,
            check=True
        )
    except subprocess.CalledProcessError as error:
        error_text = error.stderr.strip()
        if 'duplicate key' in error_text:
            raise ValueError(
                f'Duplicate invoice_id: {record["invoice_id"]}'
            ) from error
        if 'permission denied' in error_text:
            raise PermissionError(
                'fde_user does not have INSERT permission.'
            ) from error
        raise ConnectionError(error_text or 'PostgreSQL insert failed.') from error

    for line in result.stdout.splitlines():
        if line.strip():
            return json.loads(line)

    raise ConnectionError('PostgreSQL did not return the inserted record.')


def main():
    parser = argparse.ArgumentParser(
        description='Fetch records from a PostgreSQL table.'
    )
    parser.add_argument(
        'table',
        nargs='?',
        default='invoices',
        help='PostgreSQL table name (default: invoices)'
    )
    parser.add_argument(
        '--limit',
        type=int,
        default=None,
        help='Maximum number of records to fetch (default: all)'
    )
    parser.add_argument('--insert', action='store_true')
    parser.add_argument('--invoice-id')
    parser.add_argument('--vendor')
    parser.add_argument('--amount')
    parser.add_argument('--status')
    parser.add_argument('--approval')
    args = parser.parse_args()

    if args.limit is not None and args.limit < 1:
        parser.error('--limit must be greater than zero')

    try:
        if args.insert:
            missing = [
                option for option, value in [
                    ('--invoice-id', args.invoice_id),
                    ('--vendor', args.vendor),
                    ('--amount', args.amount),
                    ('--status', args.status),
                    ('--approval', args.approval)
                ]
                if value is None
            ]
            if missing:
                parser.error('Missing insert options: ' + ', '.join(missing))

            record = {
                'invoice_id': args.invoice_id,
                'vendor': args.vendor,
                'amount': args.amount,
                'status': args.status,
                'approval': args.approval
            }
            inserted = insert_record(args.table, record)
            print(json.dumps(inserted, indent=2, ensure_ascii=False))
        else:
            records = fetch_records(args.table, args.limit)
            print(json.dumps(records, indent=2, ensure_ascii=False))
    except (LookupError, ValueError, ConnectionError, PermissionError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
