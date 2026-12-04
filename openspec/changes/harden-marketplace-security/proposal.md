# Propuesta: endurecimiento de seguridad antes de la entrega

## Why

La revisión de caja blanca encontró que la aplicación permite consultar direcciones arbitrarias desde el servidor, publica la base de datos y carece de protecciones básicas de despliegue. Conviene corregirlo sin alterar los flujos del enunciado.

## What Changes

- Eliminar la consulta de direcciones elegidas por el cliente en el ejemplo de API externa.
- Limitar la frecuencia de registros por dirección IP.
- Dejar de publicar MySQL, generar su contraseña y publicar Mailpit solo en el equipo local.
- Ejecutar backend y robots sin usuario `root`.
- Enviar cabeceras de seguridad desde nginx.
- Exigir sesión en el directorio, escapar comodines y limitar resultados.
- Igualar el costo del ingreso cuando el correo no existe.
- Exigir contraseñas de al menos 10 caracteres y generar las contraseñas semilla.
- Invalidar en el servidor la sesión que se cierra.
- Limitar a 10 los abonos de referido por cuenta.
- Conectar la aplicación a MySQL con un usuario de permisos mínimos.

## Out of Scope

- Verificación de propiedad del correo.
- Revocación y rotación de API keys.
- TLS.

## Impact

- Backend Flask, una vista Vue, nginx, Compose, Dockerfiles y preparación del entorno. Sin cambios de esquema.
- El directorio deja de ser público y el puerto 3306 deja de estar disponible en el equipo.
