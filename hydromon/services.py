"""Application service layer.

Bridges inbound payloads, the decision engine and the database. Heavy imports
(pandas / decision engine) are deferred to call time so the package can be
imported by lightweight tooling.
"""
import json

from flask import current_app

from .db_models import Reading
from .extensions import db
from .schemas import normalize_payload


def process_payload(data):
    """Normalise a payload, run the hybrid decision and attach sensor data."""
    import pandas as pd  # local import: keeps pandas out of the import path

    from .decision import final_hybrid_decision

    payload = normalize_payload(data)

    row = pd.Series({
        # The temperature column name is model-dependent; the decision engine
        # reads it from the ML bundle, so we set both the generic key and the
        # model's expected key via the bundle's temp_col.
        "Humidity (%)": payload["humidity"],
        "TDS Value (ppm)": payload["tds"],
        "pH Level": payload["ph"],
        "Growth Days": payload["growth_days"],
        "Water Level (%)": payload["water_level"],
    })

    from .ml import get_bundle

    row[get_bundle().temp_col] = payload["temperature"]

    result = final_hybrid_decision(row)
    result["sensor_data"] = payload

    # Champs attendus par le firmware ESP32 (parseAutomation() / "dap").
    # Sans ca le firmware garde son etat local par defaut : ca ne bloque
    # pas l'envoi des donnees mais casse le retour de commande LED.
    result["automation"] = {"led_command": "AUTO"}
    result["dap"] = payload["growth_days"]

    return result


def save_reading(result):
    """Persist a decision ``result`` dict as a :class:`Reading` row."""
    payload = result["sensor_data"]

    reading = Reading(
        temperature=payload["temperature"],
        humidity=payload["humidity"],
        tds=payload["tds"],
        ph=payload["ph"],
        growth_days=payload["growth_days"],
        water_level=payload["water_level"],
        final_decision=result["final_decision"],
        actuator_command=result["actuator_command"],
        anomaly=result.get("anomaly"),
        anomaly_score=result.get("anomaly_score"),
        severity=result.get("severity"),
        result_json=json.dumps(result),
    )

    db.session.add(reading)
    db.session.commit()

    return reading


def get_history():
    """Return the most recent decision results in chronological order.

    Mirrors the previous in-memory deque (max length ``MAX_HISTORY``, oldest
    first).
    """
    limit = current_app.config["MAX_HISTORY"]

    rows = (
        Reading.query
        .order_by(Reading.id.desc())
        .limit(limit)
        .all()
    )

    return [json.loads(row.result_json) for row in reversed(rows)]


def get_latest():
    """Return the most recent decision result, or ``None`` if there are none."""
    row = Reading.query.order_by(Reading.id.desc()).first()

    if row is None:
        return None

    return json.loads(row.result_json)
