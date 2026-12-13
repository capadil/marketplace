## ADDED Requirements

### Requirement: Salidas del servidor controladas

El servidor MUST consultar únicamente la API externa configurada.

#### Scenario: Dirección enviada por el cliente
- **WHEN** una cuenta consulta el ejemplo de API externa con un parámetro `url`
- **THEN** el servidor lo ignora y no contacta esa dirección ni le envía credenciales.

### Requirement: Límite de registros

Marketplace SHALL limitar los registros por dirección IP.

#### Scenario: Exceso de registros
- **WHEN** una IP supera 10 solicitudes de registro válidas en un minuto
- **THEN** se responde `429` sin crear la cuenta y el ingreso conserva su propio contador.

### Requirement: Despliegue con privilegios y exposición mínimos

El despliegue MUST evitar publicar la base de datos y ejecutar los servicios propios sin `root`.

#### Scenario: Arranque desde cero
- **WHEN** se levanta con Compose desde un volumen nuevo
- **THEN** MySQL no queda publicado, backend y robots no corren como `root` y la web envía las cabeceras de seguridad.

### Requirement: Exposición de datos de cuentas

Las consultas de cuentas SHALL limitar lo que revelan.

#### Scenario: Directorio
- **WHEN** alguien sin sesión consulta el directorio
- **THEN** se responde `401`; con sesión, los comodines se tratan como texto y hay máximo 50 resultados.

#### Scenario: Correo inexistente al ingresar
- **WHEN** se intenta ingresar con un correo no registrado
- **THEN** se verifica un hash ficticio y la respuesta es la misma que para una contraseña incorrecta.

### Requirement: Credenciales y sesiones

Marketplace MUST exigir contraseñas de al menos 10 caracteres e invalidar las sesiones cerradas.

#### Scenario: Contraseña corta
- **WHEN** alguien se registra con menos de 10 caracteres
- **THEN** se responde `400` sin crear la cuenta.

#### Scenario: Cookie reutilizada
- **WHEN** se presenta la cookie de una sesión después de salir
- **THEN** se responde `401`.

### Requirement: Tope de crédito por referidos

Marketplace SHALL abonar como máximo 10 referidos a una misma cuenta.

#### Scenario: Referido número once
- **WHEN** se aprueba una cuenta vinculada a un referidor con 10 abonos
- **THEN** la cuenta queda activa y no se registra un nuevo abono.

### Requirement: Permisos mínimos en la base de datos

La aplicación MUST conectarse con un usuario que solo pueda leer y escribir datos.

#### Scenario: Instalación nueva
- **WHEN** se levanta desde un volumen nuevo
- **THEN** el backend usa un usuario distinto de `root`, sin permisos de esquema, y no recibe la contraseña de `root`.
