# Ficha de entrega

## Datos del grupo

- **Grupo:** agent_grupo_cap
- **Integrantes:** Pablo Andrés Melo García, Camilo Andrés Padilla García, Camilo Andrés Pérez
- **Caso:** marketplace
- **Versión entregada:** commit `c1f3c4c`, rama `feature/transferencias-credito`
- **Fecha:** 2026-12-03

## Cómo levantar la aplicación

Antes del paso 3 de `GUIA_AUDITOR.md` hay un paso adicional. El `.env` debe tener las claves generadas: la copia directa de `.env.example` las deja vacías y el backend no arranca. Desde la raíz del proyecto, sin un `.env` previo:

```bash
python scripts/preparar_entorno.py --caso marketplace
docker compose up --build
```

Si ya copió `.env.example` a `.env`, bórrelo antes de ejecutar el script. Sin Python en la máquina:

```bash
docker run --rm -v "${PWD}:/p" -w /p python:3.13-slim python scripts/preparar_entorno.py --caso marketplace
```

Aplicación: http://localhost:8080. Correos: http://localhost:8025.

## Cuentas de prueba

Todas usan la contraseña `SEED_PASSWORD` del `.env`, salvo el administrador, que usa `ADMIN_PASSWORD`.

| Rol | Correo | Datos semilla asociados |
|---|---|---|
| admin | (valor de `ADMIN_EMAIL`) | Aprueba cuentas y agentes |
| desarrollador | dev1@marketplace.test | Cuenta activa |
| desarrollador | dev2@marketplace.test | Cuenta activa |
| empresa | empresa1@marketplace.test | Cuenta activa |
| empresa | empresa2@marketplace.test | Cuenta activa |
| empresa | auditoria-referidor@marketplace.test | Activa, con código de referido. Recibe USD 5,00 al aprobar la solicitud manual |
| empresa | auditoria-manual@marketplace.test | Pendiente, vinculada al referidor. La aprueba el administrador |
| desarrollador | auditoria-robot@marketplace.test | Pendiente. La aprueba el robot en C++ |

## Cómo obtener crédito para las pruebas

Las cuentas semilla empiezan sin saldo. Ingrese como administrador, abra **Aprobaciones** y apruebe `auditoria-manual@marketplace.test`: el referidor recibe USD 5,00 y puede ejecutar agentes, programarlos o transferir crédito. Ver `GUIA_CREDITOS_REFERIDOS.md` y `casos/marketplace/GUIA_TRANSFERENCIAS.md`. No hay agentes semilla: publique uno con un desarrollador y apruébelo con el administrador.

## Estado de los módulos

| Módulo | Estado (completo / parcial / no implementado) | Observaciones |
|---|---|---|
| Registro y verificación de cuentas, con referidos y robot de aprobación | completo | Aprobación manual o por robot C++ cada 60 s; API key por correo |
| Catálogo de agentes | completo | Publicación por desarrolladores y revisión por el administrador |
| Ejecución de agentes | completo | Por web y por API key, con cobro e historial. Probado con el simulador |
| Ejecuciones programadas | completo | Recurrentes o por umbral de saldo; robot C++ cada 1 s |
| Transferencias de crédito | completo | Desde la web, entre desarrolladores y empresas activos |

## Limitaciones conocidas

- La integración con OpenRouter real es opcional y se probó con respuestas simuladas, no contra el servicio real.
- Las transferencias solo están disponibles desde la web, no con API key, y no se pueden anular.
- La recurrencia de las programaciones admite cada hora o cada día, en UTC.
