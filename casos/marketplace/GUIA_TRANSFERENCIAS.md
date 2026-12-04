# Guía: transferencias de crédito

## Reglas

- Envían y reciben las cuentas activas de rol `desarrollador` o `empresa`. El administrador no participa.
- El destinatario se indica con su correo exacto. La aplicación no ofrece un listado de destinatarios.
- El monto debe ser mayor que cero, con hasta dos decimales, y no puede superar el saldo disponible. Las reservas de ejecuciones pendientes no se pueden transferir.
- El concepto es opcional, de hasta 140 caracteres.
- Una transferencia no se puede anular.
- El crédito recibido se usa igual que el obtenido por referidos: ejecuciones manuales, por API y programadas.

## Prueba manual

1. Levanta el proyecto y obtén crédito para `auditoria-referidor@marketplace.test` siguiendo los pasos 1 y 2 de la [guía de créditos referidos](../../GUIA_CREDITOS_REFERIDOS.md). Debe quedar con USD 5,00.
2. Ingresa con esa cuenta y abre **Transferencias**.
3. Escribe `empresa1@marketplace.test`, el monto `2.00` y un concepto. Pulsa **Transferir** y confirma.
4. Verifica que el saldo quede en USD 3,00 y que el envío aparezca en el historial.
5. Ingresa como `empresa1@marketplace.test` y abre **Transferencias**: el saldo debe ser USD 2,00 y la transferencia debe figurar como recibida.
6. Intenta enviar `10.00`: se rechaza por saldo insuficiente y los saldos no cambian.

## API web

Requiere la sesión de la aplicación. El envío exige además un `Origin` permitido y cuerpo JSON.

```http
GET /api/web/transferencias
```

Devuelve `saldo_disponible_centavos` y las últimas 50 transferencias propias, enviadas y recibidas.

```http
POST /api/web/transferencias
Idempotency-Key: <identificador único por envío>
Content-Type: application/json

{"destinatario":"empresa1@marketplace.test","monto_centavos":"200","concepto":"Apoyo"}
```

| Respuesta | Significado |
|---|---|
| `201` | Transferencia registrada. |
| `200` | La clave ya se usó con los mismos datos; se devuelve el envío original. |
| `400` | Datos inválidos o envío a la propia cuenta. |
| `401` / `403` | Sin sesión, rol no admitido u origen no permitido. |
| `402` | Saldo insuficiente. |
| `404` | Destinatario no disponible. |
| `409` | La clave de idempotencia ya se usó con otros datos. |
| `415` | El cuerpo no es JSON. |
| `503` | No se pudo completar por un interbloqueo persistente; se puede reintentar. |

## Cómo se evita el sobregiro

El servicio bloquea las filas de ambas cuentas con `SELECT ... FOR UPDATE`, en orden ascendente de `id`, y calcula el saldo después de bloquear. Como las ejecuciones bloquean la misma fila de la cuenta, un crédito no se puede gastar dos veces. Ante un interbloqueo de MySQL, la operación completa se reintenta hasta tres veces.

## Instalar en una base de datos existente

1. Haz y verifica un respaldo lógico de MySQL.
2. Aplica el script aditivo:

   ```bash
   docker compose cp database/init/06-transferencias-credito.sql db:/tmp/06-transferencias-credito.sql
   docker compose exec db sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -u root "$MYSQL_DATABASE" < /tmp/06-transferencias-credito.sql'
   ```

3. Reconstruye los servicios:

   ```bash
   docker compose up --build -d backend web
   ```

El script debe aplicarse antes de arrancar el backend nuevo, porque el cálculo del saldo consulta la tabla de transferencias.

## Pruebas automatizadas

`backend/tests/test_transferencias_mysql.py` solo se ejecuta contra una base desechable llamada `transferencias_limpia`, creada con todos los scripts de `database/init/`:

```bash
MYSQL_DATABASE=transferencias_limpia python -m unittest tests.test_transferencias_mysql
```
