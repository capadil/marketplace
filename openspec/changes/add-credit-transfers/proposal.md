# Propuesta: transferencias de crédito

## Why

El enunciado de Marketplace requiere que los usuarios puedan transferir saldo de crédito a otros usuarios registrados. Hoy el crédito solo se obtiene por referidos y solo se gasta ejecutando agentes.

## What Changes

- Permitir a desarrolladores y empresas activos transferir crédito a otra cuenta activa de esos roles, indicando su correo.
- Incluir las transferencias recibidas y enviadas en el cálculo único del saldo disponible.
- Evitar sobregiros y transferencias duplicadas mediante bloqueo transaccional e idempotencia.
- Añadir una vista web con el saldo, el formulario y el historial propio.

## Out of Scope

- Transferencias mediante API key.
- Anular o revertir transferencias.
- Límites diarios, comisiones o consulta administrativa.
- Listar o buscar usuarios destinatarios.

## Impact

- Backend Flask, un esquema aditivo MySQL y frontend Vue. El worker C++ no cambia.
- Ejecuciones manuales y programadas pasan a usar un saldo que incluye las transferencias.
