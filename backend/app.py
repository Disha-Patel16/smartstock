
import os

from flask import Flask, jsonify, request, send_from_directory
from sqlalchemy import inspect, text, or_
from sqlalchemy.exc import SQLAlchemyError

from database import db, Case, CaseNote, Inventory


app = Flask(__name__)

database_url = os.environ.get(
    "DATABASE_URL",
    "sqlite:///smartstock.db"
)

if database_url.startswith("postgres://"):
    database_url = database_url.replace(
        "postgres://",
        "postgresql://",
        1
    )

app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["MAX_CONTENT_LENGTH"] = 1024 * 1024

db.init_app(app)


# ==================================================
# DATABASE MIGRATION
# ==================================================

def migrate_database():

    inspector = inspect(db.engine)

    if "cases" not in inspector.get_table_names():
        return

    columns = {
        column["name"]
        for column in inspector.get_columns("cases")
    }

    migrations = {
        "mismatch_type": "VARCHAR(20)",
        "assigned_to": "VARCHAR(100)",
        "inventory_id": "INTEGER"
    }

    for column_name, column_type in migrations.items():

        if column_name not in columns:

            with db.engine.begin() as connection:
                connection.execute(text(
                    f"ALTER TABLE cases "
                    f"ADD COLUMN {column_name} {column_type}"
                ))

    with db.engine.begin() as connection:

        connection.execute(text("""
            UPDATE cases
            SET mismatch_type = CASE
                WHEN expected_lot != observed_lot
                     AND expected_shelf != observed_shelf
                    THEN 'both'
                WHEN expected_lot != observed_lot
                    THEN 'lot'
                WHEN expected_shelf != observed_shelf
                    THEN 'shelf'
                ELSE 'none'
            END
        """))

        connection.execute(text("""
            UPDATE cases
            SET priority = CASE
                WHEN expected_lot != observed_lot
                     AND expected_shelf != observed_shelf
                    THEN 8
                WHEN expected_lot != observed_lot
                    THEN 5
                WHEN expected_shelf != observed_shelf
                    THEN 3
                ELSE 0
            END
        """))

        connection.execute(text("""
    UPDATE cases
    SET status = CASE
        WHEN LOWER(status) IN ('open', 'in_progress', 'closed')
            THEN LOWER(status)
        WHEN LOWER(status) = 'in progress'
            THEN 'in_progress'
        WHEN LOWER(status) = 'resolved'
            THEN 'closed'
        ELSE 'open'
    END
"""))


with app.app_context():
    db.create_all()
    migrate_database()
    db.engine.dispose()


# ==================================================
# CORS AND ERROR HANDLING
# ==================================================

@app.after_request
def add_cors_headers(response):

    response.headers["Access-Control-Allow-Origin"] = "*"

    response.headers["Access-Control-Allow-Headers"] = (
        "Content-Type, Authorization"
    )

    response.headers["Access-Control-Allow-Methods"] = (
        "GET, POST, PUT, OPTIONS"
    )

    return response


@app.errorhandler(400)
def bad_request(error):
    return jsonify({"error": "Invalid request."}), 400


@app.errorhandler(404)
def not_found(error):
    return jsonify({"error": "Resource not found."}), 404


@app.errorhandler(413)
def request_too_large(error):
    return jsonify({
        "error": "Request body is too large."
    }), 413


@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()

    return jsonify({
        "error": "Internal server error."
    }), 500


# ==================================================
# HELPER FUNCTIONS
# ==================================================

def get_json_data():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return None

    return data


def clean_text(value):

    if not isinstance(value, str):
        return None

    value = value.strip()

    return value if value else None


def calculate_mismatch(
    expected_lot,
    observed_lot,
    expected_shelf,
    observed_shelf
):

    lot_mismatch = expected_lot != observed_lot
    shelf_mismatch = expected_shelf != observed_shelf

    if lot_mismatch and shelf_mismatch:
        return "both", 8

    if lot_mismatch:
        return "lot", 5

    if shelf_mismatch:
        return "shelf", 3

    return "none", 0


# ==================================================
# HOME AND HEALTH
# ==================================================

FRONTEND_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "frontend")
)


@app.route("/")
def home():

    return send_from_directory(FRONTEND_DIR, "index.html")


