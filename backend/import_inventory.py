
import csv
from pathlib import Path

from app import app
from database import db, Inventory


CSV_FILE = (
    Path(__file__).resolve().parent.parent
    / "docs"
    / "smartstock_demo_inventory_15000.csv"
)


def import_inventory():
    if not CSV_FILE.exists():
        print(f"CSV file not found: {CSV_FILE}")
        return

    added = 0
    skipped = 0

    required_columns = {
        "sku",
        "item",
        "category",
        "expectedLot",
        "expectedShelf",
        "quantity",
        "unit",
        "reorderLevel",
    }

    with app.app_context():
        try:
            with open(
                CSV_FILE,
                "r",
                encoding="utf-8-sig",
                newline=""
            ) as file:

                reader = csv.DictReader(file)

                if not reader.fieldnames or not required_columns.issubset(
                    set(reader.fieldnames)
                ):
                    print("CSV headers do not match.")
                    print("Found:", reader.fieldnames)
                    return

                existing_skus = {
                    result[0]
                    for result in db.session.query(Inventory.sku).all()
                }

                for row in reader:
                    sku = row["sku"].strip()
                    item_name = row["item"].strip()
                    category = row["category"].strip()
                    lot = row["expectedLot"].strip()
                    shelf = row["expectedShelf"].strip()
                    unit = row["unit"].strip()

                    if not all([
                        sku, item_name, category,
                        lot, shelf, unit
                    ]):
                        skipped += 1
                        continue

                    if sku in existing_skus:
                        skipped += 1
                        continue

                    try:
                        quantity = int(row["quantity"])
                        reorder_level = int(row["reorderLevel"])
                    except (ValueError, TypeError):
                        skipped += 1
                        continue

                    if quantity < 0 or reorder_level < 0:
                        skipped += 1
                        continue

                    record = Inventory(
                        sku=sku,
                        item_name=item_name,
                        category=category,
                        lot=lot,
                        shelf=shelf,
                        quantity=quantity,
                        unit=unit,
                        reorder_level=reorder_level,
                    )

                    db.session.add(record)
                    existing_skus.add(sku)
                    added += 1

                db.session.commit()

            print("Inventory import completed.")
            print(f"Records added: {added}")
            print(f"Records skipped: {skipped}")
            print(
                "Total inventory records:",
                Inventory.query.count()
            )

        except Exception as error:
            db.session.rollback()
            print("Inventory import failed.")
            print("Error:", error)


if __name__ == "__main__":
    import_inventory()
