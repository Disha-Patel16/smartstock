import os
from flask import Flask, jsonify, request
from database import db, Case

app = Flask(__name__)

app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
    "DATABASE_URL", "sqlite:///smartstock.db"
)
db.init_app(app)

with app.app_context():
    db.create_all()


@app.after_request
def allow_frontend(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, OPTIONS"
    return response


@app.route("/")
def home():
    return "SmartStock backend is running!"


@app.route("/api/hello")
def hello():
    return jsonify({"message": "Hello from the SmartStock backend!"})


@app.route("/api/stats", methods=["GET"])
def get_stats():
    total = Case.query.count()
    open_cases = Case.query.filter_by(status="Open").count()
    high_priority = Case.query.filter_by(priority="High").count()
    resolved = Case.query.filter_by(status="Resolved").count()
    return jsonify({
        "total": total,
        "open": open_cases,
        "high_priority": high_priority,
        "resolved": resolved,
    })


@app.route("/api/cases", methods=["GET"])
def list_cases():
    cases = Case.query.order_by(Case.id.desc()).all()
    return jsonify([c.to_dict() for c in cases])


@app.route("/api/cases", methods=["POST"])
def create_case():
    data = request.get_json()

    lot_mismatch = data["expected_lot"] != data["observed_lot"]
    shelf_mismatch = data["expected_shelf"] != data["observed_shelf"]

    if not lot_mismatch and not shelf_mismatch:
        return jsonify({"message": "No discrepancy found. Case not created."}), 200

    if lot_mismatch and shelf_mismatch:
        priority = "High"
    else:
        priority = "Medium"

    new_case = Case(
        item_id=data["item_id"],
        expected_lot=data["expected_lot"],
        observed_lot=data["observed_lot"],
        expected_shelf=data["expected_shelf"],
        observed_shelf=data["observed_shelf"],
        description=data.get("description", ""),
        priority=priority,
    )
    db.session.add(new_case)
    db.session.commit()

    return jsonify({"message": "Discrepancy case created.", "priority": priority}), 201

@app.route("/api/cases/<int:case_id>/status", methods=["PUT", "OPTIONS"])
def update_status(case_id):
    if request.method == "OPTIONS":
        return "", 204

    data = request.get_json()
    new_status = data.get("status")

    if new_status not in ["Open", "In Progress", "Resolved"]:
        return jsonify({"message": "Invalid status."}), 400

    case = db.session.get(Case, case_id)
    if case is None:
        return jsonify({"message": "Case not found."}), 404

    case.status = new_status
    db.session.commit()
    return jsonify({"message": "Status updated.", "status": new_status})

if __name__ == "__main__":
    app.run(debug=True)