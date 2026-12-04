# Usuario con el que se conectan el backend y seed: solo lee y escribe datos.
# MySQL ejecuta este script, después de los .sql, al crear el volumen.
: "${DB_APP_PASSWORD:?Genera el .env con scripts/preparar_entorno.py}"

MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql --user=root <<SQL
CREATE USER IF NOT EXISTS 'aplicacion'@'%' IDENTIFIED BY '${DB_APP_PASSWORD}';
GRANT SELECT, INSERT, UPDATE, DELETE ON \`${MYSQL_DATABASE}\`.* TO 'aplicacion'@'%';
SQL
