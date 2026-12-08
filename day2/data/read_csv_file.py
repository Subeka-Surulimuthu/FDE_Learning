import csv
from pathlib import Path

CSV_FIELDNAMES = [
    "invoice_id",
    "invoice_vendor",
    "invoice_amount",
    "invoice_status",
]


def read_csv_file(file_path):
    """
    Reads a CSV file and returns its content as a list of dictionaries.

    :param file_path: Path to the CSV file.
    :return: List of dictionaries representing the rows in the CSV file.
    """
    with open(file_path, mode="r", newline="", encoding="utf-8") as csvfile:
        reader = csv.DictReader(csvfile)
        return list(reader)


def sum_matching_invoice_amounts(invoices):
    """Return the sum for invoices over 50000 from vendors containing 's'."""
    total = 0

    for invoice in invoices:
        vendor = (invoice.get("invoice_vendor") or "").casefold()
        try:
            amount = int(invoice.get("invoice_amount") or "")
        except (TypeError, ValueError):
            continue

        if amount > 50000 and "s" in vendor:
            total += amount

    return total


def append_invoice(file_path, invoice):
    """Append an invoice unless its ID is already present."""
    fieldnames = [
        "invoice_id",
        "invoice_vendor",
        "invoice_amount",
        "invoice_status",
    ]
    file_path = Path(file_path)
    normalized_invoice = {
        field: str(invoice[field]).strip()
        for field in fieldnames
    }

    missing_fields = [
        field for field, value in normalized_invoice.items() if not value
    ]
    if missing_fields:
        raise ValueError(f"Invoice fields cannot be blank: {', '.join(missing_fields)}")

    try:
        normalized_invoice["invoice_amount"] = str(
            int(normalized_invoice["invoice_amount"])
        )
    except ValueError as error:
        raise ValueError("Invoice amount must be a whole number.") from error

    if file_path.exists() and file_path.stat().st_size > 0:
        existing_invoices = read_csv_file(file_path)
        if any(
            existing.get("invoice_id") == normalized_invoice["invoice_id"]
            for existing in existing_invoices
        ):
            return False

    is_empty = not file_path.exists() or file_path.stat().st_size == 0
    needs_newline = False

    if not is_empty:
        with file_path.open("rb") as csvfile:
            csvfile.seek(-1, 2)
            needs_newline = csvfile.read(1) not in (b"\n", b"\r")

    with file_path.open(mode="a", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        if is_empty:
            writer.writeheader()
        elif needs_newline:
            csvfile.write("\n")
        writer.writerow(normalized_invoice)

    return True


def update_invoice_in_csv(file_path, invoice_id, updates):
    """Update an existing invoice and return it, or None if it does not exist."""
    file_path = Path(file_path)
    invoices = read_csv_file(file_path)
    updated_invoice = None

    for invoice in invoices:
        if invoice.get("invoice_id") == invoice_id:
            for field, value in updates.items():
                if field not in CSV_FIELDNAMES or field == "invoice_id":
                    raise ValueError(f"Field '{field}' cannot be updated.")
                if value is None or (isinstance(value, str) and not value.strip()):
                    raise ValueError(f"Field '{field}' cannot be blank.")
                invoice[field] = str(value).strip()
            updated_invoice = invoice
            break

    if updated_invoice is None:
        return None

    with file_path.open(mode="w", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=CSV_FIELDNAMES)
        writer.writeheader()
        writer.writerows(
            {field: invoice.get(field, "") for field in CSV_FIELDNAMES}
            for invoice in invoices
        )

    return updated_invoice


def delete_invoice_from_csv(file_path, invoice_id):
    """Delete an invoice by ID and return it, or None if it does not exist."""
    file_path = Path(file_path)
    invoices = read_csv_file(file_path)
    deleted_invoice = next(
        (invoice for invoice in invoices if invoice.get("invoice_id") == invoice_id),
        None,
    )
    if deleted_invoice is None:
        return None

    remaining_invoices = [
        invoice for invoice in invoices if invoice.get("invoice_id") != invoice_id
    ]
    with file_path.open(mode="w", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=CSV_FIELDNAMES)
        writer.writeheader()
        writer.writerows(
            {field: invoice.get(field, "") for field in CSV_FIELDNAMES}
            for invoice in remaining_invoices
        )

    return deleted_invoice


if __name__ == "__main__":
    invoices_path = Path(__file__).with_name("invoices.csv")
    new_invoice = {
        "invoice_id": "INV-108",
        "invoice_vendor": "Sapphire Services",
        "invoice_amount": 68000,
        "invoice_status": "Pending",
    }

    if append_invoice(invoices_path, new_invoice):
        print(f"Appended invoice {new_invoice['invoice_id']}.")
    else:
        print(f"Invoice {new_invoice['invoice_id']} already exists; skipped.")

    invoices = read_csv_file(invoices_path)

    for invoice in invoices:
        print(invoice)

    matching_total = sum_matching_invoice_amounts(invoices)
    print(f"Matching invoice total: {matching_total}")