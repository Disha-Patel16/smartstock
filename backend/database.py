
from datetime import datetime, timezone
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def utc_now():
    return datetime.now(timezone.utc)


class Case(db.Model):
    __tablename__ = "cases"

    id = db.Column(db.Integer, primary_key=True)

    inventory_id = db.Column(
        db.Integer,
        db.ForeignKey("inventory.id"),
        nullable=True,
        index=True
    )

    item_id = db.Column(db.String(100), nullable=False)
    expected_lot = db.Column(db.String(50), nullable=False)
    observed_lot = db.Column(db.String(50), nullable=False)
    expected_shelf = db.Column(db.String(50), nullable=False)
    observed_shelf = db.Column(db.String(50), nullable=False)

    description = db.Column(db.Text, default="")

    mismatch_type = db.Column(
        db.String(20),
        nullable=False,
        default="none"
    )

    priority = db.Column(
        db.Integer,
        nullable=False,
        default=0
    )

    status = db.Column(
        db.String(20),
        nullable=False,
        default="open"
    )

    assigned_to = db.Column(
        db.String(100),
        nullable=True
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=utc_now,
        nullable=False
    )

    inventory = db.relationship(
        "Inventory",
        backref=db.backref("cases", lazy=True)
    )

    notes = db.relationship(
        "CaseNote",
        backref="case",
        lazy=True,
        cascade="all, delete-orphan",
        order_by="CaseNote.created_at"
    )

    def to_dict(self):
        return {
            "id": self.id,
            "inventoryId": self.inventory_id,
            "sku": self.inventory.sku if self.inventory else None,
            "itemName": self.item_id,
            "expectedLot": self.expected_lot,
            "observedLot": self.observed_lot,
            "expectedShelf": self.expected_shelf,
            "observedShelf": self.observed_shelf,
            "mismatchType": self.mismatch_type,
            "priority": int(self.priority or 0),
            "status": self.status,
            "assignedTo": self.assigned_to,
            "createdAt": (
                self.created_at.isoformat()
                if self.created_at else None
            ),
            "notes": [
                note.to_dict()
                for note in self.notes
            ]
        }


class CaseNote(db.Model):
    __tablename__ = "case_notes"

    id = db.Column(db.Integer, primary_key=True)

    case_id = db.Column(
        db.Integer,
        db.ForeignKey("cases.id"),
        nullable=False
    )

    text = db.Column(db.Text, nullable=False)
    author = db.Column(db.String(100), nullable=False)

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=utc_now,
        nullable=False
    )

    def to_dict(self):
        return {
            "id": self.id,
            "text": self.text,
            "by": self.author,
            "date": (
                self.created_at.isoformat()
                if self.created_at else None
            )
        }


class Inventory(db.Model):
    __tablename__ = "inventory"

    id = db.Column(db.Integer, primary_key=True)

    sku = db.Column(
        db.String(50),
        nullable=False,
        unique=True,
        index=True
    )

    item_name = db.Column(
        db.String(150),
        nullable=False,
        index=True
    )

    category = db.Column(
        db.String(100),
        nullable=False,
        default="General",
        index=True
    )

    lot = db.Column(
        db.String(50),
        nullable=False,
        index=True
    )

    shelf = db.Column(
        db.String(50),
        nullable=False,
        index=True
    )

    quantity = db.Column(
        db.Integer,
        nullable=False,
        default=0
    )

    unit = db.Column(
        db.String(30),
        nullable=False,
        default="pieces"
    )

    reorder_level = db.Column(
        db.Integer,
        nullable=False,
        default=20
    )

    def to_dict(self):
        if self.quantity <= 0:
            stock_status = "out_of_stock"
        elif self.quantity <= self.reorder_level:
            stock_status = "low_stock"
        else:
            stock_status = "in_stock"

        return {
            "id": self.id,
            "sku": self.sku,
            "itemName": self.item_name,
            "category": self.category,
            "lot": self.lot,
            "shelf": self.shelf,
            "quantity": self.quantity,
            "unit": self.unit,
            "reorderLevel": self.reorder_level,
            "stockStatus": stock_status
        }