@app.route("/health", methods=["GET"])
def health():

    try:

        db.session.execute(text("SELECT 1"))

        return jsonify({
            "status": "ok"
        }), 200

    except SQLAlchemyError:

        db.session.rollback()

        return jsonify({
            "status": "error"
        }), 500


# ==================================================
# CASE MANAGEMENT
# ==================================================

@app.route("/api/cases", methods=["GET"])
def list_cases():

    status = request.args.get("status")

    query = Case.query

    if status:

        allowed_statuses = [
            "open",
            "in_progress",
            "closed"
        ]

        if status not in allowed_statuses:

            return jsonify({
                "error": "Invalid status filter."
            }), 400

        query = query.filter_by(status=status)

    cases = query.order_by(Case.id.desc()).all()

    return jsonify([
        case.to_dict()
        for case in cases
    ]), 200


@app.route("/api/cases/<int:case_id>", methods=["GET"])
def get_case(case_id):

    case = db.session.get(Case, case_id)

    if case is None:

        return jsonify({
            "error": "Case not found."
        }), 404

    return jsonify(case.to_dict()), 200


# ==================================================
# CREATE DISCREPANCY CASE
# ==================================================

@app.route("/api/cases", methods=["POST"])
def create_case():

    data = get_json_data()

    if data is None:

        return jsonify({
            "error": "A valid JSON object is required."
        }), 400

    inventory_id = data.get("inventoryId")
    inventory_record = None

    # Retrieve expected values directly from inventory.

    if inventory_id is not None:

        try:
            inventory_id = int(inventory_id)

        except (TypeError, ValueError):

            return jsonify({
                "error": "Invalid inventory item."
            }), 400

        inventory_record = db.session.get(
            Inventory,
            inventory_id
        )

        if inventory_record is None:

            return jsonify({
                "error": "Selected inventory item was not found."
            }), 404

        item_name = inventory_record.item_name
        expected_lot = inventory_record.lot
        expected_shelf = inventory_record.shelf

    else:

        # Support older frontend requests.

        item_name = (
            clean_text(data.get("itemName"))
            or clean_text(data.get("item_id"))
        )

        expected_lot = (
            clean_text(data.get("expectedLot"))
            or clean_text(data.get("expected_lot"))
        )

        expected_shelf = (
            clean_text(data.get("expectedShelf"))
            or clean_text(data.get("expected_shelf"))
        )

    observed_lot = (
        clean_text(data.get("observedLot"))
        or clean_text(data.get("observed_lot"))
    )

    observed_shelf = (
        clean_text(data.get("observedShelf"))
        or clean_text(data.get("observed_shelf"))
    )

    fields = {
        "itemName": item_name,
        "expectedLot": expected_lot,
        "observedLot": observed_lot,
        "expectedShelf": expected_shelf,
        "observedShelf": observed_shelf
    }

    missing = [
        name
        for name, value in fields.items()
        if value is None
    ]

    if missing:

        return jsonify({
            "error": "Missing or invalid fields: "
            + ", ".join(missing)
        }), 400

    mismatch_type, priority = calculate_mismatch(
        expected_lot,
        observed_lot,
        expected_shelf,
        observed_shelf
    )

    if mismatch_type == "none":

        return jsonify({
            "error": "No discrepancy found. Case not created."
        }), 400

    case = Case(
        inventory_id=(
            inventory_record.id
            if inventory_record else None
        ),
        item_id=item_name,
        expected_lot=expected_lot,
        observed_lot=observed_lot,
        expected_shelf=expected_shelf,
        observed_shelf=observed_shelf,
        description=clean_text(data.get("description")) or "",
        mismatch_type=mismatch_type,
        priority=priority,
        status="open"
    )

    try:

        db.session.add(case)
        db.session.commit()

        return jsonify(case.to_dict()), 201

    except SQLAlchemyError:

        db.session.rollback()

        return jsonify({
            "error": "Could not create case."
        }), 500


# ==================================================
# UPDATE CASE STATUS AND ASSIGNMENT
# ==================================================

