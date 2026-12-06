from datetime import datetime, timezone
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class Case(db.Model):
    __tablename__ = "cases"

    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.String(50), nullable=False)
    expected_lot = db.Column(db.String(50), nullable=False)
    observed_lot = db.Column(db.String(50), nullable=False)
    expected_shelf = db.Column(db.String(50), nullable=False)
    observed_shelf = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text)
    status = db.Column(db.String(20), default="Open")
    priority = db.Column(db.String(20), default="Medium")
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            "id": self.id,
            "item_id": self.item_id,
            "expected_lot": self.expected_lot,
            "observed_lot": self.observed_lot,
            "expected_shelf": self.expected_shelf,
            "observed_shelf": self.observed_shelf,
            "description": self.description,
            "status": self.status,
            "priority": self.priority,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }