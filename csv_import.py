import csv
from datetime import date
from io import StringIO


def parse_expenses(csv_text: str) -> list[tuple[str, str, int]]:
    reader = csv.reader(StringIO(csv_text, newline=""), strict=True)
    expenses = []

    try:
        if next(reader, None) != ["date", "category", "amount_huf"]:
            raise ValueError("Az elvárt fejléc: date,category,amount_huf")

        for row in reader:
            line = reader.line_num

            if len(row) != 3:
                raise ValueError(f"{line}. sor: három mező szükséges")

            date_text, category, amount_text = (field.strip() for field in row)

            date_error = f"{line}. sor: érvényes YYYY-MM-DD dátum szükséges"
            try:
                parsed_date = date.fromisoformat(date_text)
            except ValueError as exc:
                raise ValueError(date_error) from exc
            if parsed_date.isoformat() != date_text:
                raise ValueError(date_error)

            if not category:
                raise ValueError(f"{line}. sor: a kategória üres")

            amount_error = f"{line}. sor: az összegnek pozitív egésznek kell lennie"
            try:
                amount = int(amount_text)
            except ValueError as exc:
                raise ValueError(amount_error) from exc
            if amount <= 0:
                raise ValueError(amount_error)

            expenses.append((date_text, category, amount))
    except csv.Error as exc:
        raise ValueError(f"{reader.line_num}. sor: hibás CSV") from exc

    if not expenses:
        raise ValueError("A CSV-ben legalább egy adatsor szükséges")

    return expenses