@app.route("/api/cases/<int:case_id>", methods=["PUT"])
def update_case(case_id):

    case = db.session.get(Case, case_id)

    if case is None:

        return jsonify({
            "error": "Case not found."
        }), 404

    data = get_json_data()

    if data is None:

        return jsonify({
            "error": "A valid JSON object is required."
        }), 400

    if "status" in data:

        status = data["status"]

        allowed_statuses = [
            "open",
            "in_progress",
            "closed"
        ]

        if status not in allowed_statuses:

            return jsonify({
                "error": "Invalid case status."
            }), 400

        case.status = status

    if "assignedTo" in data:

        assigned_to = data["assignedTo"]

        if (
            assigned_to is not None
            and not clean_text(assigned_to)
        ):

            return jsonify({
                "error": "assignedTo must be a name or null."
            }), 400

        case.assigned_to = (
            clean_text(assigned_to)
            if assigned_to is not None
            else None
        )

    if (
        "status" not in data
        and "assignedTo" not in data
    ):

        return jsonify({
            "error": "Provide status or assignedTo."
        }), 400

    try:

        db.session.commit()

        return jsonify(case.to_dict()), 200

    except SQLAlchemyError:

        db.session.rollback()

        return jsonify({
            "error": "Could not update case."
        }), 500


# ==================================================
# INVESTIGATION NOTES
# ==================================================

@app.route(
    "/api/cases/<int:case_id>/notes",
    methods=["POST"]
)
def add_note(case_id):

    case = db.session.get(Case, case_id)

    if case is None:

        return jsonify({
            "error": "Case not found."
        }), 404

    data = get_json_data()

    if data is None:

        return jsonify({
            "error": "A valid JSON object is required."
        }), 400

    note_text = clean_text(data.get("text"))
    author = clean_text(data.get("by"))

    if not note_text or not author:

        return jsonify({
            "error": "Both text and by are required."
        }), 400

    note = CaseNote(
        case_id=case.id,
        text=note_text,
        author=author
    )

    try:

        db.session.add(note)
        db.session.commit()

        return jsonify(case.to_dict()), 201

    except SQLAlchemyError:

        db.session.rollback()

        return jsonify({
            "error": "Could not save note."
        }), 500


# ==================================================
# DASHBOARD SUMMARY
# ==================================================

@app.route("/api/summary", methods=["GET"])
def get_summary():

    cases = Case.query.all()

    by_status = {
        "open": 0,
        "in_progress": 0,
        "closed": 0
    }

    by_mismatch_type = {
        "lot": 0,
        "shelf": 0,
        "both": 0
    }

    shelf_counts = {}

    for case in cases:

        if case.status in by_status:
            by_status[case.status] += 1

        if case.mismatch_type in by_mismatch_type:
            by_mismatch_type[case.mismatch_type] += 1

        shelf = case.observed_shelf

        if shelf:

            shelf_counts[shelf] = (
                shelf_counts.get(shelf, 0) + 1
            )

    top_shelves = [
        {
            "shelf": shelf,
            "count": count
        }
        for shelf, count in sorted(
            shelf_counts.items(),
            key=lambda item: item[1],
            reverse=True
        )[:5]
    ]

    return jsonify({
        "totalCases": len(cases),
        "byStatus": by_status,
        "byMismatchType": by_mismatch_type,
        "topShelves": top_shelves
    }), 200


# ==================================================
# INVENTORY SEARCH
# ==================================================

@app.route("/api/inventory/search", methods=["GET"])
def search_inventory():

    search = (
        request.args.get("q") or ""
    ).strip()

    if len(search) < 2:
        return jsonify([]), 200

    pattern = f"%{search}%"

    try:

        records = (
            Inventory.query
            .filter(
                or_(
                    Inventory.sku.ilike(pattern),
                    Inventory.item_name.ilike(pattern),
                    Inventory.lot.ilike(pattern),
                    Inventory.shelf.ilike(pattern)
                )
            )
            .order_by(Inventory.item_name.asc())
            .limit(20)
            .all()
        )

        return jsonify([
            record.to_dict()
            for record in records
        ]), 200

    except SQLAlchemyError:

        db.session.rollback()

        return jsonify({
            "error": "Could not search inventory."
        }), 500


# ==================================================
# GET INVENTORY ITEM
# ==================================================

