"""Pruebas de los controles de seguridad en una base explícitamente desechable."""
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from uuid import uuid4

from cryptography.fernet import Fernet
from flask import Flask

from app import create_app, db, verificacion
from app.config import parametros_db
from app.contrasenas import generar_hash

ORIGEN = "http://localhost:8080"
PASSWORD = "contraseña-ficticia-de-prueba"


@unittest.skipUnless(os.environ.get("MYSQL_DATABASE") == "endurecimiento_limpia", "Requiere MySQL desechable")
class EndurecimientoMySQLTest(unittest.TestCase):
    def setUp(self):
        temporal = TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        variables = {
            "CASO": "marketplace",
            "SECRET_KEY": "clave-de-prueba-endurecimiento-32-caracteres",
            "WORKER_TOKEN": "token-interno-de-prueba-endurecimiento",
            "MARKETPLACE_VERIFICATION_KEY": Fernet.generate_key().decode(),
            "APP_ALLOWED_ORIGINS": ORIGEN,
            "EXTERNAL_API_BASE_URL": "",
            "LOGIN_LIMIT_DB": str(Path(temporal.name) / "login.sqlite3"),
        }
        with patch.dict(os.environ, variables):
            self.app = create_app()
        self.app.config["TESTING"] = True
        self.base = Flask(__name__)
        self.base.config["DB"] = parametros_db()
        self.base.teardown_appcontext(db.cerrar)
        self.correo = self._correo()
        self.cuenta = self._cuenta(self.correo, generar_hash(PASSWORD))

    @staticmethod
    def _correo():
        return uuid4().hex + "@prueba.test"

    def _cuenta(self, correo, hash_password="ficticio", estado="activo", nombre="Prueba"):
        with self.base.app_context():
            cuenta_id = db.ejecutar(
                """INSERT INTO cuentas (nombre,email,password_hash,rol,estado)
                   VALUES (%s,%s,%s,'empresa',%s)""",
                (nombre, correo, hash_password, estado),
            )
            db.confirmar()
        return cuenta_id

    def _post(self, cliente, ruta, datos):
        return cliente.post(ruta, headers={"Origin": ORIGEN}, json=datos)

    def _sesion(self):
        cliente = self.app.test_client()
        respuesta = self._post(cliente, "/api/auth/ingresar", {"email": self.correo, "password": PASSWORD})
        self.assertEqual(respuesta.status_code, 200)
        return cliente

    def _registrar(self, password=PASSWORD):
        return self._post(self.app.test_client(), "/api/auth/registro", {
            "nombre": "Alta de prueba", "email": self._correo(), "password": password, "rol": "empresa",
        })

    def test_api_externa_ignora_la_direccion_del_cliente(self):
        respuesta_simulada = Mock(status_code=200, text="{}")
        with patch("requests.get", return_value=respuesta_simulada) as consulta:
            respuesta = self._sesion().get("/api/ejemplo/api-externa?url=http://interno.invalid/secreto")
        self.assertEqual(respuesta.status_code, 200)
        consulta.assert_called_once()
        self.assertEqual(consulta.call_args.args[0], "http://mock-api:9000/openrouter/api/v1/models")

    def test_registro_corto_y_limite_independiente_del_ingreso(self):
        with patch("app.correo.enviar"):
            self.assertEqual(self._registrar("123456789").status_code, 400)
            codigos = [self._registrar().status_code for _ in range(11)]
        self.assertEqual(codigos, [201] * 10 + [429])
        self._sesion()

    def test_la_cookie_no_sirve_despues_de_salir(self):
        cliente = self._sesion()
        copia = cliente.get_cookie("sesion").value
        otra = self._sesion()
        self.assertEqual(self._post(cliente, "/api/auth/salir", {}).status_code, 200)
        reutilizada = self.app.test_client()
        reutilizada.set_cookie("sesion", copia)
        self.assertEqual(reutilizada.get("/api/auth/yo").status_code, 401)
        self.assertEqual(otra.get("/api/auth/yo").status_code, 200)

    def test_correo_inexistente_verifica_un_hash(self):
        cliente = self.app.test_client()
        with patch("app.rutas_auth.verificar_contrasena") as verificar:
            respuesta = self._post(
                cliente, "/api/auth/ingresar", {"email": self._correo(), "password": PASSWORD})
        self.assertEqual(respuesta.status_code, 401)
        verificar.assert_called_once()

    def test_directorio_exige_sesion_sin_comodines_y_con_limite(self):
        marca = uuid4().hex
        for numero in range(55):
            self._cuenta(self._correo(), nombre=f"{marca} {numero:02}")
        self.assertEqual(self.app.test_client().get("/api/directorio").status_code, 401)
        cliente = self._sesion()
        self.assertEqual(len(cliente.get(f"/api/directorio?q={marca}").json["resultados"]), 50)
        for comodin in ("%", "_"):
            consulta = cliente.get("/api/directorio", query_string={"q": marca[:5] + comodin + marca[6:]})
            self.assertEqual(consulta.json["resultados"], [], comodin)

    def test_tope_de_abonos_por_referidor(self):
        with self.base.app_context():
            db.ejecutar("INSERT INTO codigos_referido VALUES (%s,%s)", (self.cuenta, uuid4().hex[:22]))
            db.confirmar()
        referidos = []
        for _ in range(verificacion.MAX_ABONOS_REFERIDO + 1):
            referido = self._cuenta(self._correo(), estado="pendiente")
            with self.base.app_context():
                db.ejecutar("INSERT INTO vinculaciones_referido VALUES (%s,%s)", (referido, self.cuenta))
                db.confirmar()
            referidos.append(referido)
        with self.app.app_context():
            for referido in referidos:
                self.assertEqual(verificacion.aprobar(referido), "aprobada")
        with self.app.app_context():
            total = db.consultar(
                """SELECT COUNT(*) AS total FROM abonos_referido a
                   JOIN vinculaciones_referido v ON v.cuenta_id = a.cuenta_id WHERE v.referidor_id = %s""",
                (self.cuenta,), uno=True,
            )["total"]
        self.assertEqual(total, verificacion.MAX_ABONOS_REFERIDO)


if __name__ == "__main__":
    unittest.main()
