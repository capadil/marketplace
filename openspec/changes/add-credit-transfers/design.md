# Diseño: transferencias de crédito

## Decisiones

- Solo los usuarios activos con rol `desarrollador` o `empresa` envían y reciben. El administrador no participa.
- El destinatario se identifica por su correo exacto. No se ofrece un directorio de destinatarios. Inexistente, inactivo o con rol no admitido responden el mismo `404`; la transferencia a uno mismo responde `400`.
- El monto viaja como texto en centavos enteros, mayor que cero. La interfaz convierte desde USD con máximo dos decimales. El concepto es opcional, de hasta 140 caracteres.
- Cada envío exige `Idempotency-Key`. Repetir la clave con los mismos datos devuelve la transferencia original (`200`); con datos distintos responde `409`. Una transferencia nueva responde `201`.
- El saldo disponible sigue calculándose en un solo lugar: abonos por referido, más recibidas, menos enviadas, menos cobros y reservas vigentes. El saldo insuficiente responde `402`.
- La API es solo web. La escritura se registra en `ESCRITURAS_WEB` para validar `Origin` y JSON.

## Concurrencia

- MySQL opera en `REPEATABLE READ`: una lectura previa en la conexión fija una instantánea. Antes de bloquear se cierran la lectura de la sesión y la búsqueda del destinatario por correo.
- Se bloquean las dos filas de `cuentas` con `SELECT ... FOR UPDATE`, una por una y en orden ascendente de `id`. Estado y rol se validan sobre las filas bloqueadas, y el saldo se calcula después de bloquear.
- El despachador de programaciones bloquea varias cuentas en el orden de sus planes, por lo que es posible un interbloqueo con una transferencia. Ante el error 1213 se revierte y se reintenta la transacción completa hasta tres veces; si persiste, se responde `503` sin transferir.

## Persistencia

- `transferencias_credito` conserva origen, destino, monto, concepto, clave de idempotencia, huella de la solicitud y fecha UTC, con restricciones de monto positivo, cuentas distintas y clave única por origen.
- El esquema es aditivo (`06-transferencias-credito.sql`). En una base existente se aplica después de respaldarla; en una base nueva se aplica al inicializar el volumen.

## Riesgos

- El `404` permite comprobar si un correo corresponde a una cuenta que puede recibir crédito. Se acepta en esta fase a cambio de no publicar un listado.
