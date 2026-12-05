invoices = [
    {"id": "INV-101", "vendor": "ABC Ltd", "amount": 85000},
    {"id": "INV-102", "vendor": "XYZ Corp", "amount": 142500},
    {"id": "INV-103", "vendor": "ABC Ltd", "amount": 550000},
    {"id": "INV-104", "vendor": "Delta Ltd", "amount": 25000},
    {"id": "INV-105", "vendor": "XYZ Corp", "amount": 47500},
    {"id": "INV-106", "vendor": "ABC Ltd", "amount": 120000},
]

total_by_vendor = {}

for invoice in invoices:
    vendor = invoice["vendor"]
    if vendor in total_by_vendor:
        total_by_vendor[vendor] += invoice["amount"]
    else:
        total_by_vendor[vendor] = invoice["amount"]

for vendor, total in total_by_vendor.items():
    print(f"{vendor}: {total}")

highest_vendor = max(total_by_vendor, key=total_by_vendor.get)
print(f"Highest spend: {highest_vendor}: {total_by_vendor[highest_vendor]}")

def process_approval_queue(invoices):
    escalated = []

    for invoice in invoices:
        amount = invoice["amount"]
        if amount > 500000:
            invoice["approver"] = "Finance Controller"
        elif amount > 100000:
            invoice["approver"] = "Manager"
        else:
            invoice["approver"] = "Standard Process"

        print(f"{invoice['id']} -> {invoice['approver']}")
        if invoice["approver"] != "Standard Process":
            escalated.append(invoice["id"])

    return escalated


escalated = process_approval_queue(invoices)
print(escalated)
print(len(escalated))
