
from sqlalchemy import inspect, text
from app import app
from database import db


def migrate_inventory():
    with app.app_context():
        engine = db.engine

        with engine.begin() as connection:
            inspector = inspect(connection)

            if "inventory" not in inspector.get_table_names():
                print("Inventory table does not exist.")
                return

            columns = {
                column["name"]
                for column in inspector.get_columns("inventory")
            }

            migrations = {
                "sku": "VARCHAR(50)",
                "category": "VARCHAR(100) NOT NULL DEFAULT 'General'",
                "quantity": "INTEGER NOT NULL DEFAULT 0",
                "unit": "VARCHAR(30) NOT NULL DEFAULT 'pieces'",
                "reorder_level": "INTEGER NOT NULL DEFAULT 20",
            }

            for column_name, column_definition in migrations.items():
                if column_name not in columns:
                    connection.execute(text(
                        f"ALTER TABLE inventory ADD COLUMN "
                        f"{column_name} {column_definition}"
                    ))
                    print(f"Added column: {column_name}")

            connection.execute(text("""
                UPDATE inventory
                SET sku = 'LEGACY-' || id
                WHERE sku IS NULL OR sku = ''
            """))

            connection.execute(text("""
                CREATE UNIQUE INDEX IF NOT EXISTS
                ix_inventory_sku_unique
                ON inventory (sku)
            """))

            connection.execute(text("""
                CREATE INDEX IF NOT EXISTS
                ix_inventory_category
                ON inventory (category)
            """))

            connection.execute(text("""
                CREATE INDEX IF NOT EXISTS
                ix_inventory_lot
                ON inventory (lot)
            """))

            connection.execute(text("""
                CREATE INDEX IF NOT EXISTS
                ix_inventory_shelf
                ON inventory (shelf)
            """))

            count = connection.execute(text(
                "SELECT COUNT(*) FROM inventory"
            )).scalar()

            print("Inventory migration completed.")
            print("Existing inventory records preserved:", count)


if __name__ == "__main__":
    migrate_inventory()