@app.route(
    "/api/inventory/<int:inventory_id>",
    methods=["GET"]
)
def get_inventory_item(inventory_id):

    item = db.session.get(
        Inventory,
        inventory_id
    )

    if item is None:

        return jsonify({
            "error": "Inventory item not found."
        }), 404

    return jsonify({
        "item": item.to_dict()
    }), 200


# ==================================================
# UPDATE INVENTORY ITEM
# ==================================================

@app.route(
    "/api/inventory/<int:inventory_id>",
    methods=["PUT"]
)
def update_inventory_item(inventory_id):

    item = db.session.get(
        Inventory,
        inventory_id
    )

    if item is None:

        return jsonify({
            "error": "Inventory item not found."
        }), 404

    data = get_json_data()

    if data is None:

        return jsonify({
            "error": "A valid JSON object is required."
        }), 400

    quantity = data.get("quantity")
    shelf = clean_text(data.get("shelf"))
    reorder_level = data.get("reorderLevel")

    if (
        isinstance(quantity, bool)
        or not isinstance(quantity, int)
        or quantity < 0
    ):

        return jsonify({
            "error": "Quantity must be a non-negative integer."
        }), 400

    if (
        isinstance(reorder_level, bool)
        or not isinstance(reorder_level, int)
        or reorder_level < 0
    ):

        return jsonify({
            "error": "Reorder level must be a non-negative integer."
        }), 400

    if shelf is None:

        return jsonify({
            "error": "A valid shelf is required."
        }), 400

    item.quantity = quantity
    item.shelf = shelf
    item.reorder_level = reorder_level

    try:

        db.session.commit()

        return jsonify({
            "item": item.to_dict()
        }), 200

    except SQLAlchemyError:

        db.session.rollback()

        return jsonify({
            "error": "Could not update inventory item."
        }), 500


# ==================================================
# INVENTORY LIST WITH PAGINATION
# ==================================================

@app.route("/api/inventory", methods=["GET"])
def list_inventory():

    try:

        page = max(
            request.args.get("page", 1, type=int),
            1
        )

        per_page = request.args.get(
            "per_page",
            50,
            type=int
        )

        per_page = min(
            max(per_page, 1),
            100
        )

        search = (
            request.args.get("search") or ""
        ).strip()

        category = (
            request.args.get("category") or ""
        ).strip()

        stock_status = (
            request.args.get("stock_status") or ""
        ).strip()

        query = Inventory.query

        if search:

            pattern = f"%{search}%"

            query = query.filter(
                or_(
                    Inventory.sku.ilike(pattern),
                    Inventory.item_name.ilike(pattern),
                    Inventory.lot.ilike(pattern),
                    Inventory.shelf.ilike(pattern)
                )
            )

        if category:

            query = query.filter(
                Inventory.category == category
            )

        if stock_status == "out_of_stock":

            query = query.filter(
                Inventory.quantity <= 0
            )

        elif stock_status == "low_stock":

            query = query.filter(
                Inventory.quantity > 0,
                Inventory.quantity <= Inventory.reorder_level
            )

        elif stock_status == "in_stock":

            query = query.filter(
                Inventory.quantity > Inventory.reorder_level
            )

        elif stock_status:

            return jsonify({
                "error": "Invalid stock status filter."
            }), 400

        total = query.count()

        total_pages = (
            total + per_page - 1
        ) // per_page

        if total_pages and page > total_pages:
            page = total_pages

        records = (
            query
            .order_by(Inventory.id.asc())
            .offset((page - 1) * per_page)
            .limit(per_page)
            .all()
        )

        categories = [
            value[0]
            for value in (
                db.session.query(Inventory.category)
                .distinct()
                .order_by(Inventory.category.asc())
                .all()
            )
            if value[0]
        ]

        return jsonify({
            "items": [
                record.to_dict()
                for record in records
            ],
            "total": total,
            "page": page,
            "perPage": per_page,
            "totalPages": total_pages,
            "categories": categories
        }), 200

    except SQLAlchemyError:

        db.session.rollback()

        return jsonify({
            "error": "Could not load inventory."
        }), 500


# ==================================================
# RUN APPLICATION
# ==================================================

if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=(
            os.environ.get(
                "FLASK_DEBUG",
                "false"
            ).lower() == "true"
        )
    )
