from pathlib import Path

if __package__:
    from .read_csv_file import read_csv_file
else:
    from read_csv_file import read_csv_file


def read_invoices_from_csv():
    invoices_path = Path(__file__).with_name("invoices.csv")
    return read_csv_file(invoices_path)
