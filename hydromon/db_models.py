"""Database models."""
from datetime import datetime

from .extensions import db


class Reading(db.Model):
    """A single sensor reading and the decision produced for it.

    The full decision dict returned to clients is preserved verbatim in
    ``result_json`` so the API responses are identical to the previous
    in-memory implementation; the flattened columns exist for querying,
    indexing and reporting.
    """

    __tablename__ = "readings"

    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(
        db.DateTime, default=datetime.utcnow, nullable=False, index=True
    )

    # --- Sensor inputs ---
    temperature = db.Column(db.Float, nullable=False)
    humidity = db.Column(db.Float, nullable=False)
    tds = db.Column(db.Float, nullable=False)
    ph = db.Column(db.Float, nullable=False)
    growth_days = db.Column(db.Integer, nullable=False)
    water_level = db.Column(db.Float, nullable=True)

    # --- Decision summary (denormalised for querying) ---
    final_decision = db.Column(db.String(64), nullable=False)
    actuator_command = db.Column(db.String(64), nullable=False)
    anomaly = db.Column(db.String(64), nullable=True)
    anomaly_score = db.Column(db.Float, nullable=True)
    severity = db.Column(db.String(32), nullable=True)

    # --- Full decision payload (verbatim API response) ---
    result_json = db.Column(db.Text, nullable=False)

    def __repr__(self) -> str:  # pragma: no cover - debugging helper
        return f"<Reading {self.id} {self.final_decision} @ {self.created_at}>"
