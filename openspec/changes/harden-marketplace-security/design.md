# Diseño: endurecimiento de seguridad

## Decisiones

- `GET /api/ejemplo/api-externa` ignora cualquier dirección del cliente. En Marketplace consulta `models` de la URL configurada y el panel deja de enviar `url`.
- El registro reutiliza el limitador compartido de ingreso, con un contador independiente de 10 solicitudes bien formadas por minuto e IP, y responde `429`. Las inválidas se rechazan antes y no consumen el cupo.
- Compose no publica el puerto de MySQL y publica Mailpit en `127.0.0.1`. `preparar_entorno.py` genera `MYSQL_ROOT_PASSWORD`.
- Las imágenes de backend y worker crean un usuario sin privilegios.
- nginx envía `Content-Security-Policy`, `X-Content-Type-Options`, `X-Frame-Options` y `Referrer-Policy`, y oculta su versión.
- El directorio exige sesión, trata `%` y `_` como texto y devuelve como máximo 50 resultados.
- El ingreso con un correo inexistente verifica un hash ficticio y responde igual que una contraseña incorrecta.

- La contraseña de registro tiene entre 10 y 256 caracteres. `preparar_entorno.py` genera `SEED_PASSWORD` y `ADMIN_PASSWORD`.
- Cada ingreso crea un identificador de sesión; al salir se anota como revocado en el almacén SQLite compartido del limitador, sin cambios de esquema.
- La aprobación abona como máximo 10 referidos por referidor, contados con lectura bloqueante. Superado el tope, la cuenta se aprueba sin abono.

- La aplicación y `seed` se conectan con un usuario propio con `SELECT`, `INSERT`, `UPDATE` y `DELETE`. `root` queda solo para inicializar la base.

## Riesgos

- Las revocaciones viven en el contenedor del backend: recrearlo las olvida hasta que la cookie vence (8 horas).

- Una instalación con volumen existente conserva la contraseña anterior de MySQL; las claves de un `.env` ya creado no se modifican.
- La verificación de correo para referidos queda pendiente: el límite de registros reduce el abuso, no lo elimina.
