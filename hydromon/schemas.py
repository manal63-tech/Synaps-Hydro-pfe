"""Inbound payload normalisation.

Accepts the various field aliases the sensor clients may send and produces a
canonical, validated payload dict.
"""


def normalize_payload(data):
    required_any = {
        "temperature": ["temperature", "temp", "airTemp"],
        "humidity": ["humidity", "hum", "airHumidity"],
        "tds": ["tds", "TDS"],
        "ph": ["ph", "pH"]
    }

    normalized = {}
    missing = []

    for canonical, aliases in required_any.items():
        found = next((alias for alias in aliases if alias in data), None)

        if found is None:
            missing.append(canonical)
        else:
            normalized[canonical] = data[found]

    if missing:
        raise ValueError(f"Champs manquants: {', '.join(missing)}")

    growth_days = data.get("growth_days", data.get("Growth Days", 14))
    water_level = data.get("water_level", data.get("waterLevel", None))

    # Champs optionnels envoyes par l'ESP32, non utilises par le modele mais
    # utiles a afficher sur le dashboard (ignores silencieusement si absents).
    extra = {
        "temperature_outside": data.get("temperature_outside"),
        "humidity_outside": data.get("humidity_outside"),
        "water_temperature": data.get("water_temperature"),
        "actuator_status": data.get("actuator_status"),
    }

    return {
        "temperature": float(normalized["temperature"]),
        "humidity": float(normalized["humidity"]),
        "tds": float(normalized["tds"]),
        "ph": float(normalized["ph"]),
        "growth_days": int(growth_days),
        "water_level": None if water_level is None else float(water_level),
        **extra,
    }
