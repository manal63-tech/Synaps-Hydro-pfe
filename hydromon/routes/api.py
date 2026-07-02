"""JSON API routes."""
from flask import Blueprint, current_app, jsonify, request

from ..extensions import db
from ..services import get_history, get_latest, process_payload, save_reading

api_bp = Blueprint("api", __name__)


@api_bp.route("/predict", methods=["POST"])
def predict():
    data = request.get_json(silent=True)
    remote_ip = request.headers.get("X-Forwarded-For", request.remote_addr)

    if data is None:
        current_app.logger.warning("POST /predict sans JSON valide depuis %s", remote_ip)
        return jsonify({
            "error": "JSON invalide ou manquant."
        }), 400

    current_app.logger.info("POST /predict depuis %s -> %s", remote_ip, data)

    try:
        result = process_payload(data)
    except Exception as exc:
        current_app.logger.exception("Erreur de traitement du payload depuis %s", remote_ip)
        return jsonify({
            "error": str(exc)
        }), 400

    try:
        save_reading(result)
    except Exception:
        db.session.rollback()
        # On ne bloque jamais la reponse a l'ESP32 / au dashboard a cause
        # d'un probleme d'ecriture en base : la decision est quand meme
        # renvoyee, seul l'historique persistant est affecte. L'erreur est
        # loggee pour diagnostic.
        current_app.logger.exception(
            "Echec de l'enregistrement en base pour la lecture depuis %s", remote_ip
        )

    current_app.logger.info(
        "Decision=%s commande=%s",
        result["final_decision"],
        result["actuator_command"],
    )

    return jsonify(result)


@api_bp.route("/api/sensor-data", methods=["POST"])
def sensor_data():
    return predict()


@api_bp.route("/api/latest", methods=["GET"])
def api_latest():
    latest_result = get_latest()

    if latest_result is None:
        return jsonify({
            "status": "waiting",
            "message": "Aucune donnee recue pour le moment."
        })

    return jsonify(latest_result)


@api_bp.route("/api/history", methods=["GET"])
def api_history():
    return jsonify(get_history())


@api_bp.route("/api/health", methods=["GET"])
def api_health():
    return jsonify({
        "status": "running",
        "message": "Flask API is working"
    })


@api_bp.route("/api/status", methods=["GET"])
def api_status():
    """Diagnostic rapide : ouvrir cette URL dans le navigateur pour verifier
    que la base de donnees est bien accessible et contient des lectures,
    sans avoir a fouiller les logs Render."""
    from ..db_models import Reading

    try:
        count = Reading.query.count()
        db_ok = True
        db_error = None
    except Exception as exc:
        count = None
        db_ok = False
        db_error = str(exc)

    return jsonify({
        "database_reachable": db_ok,
        "database_error": db_error,
        "readings_count": count,
        "has_latest_result": get_latest() is not None,
    })
