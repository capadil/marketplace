"""API web privada para transferir crédito entre cuentas."""
from flask import Blueprint, abort, current_app, jsonify, request

from . import transferencias
from .db import revertir
from .seguridad import rol_requerido, usuario_actual

bp = Blueprint("transferencias", __name__, url_prefix="/api/web/transferencias")


@bp.before_request
def solo_marketplace():
    if current_app.config["CASO"]["clave"] != "marketplace":
        abort(404)


@bp.after_request
def impedir_cache(respuesta):
    respuesta.headers["Cache-Control"] = "no-store"
    return respuesta


def _cuenta_web():
    cuenta_id = usuario_actual()["id"]
    # La autenticación por sesión hizo una lectura previa a la transacción de saldo.
    revertir()
    return cuenta_id


def _publicar(fila, cuenta_id):
    enviada = fila["origen_id"] == cuenta_id
    contraparte = "destino" if enviada else "origen"
    return {
        "id": str(fila["id"]),
        "sentido": "enviada" if enviada else "recibida",
        "contraparte_nombre": fila[f"{contraparte}_nombre"],
        "contraparte_email": fila[f"{contraparte}_email"],
        "monto_centavos": str(fila["monto_centavos"]),
        "concepto": fila["concepto"],
        "creada_en": fila["creada_en"].isoformat() + "Z",
    }


@bp.get("")
@rol_requerido("desarrollador", "empresa")
def listar_web():
    cuenta_id = _cuenta_web()
    saldo, filas = transferencias.listar(cuenta_id)
    return jsonify(
        saldo_disponible_centavos=str(saldo),
        transferencias=[_publicar(fila, cuenta_id) for fila in filas],
    )


@bp.post("")
@rol_requerido("desarrollador", "empresa")
def crear_web():
    fila, nueva = transferencias.transferir(
        _cuenta_web(), request.headers.get("Idempotency-Key", ""), request.get_json(silent=True),
    )
    return jsonify(
        id=str(fila["id"]),
        monto_centavos=str(fila["monto_centavos"]),
        concepto=fila["concepto"],
        creada_en=fila["creada_en"].isoformat() + "Z",
    ), 201 if nueva else 200
