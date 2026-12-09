from app import app
from database import db, Inventory

PRODUCTS = [
    ("Safety Gloves", "Safety", "pairs"),
    ("Packing Tape", "Packaging", "rolls"),
    ("Cardboard Box", "Packaging", "pieces"),
    ("Hex Bolt", "Hardware", "pieces"),
    ("LED Bulb", "Electrical", "pieces"),
    ("Cable Tie", "Electrical", "packs"),
]

with app.app_context():
    if Inventory.query.first():
        print("Inventory already has data. Nothing added.")
    else:
        for i in range(120):
            name, category, unit = PRODUCTS[i % len(PRODUCTS)]
            db.session.add(Inventory(
                sku=f"SKU-{i + 1:04d}",
                item_name=f"{name} {i // len(PRODUCTS) + 1}",
                category=category,
                lot=f"LOT-{100 + i % 15}",
                shelf=f"{'ABCD'[i % 4]}-{i % 10 + 1:02d}",
                quantity=(i * 7) % 90,
                unit=unit,
                reorder_level=20,
            ))
        db.session.commit()
        print("Added 120 inventory items.")
