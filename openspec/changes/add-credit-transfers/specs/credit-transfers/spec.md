## ADDED Requirements

### Requirement: Transferir crédito

Marketplace MUST permitir que desarrolladores y empresas activos transfieran crédito disponible a otra cuenta activa de esos roles, identificada por su correo. El débito y el abono SHALL registrarse de forma atómica.

#### Scenario: Transferencia exitosa
- **WHEN** una cuenta activa envía un monto positivo no mayor que su saldo disponible a otra cuenta admitida
- **THEN** se registra una sola transferencia, el saldo del remitente disminuye y el del destinatario aumenta exactamente en ese monto.

#### Scenario: Saldo insuficiente
- **WHEN** el monto supera el saldo disponible, contando las reservas de ejecuciones pendientes
- **THEN** se responde `402` y no cambia ningún saldo.

#### Scenario: Destinatario no admitido
- **WHEN** el correo no existe, la cuenta no está activa o su rol es administrador
- **THEN** se responde `404` con el mismo mensaje en los tres casos.

#### Scenario: Datos inválidos
- **WHEN** el monto, el correo, el concepto o la clave de idempotencia no son válidos, o el destinatario es el propio remitente
- **THEN** se responde `400` sin registrar la transferencia.

#### Scenario: Origen o rol no permitido
- **WHEN** la solicitud no tiene sesión, proviene de un administrador, de un origen no permitido o no es JSON
- **THEN** se rechaza sin registrar la transferencia.

#### Scenario: Repetición de la misma solicitud
- **WHEN** se repite la clave de idempotencia con los mismos datos
- **THEN** se devuelve la transferencia original sin un segundo débito; con datos distintos se responde `409`.

#### Scenario: Envíos simultáneos
- **WHEN** dos solicitudes compiten por un saldo que solo alcanza para una
- **THEN** solo una se registra y ningún saldo queda negativo.

### Requirement: Saldo unificado

El saldo disponible MUST incluir las transferencias en ejecuciones manuales, programadas y consultas de saldo.

#### Scenario: Gastar crédito recibido
- **WHEN** una cuenta sin otro crédito recibe una transferencia suficiente y ejecuta un agente
- **THEN** la ejecución se admite y se cobra del saldo recibido.

### Requirement: Consultar transferencias

Cada persona SHALL consultar su saldo disponible y solo las transferencias en las que participa.

#### Scenario: Historial propio
- **WHEN** el titular consulta sus transferencias
- **THEN** recibe las últimas cincuenta, con sentido, contraparte, monto, concepto y fecha UTC, sin movimientos ajenos.
