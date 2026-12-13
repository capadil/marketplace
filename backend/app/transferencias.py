"""Transferencias de crédito entre cuentas: validación, bloqueo y registro atómico."""
import json
from hashlib import sha256

import mysql.connector
from flask import abort, current_app
from mysql.connector import errorcode

from . import ejecuciones
from .db import confirmar, consultar, ejecutar, revertir
from .validacion_cuentas import correo_valido

ROLES = ("desarrollador", "empresa")
INTENTOS = 3
LIMITE_HISTORIAL = 50
MAX_CONCEPTO = 140


def validar_envio(clave, datos):
    """Normaliza la solicitud y calcula la huella que acompaña a la clave de idempotencia."""
    if not ejecuciones.clave_valida(clave):
        abort(400, description="Idempotency-Key debe tener entre 1 y 128 caracteres ASCII visibles.")
    obligatorios = {"destinatario", "monto_centavos"}
    if not isinstance(datos, dict) or not obligatorios <= set(datos) <= obligatorios | {"concepto"}:
        abort(400, description="Indica el destinatario y el monto.")

    correo = datos["destinatario"]
    correo = correo.strip().lower() if isinstance(correo, str) else ""
    if not correo_valido(correo):
        abort(400, description="El correo del destinatario no es válido.")

    monto = datos["monto_centavos"]
    if (not isinstance(monto, str) or not 1 <= len(monto) <= 20 or not monto.isascii()
            or not monto.isdigit() or not 0 < int(monto) <= ejecuciones.MAX_ID):
        abort(400, description="El monto debe ser mayor que cero.")

    concepto = datos.get("concepto", "")
    if not isinstance(concepto, str) or len(concepto.strip()) > MAX_CONCEPTO:
        abort(400, description=f"El concepto admite hasta {MAX_CONCEPTO} caracteres.")
    concepto = concepto.strip() or None
    try:
        contenido = json.dumps([correo, int(monto), concepto], ensure_ascii=False).encode("utf-8")
    except UnicodeEncodeError:
        abort(400, description="El concepto no es texto Unicode válido.")
    return correo, int(monto), concepto, sha256(contenido).digest()


def _admitida(cuenta):
    return cuenta is not None and cuenta["estado"] == "activo" and cuenta["rol"] in ROLES


def _leer(origen_id, clave):
    return consultar(
        """SELECT id, monto_centavos, concepto, huella_solicitud, creada_en
           FROM transferencias_credito WHERE origen_id = %s AND clave_idempotencia = %s""",
        (origen_id, clave), uno=True,
    )


def _registrar(origen_id, clave, correo, monto, concepto, huella):
    destino = consultar("SELECT id FROM cuentas WHERE email = %s", (correo,), uno=True)
    destino_id = destino["id"] if destino else None
    # La búsqueda fija una instantánea REPEATABLE READ: se cierra antes de bloquear.
    revertir()

    # Orden ascendente de id para que dos transferencias cruzadas no se bloqueen entre sí.
    cuentas = {}
    for cuenta_id in sorted({origen_id, destino_id} - {None}):
        cuentas[cuenta_id] = consultar(
            "SELECT id, estado, rol FROM cuentas WHERE id = %s FOR UPDATE", (cuenta_id,), uno=True,
        )
    if not _admitida(cuentas[origen_id]):
        abort(401, description="La cuenta ya no está activa.")

    existente = _leer(origen_id, clave)
    if existente is not None:
        if existente["huella_solicitud"] != huella:
            abort(409, description="La clave de idempotencia ya se usó con otros datos.")
        confirmar()
        return existente, False

    if destino_id == origen_id:
        abort(400, description="No puedes transferirte crédito a ti mismo.")
    if not _admitida(cuentas.get(destino_id)):
        abort(404, description="Destinatario no disponible.")
    # Con la cuenta bloqueada, ninguna ejecución ni transferencia puede gastar este saldo.
    if monto > ejecuciones.saldo_disponible(origen_id):
        raise ejecuciones.SaldoInsuficiente()
    ejecutar(
        """INSERT INTO transferencias_credito
               (origen_id, destino_id, monto_centavos, concepto, clave_idempotencia,
                huella_solicitud, creada_en)
           VALUES (%s,%s,%s,%s,%s,%s,UTC_TIMESTAMP(6))""",
        (origen_id, destino_id, monto, concepto, clave, huella),
    )
    fila = _leer(origen_id, clave)
    confirmar()
    return fila, True


def transferir(origen_id, clave, datos):
    """Devuelve la transferencia y si se registró en esta solicitud."""
    correo, monto, concepto, huella = validar_envio(clave, datos)
    for intento in range(1, INTENTOS + 1):
        try:
            return _registrar(origen_id, clave.encode("ascii"), correo, monto, concepto, huella)
        except mysql.connector.Error as error:
            revertir()
            # El despachador bloquea cuentas en otro orden; ante un interbloqueo se repite todo.
            if error.errno != errorcode.ER_LOCK_DEADLOCK:
                raise
            current_app.logger.warning("Interbloqueo al transferir (intento %s).", intento)
        except Exception:
            revertir()
            raise
    abort(503, description="No se pudo completar la transferencia. Intenta de nuevo.")


def listar(cuenta_id):
    """Saldo y últimas transferencias propias, leídos desde la misma instantánea."""
    try:
        saldo = ejecuciones.saldo_disponible(cuenta_id)
        filas = consultar(
            """SELECT t.id, t.origen_id, t.monto_centavos, t.concepto, t.creada_en,
                      o.nombre AS origen_nombre, o.email AS origen_email,
                      d.nombre AS destino_nombre, d.email AS destino_email
               FROM transferencias_credito t
               JOIN cuentas o ON o.id = t.origen_id
               JOIN cuentas d ON d.id = t.destino_id
               WHERE t.origen_id = %s OR t.destino_id = %s
               ORDER BY t.id DESC LIMIT %s""",
            (cuenta_id, cuenta_id, LIMITE_HISTORIAL),
        )
        confirmar()
        return saldo, filas
    except Exception:
        revertir()
        raise
