def read_from_csv(file_path):
    """
    Reads data from a CSV file and returns it as a list of dictionaries.

    :param file_path: The path to the CSV file.
    :return: A list of dictionaries representing the rows in the CSV file.
    """
    import csv

    data = []
    with open(file_path, mode='r', newline='', encoding='utf-8') as csvfile:
        reader = csv.DictReader(csvfile)
        for row in reader:
            data.append(row)

    return data


def convert_csv_to_json(csv_file_path, json_file_path):
    """Convert CSV to JSON, reverse field order, and skip the final CSV data row."""
    import json

    data = read_from_csv(csv_file_path)
    data = data[:-1]
    data = [
        {key: value for key, value in reversed(row.items())}
        for row in data
    ]

    with open(json_file_path, mode='w', encoding='utf-8') as json_file:
        json.dump(data, json_file, indent=2, ensure_ascii=False)


def read_json_in_reverse(json_file_path):
    """Read a JSON array and return its records."""
    import json

    with open(json_file_path, mode='r', encoding='utf-8') as json_file:
        data = json.load(json_file)

    return data


if __name__ == '__main__':
    from pathlib import Path

    folder = Path(__file__).resolve().parent
    csv_file = folder / 'invoices.csv'
    json_file = folder / 'invoices.json'

    convert_csv_to_json(csv_file, json_file)

    reverse_records = read_json_in_reverse(json_file)
    print('JSON records in reverse order:')
    for record in reverse_records:
        print(record)