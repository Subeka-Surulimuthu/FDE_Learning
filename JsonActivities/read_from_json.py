import json
from pathlib import Path


def read_status_and_currency(json_file_path):
    """Read and validate invoice status and currency values."""
    with open(json_file_path, mode='r', encoding='utf-8') as json_file:
        invoices = json.load(json_file)

    if not isinstance(invoices, list):
        raise TypeError('The JSON root must be a list.')

    for index, invoice in enumerate(invoices, start=1):
        if not isinstance(invoice, dict):
            raise TypeError(f'Record {index} must be a JSON object.')

        if 'status' not in invoice:
            raise KeyError(f'Missing "status" key in record {index}.')
        if 'currency' not in invoice:
            raise KeyError(f'Missing "currency" key in record {index}.')

        status = invoice['status']
        currency = invoice['currency']
        date = invoice['invoice_date']

        # if not isinstance(status, (int, float)) or isinstance(status, bool):
        #     raise TypeError(f'"status" in record {index} must be numeric.')
        # if not isinstance(currency, str):
        #     raise TypeError(f'"currency" in record {index} must be alphabetic text.')
        # if not currency.isalpha():
        #     raise TypeError(f'"currency" in record {index} must contain letters only.')

        print({'status': status, 'currency': currency, 'date': date})


if __name__ == '__main__':
    json_file = Path(__file__).resolve().parent / 'invoices.json'
    read_status_and_currency(json_file)
