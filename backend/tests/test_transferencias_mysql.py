"""Pruebas de transferencias de crédito en una base explícitamente desechable."""
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

import mysql.connector
from flask import Flask
from mysql.connector import errorcode

from app import create_app, db, ejecuciones, transferencias
from app.config import parametros_db

ORIGEN = "http://localhost:8080"


@unittest.skipUnless(os.environ.get("MYSQL_DATABASE") == "transferencias_limpia", "Requiere MySQL desechable")
class TransferenciasMySQLTest(unittest.TestCase):
    def setUp(self):
        self.base = Flask(__name__)
        self.base.config["DB"] = parametros_db()
        self.base.teardown_appcontext(db.cerrar)
        variables = {
            "CASO": "marketplace",
            "SECRET_KEY": "clave-de-prueba-transferencias-32-caracteres",
            "APP_ALLOWED_ORIGINS": ORIGEN,
            "MARKETPLACE_VERIFICATION_KEY": "",
            "EXTERNAL_API_BASE_URL": "",
            "LOGIN_LIMIT_DB": f"/tmp/marketplace-login-{uuid4().hex}.sqlite3",
        }
        with patch.dict(os.environ, variables):
            self.app = create_app()
        self.app.config["TESTING"] = True
        with self.base.app_context():
            self.ana, self.correo_ana = self._cuenta("empresa")
            self.beto, self.correo_beto = self._cuenta()
            self._abonar(self.ana)
            db.confirmar()

    @staticmethod
    def _cuenta(rol="desarrollador", estado="activo"):
        correo = uuid4().hex + "@prueba.test"
        cuenta_id = db.ejecutar(
            """INSERT INTO cuentas (nombre,email,password_hash,rol,estado)
               VALUES ('Prueba',%s,'ficticio',%s,%s)""",
            (correo, rol, estado),
        )
        return cuenta_id, correo

    def _abonar(self, cuenta_id):
        """Suma el abono de referido de USD 5,00, único importe que admite la tabla."""
        referido, _ = self._cuenta()
        db.ejecutar(
            "INSERT INTO codigos_referido VALUES (%s,%s) ON DUPLICATE KEY UPDATE codigo = codigo",
            (cuenta_id, uuid4().hex),
        )
        db.ejecutar("INSERT INTO vinculaciones_referido VALUES (%s,%s)", (referido, cuenta_id))
        db.ejecutar("INSERT INTO verificaciones_cuenta VALUES (%s,'robot',NULL,UTC_TIMESTAMP(6))", (referido,))
        db.ejecutar("INSERT INTO abonos_referido VALUES (%s,500,UTC_TIMESTAMP(6))", (referido,))

    def _cliente(self, cuenta_id=None):
        cliente = self.app.test_client()
        if cuenta_id is not None:
            with cliente.session_transaction() as sesion:
                sesion["id_cuenta"] = cuenta_id
        return cliente

    def _enviar(self, cliente, correo, monto, *, clave=None, **extra):
        return cliente.post(
            "/api/web/transferencias",
            headers={"Origin": ORIGEN, "Idempotency-Key": clave or uuid4().hex},
            json={"destinatario": correo, "monto_centavos": str(monto), **extra},
        )

    def _saldo(self, cuenta_id):
        with self.base.app_context():
            return ejecuciones.saldo_disponible(cuenta_id)

    def _total(self):
        with self.base.app_context():
            return db.consultar(
                "SELECT COUNT(*) AS total FROM transferencias_credito WHERE origen_id IN (%s,%s)",
                (self.ana, self.beto), uno=True,
            )["total"]

    def _agente(self, propietario_id, precio):
        with self.base.app_context():
            agente_id = db.ejecutar(
                """INSERT INTO agentes (propietario_id,nombre,descripcion,precio_centavos,categoria,
                                       endpoint_prueba,modelo,estado)
                   VALUES (%s,'Agente','Prueba',%s,'texto','https://example.test',
                           'simulado/eco-1','aprobado')""",
                (propietario_id, precio),
            )
            db.confirmar()
        return agente_id

    def test_transferencia_actualiza_saldos_e_historial_propio(self):
        cliente = self._cliente(self.ana)
        creada = self._enviar(cliente, f"  {self.correo_beto.upper()} ", 200, concepto="  Apoyo  ")
        self.assertEqual(creada.status_code, 201)
        self.assertEqual((self._saldo(self.ana), self._saldo(self.beto)), (300, 200))

        enviada = cliente.get("/api/web/transferencias").json
        self.assertEqual(enviada["saldo_disponible_centavos"], "300")
        fila = enviada["transferencias"][0]
        self.assertEqual(
            (fila["sentido"], fila["contraparte_email"], fila["monto_centavos"], fila["concepto"]),
            ("enviada", self.correo_beto, "200", "Apoyo"),
        )
        recibida = self._cliente(self.beto).get("/api/web/transferencias").json["transferencias"][0]
        self.assertEqual((recibida["sentido"], recibida["contraparte_email"]), ("recibida", self.correo_ana))

        with self.base.app_context():
            tercero, _ = self._cuenta()
            db.confirmar()
        ajeno = self._cliente(tercero).get("/api/web/transferencias").json
        self.assertEqual((ajeno["saldo_disponible_centavos"], ajeno["transferencias"]), ("0", []))

    def test_saldo_insuficiente_considera_reservas_pendientes(self):
        cliente = self._cliente(self.ana)
        self.assertEqual(self._enviar(cliente, self.correo_beto, 501).status_code, 402)
        agente_id = self._agente(self.beto, 400)
        with self.base.app_context():
            ejecuciones.admitir(self.ana, agente_id, uuid4().hex, b"x" * 32,
                                lambda modelo: ("simulador", modelo))
        self.assertEqual(self._enviar(cliente, self.correo_beto, 101).status_code, 402)
        self.assertEqual(self._enviar(cliente, self.correo_beto, 100).status_code, 201)
        self.assertEqual(self._saldo(self.ana), 0)

    def test_destinatarios_no_admitidos_y_datos_invalidos(self):
        with self.base.app_context():
            _, pendiente = self._cuenta(estado="pendiente")
            _, admin = self._cuenta("admin")
            db.confirmar()
        cliente = self._cliente(self.ana)
        respuestas = [
            self._enviar(cliente, correo, 100) for correo in (pendiente, admin, "nadie@prueba.test")
        ]
        self.assertEqual({r.status_code for r in respuestas}, {404})
        self.assertEqual(len({r.json["error"] for r in respuestas}), 1)

        self.assertEqual(self._enviar(cliente, self.correo_ana, 100).status_code, 400)
        self.assertEqual(self._enviar(cliente, "sin-arroba", 100).status_code, 400)
        for monto in ("0", "-1", "1.5", "", "1e3", "²", "9" * 21):
            self.assertEqual(self._enviar(cliente, self.correo_beto, monto).status_code, 400, monto)
        self.assertEqual(
            self._enviar(cliente, self.correo_beto, 100, concepto="x" * 141).status_code, 400)
        self.assertEqual(self._enviar(cliente, self.correo_beto, 100, origen_id=1).status_code, 400)
        self.assertEqual(self._enviar(cliente, self.correo_beto, 100, clave="con espacio").status_code, 400)
        self.assertEqual((self._saldo(self.ana), self._total()), (500, 0))

    def test_sesion_rol_origen_y_formato(self):
        with self.base.app_context():
            admin_id, _ = self._cuenta("admin")
            db.confirmar()
        self.assertEqual(self._enviar(self._cliente(), self.correo_beto, 100).status_code, 401)
        self.assertEqual(self._enviar(self._cliente(admin_id), self.correo_beto, 100).status_code, 403)
        cliente = self._cliente(self.ana)
        externo = cliente.post(
            "/api/web/transferencias",
            headers={"Origin": "https://externo.test", "Idempotency-Key": uuid4().hex},
            json={"destinatario": self.correo_beto, "monto_centavos": "100"},
        )
        self.assertEqual(externo.status_code, 403)
        formulario = cliente.post(
            "/api/web/transferencias", headers={"Origin": ORIGEN},
            data={"destinatario": self.correo_beto, "monto_centavos": "100"},
        )
        self.assertEqual(formulario.status_code, 415)
        self.assertEqual(self._total(), 0)

    def test_idempotencia(self):
        cliente = self._cliente(self.ana)
        primera = self._enviar(cliente, self.correo_beto, 300, clave="envio-1")
        repetida = self._enviar(cliente, self.correo_beto, 300, clave="envio-1")
        distinta = self._enviar(cliente, self.correo_beto, 100, clave="envio-1")
        self.assertEqual((primera.status_code, repetida.status_code, distinta.status_code), (201, 200, 409))
        self.assertEqual(primera.json["id"], repetida.json["id"])
        self.assertEqual((self._saldo(self.ana), self._total()), (200, 1))

    def test_el_credito_recibido_permite_ejecutar(self):
        agente_id = self._agente(self.ana, 150)
        with self.base.app_context():
            filas, saldo = ejecuciones.listar(self.beto, None, 10)
        self.assertEqual(saldo, 0)
        self.assertEqual(self._enviar(self._cliente(self.ana), self.correo_beto, 200).status_code, 201)
        with self.base.app_context():
            fila, nueva = ejecuciones.admitir(self.beto, agente_id, uuid4().hex, b"y" * 32,
                                              lambda modelo: ("simulador", modelo))
        self.assertTrue(nueva)
        self.assertEqual(self._saldo(self.beto), 50)

    def _simultaneas(self, envios):
        barrera = Barrier(len(envios))

        def enviar(envio):
            cuenta_id, correo, monto, clave = envio
            cliente = self._cliente(cuenta_id)
            barrera.wait(timeout=10)
            return self._enviar(cliente, correo, monto, clave=clave).status_code

        with ThreadPoolExecutor(max_workers=len(envios)) as hilos:
            return sorted(hilos.map(enviar, envios))

    def test_envios_simultaneos_no_sobregiran(self):
        with self.base.app_context():
            _, carla = self._cuenta()
            db.confirmar()
        for ronda in range(10):
            with self.subTest(ronda=ronda):
                saldo = self._saldo(self.ana)
                codigos = self._simultaneas([
                    (self.ana, self.correo_beto, saldo, uuid4().hex),
                    (self.ana, carla, saldo, uuid4().hex),
                ])
                self.assertEqual(codigos, [201, 402])
                self.assertEqual(self._saldo(self.ana), 0)
                with self.base.app_context():
                    self._abonar(self.ana)
                    db.confirmar()

    def test_misma_clave_simultanea_registra_una_sola_vez(self):
        envio = (self.ana, self.correo_beto, 100, "clave-compartida")
        self.assertEqual(self._simultaneas([envio, envio]), [200, 201])
        self.assertEqual((self._saldo(self.ana), self._total()), (400, 1))

    def test_envios_cruzados_no_se_bloquean(self):
        with self.base.app_context():
            self._abonar(self.beto)
            db.confirmar()
        for ronda in range(10):
            with self.subTest(ronda=ronda):
                codigos = self._simultaneas([
                    (self.ana, self.correo_beto, 10, uuid4().hex),
                    (self.beto, self.correo_ana, 10, uuid4().hex),
                ])
                self.assertEqual(codigos, [201, 201])
        self.assertEqual((self._saldo(self.ana), self._saldo(self.beto)), (500, 500))

    def test_interbloqueo_se_reintenta_y_se_limita(self):
        cliente = self._cliente(self.ana)
        registrar = transferencias._registrar
        interbloqueo = mysql.connector.errors.InternalError(errno=errorcode.ER_LOCK_DEADLOCK)
        intentos = []

        def fallar_una_vez(*argumentos):
            intentos.append(1)
            if len(intentos) == 1:
                raise interbloqueo
            return registrar(*argumentos)

        with patch("app.transferencias._registrar", side_effect=fallar_una_vez):
            self.assertEqual(self._enviar(cliente, self.correo_beto, 100).status_code, 201)
        with patch("app.transferencias._registrar", side_effect=interbloqueo) as siempre:
            self.assertEqual(self._enviar(cliente, self.correo_beto, 100).status_code, 503)
            self.assertEqual(siempre.call_count, transferencias.INTENTOS)
        self.assertEqual((self._saldo(self.ana), self._total()), (400, 1))


if __name__ == "__main__":
    unittest.main()
