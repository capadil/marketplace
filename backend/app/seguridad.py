"""Utilidades de autenticación y autorización."""
from functools import wraps

from flask import abort, current_app, g, session

from . import limite_login
from .db import consultar


def perfil_publico(cuenta):
    return {campo: cuenta[campo] for campo in ("id", "nombre", "email", "rol")}


def consultar_cuenta_activa(id_cuenta):
    return consultar(
        "SELECT id, nombre, email, rol FROM cuentas WHERE id = %s AND estado = %s",
        (id_cuenta, "activo"),
        uno=True,
    )


def _sesion_revocada():
    identificador = session.get("id_sesion")
    return bool(identificador) and limite_login.esta_revocada(
        current_app.config["LOGIN_LIMIT_DB"], identificador
    )


def revocar_sesion():
    """Anota la sesión actual para que una copia de la cookie deje de servir."""
    identificador = session.get("id_sesion")
    if identificador:
        duracion = current_app.config["PERMANENT_SESSION_LIFETIME"].total_seconds()
        limite_login.revocar(current_app.config["LOGIN_LIMIT_DB"], identificador, duracion)


def usuario_actual():
    if "usuario_actual" not in g:
        id_cuenta = session.get("id_cuenta")
        g.usuario_actual = (
            consultar_cuenta_activa(id_cuenta)
            if type(id_cuenta) is int and id_cuenta > 0 and not _sesion_revocada()
            else None
        )
    return g.usuario_actual


def login_requerido(vista):
    @wraps(vista)
    def envoltura(*args, **kwargs):
        if usuario_actual() is None:
            abort(401)
        return vista(*args, **kwargs)

    return envoltura


def rol_requerido(*roles):
    """Uso: @rol_requerido("admin") debajo de la definición de la ruta."""

    def decorador(vista):
        @wraps(vista)
        def envoltura(*args, **kwargs):
            usuario = usuario_actual()
            if usuario is None:
                abort(401)
            if usuario["rol"] not in roles:
                abort(403)
            return vista(*args, **kwargs)

        return envoltura

    return decorador
