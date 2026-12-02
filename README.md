# Coriot — plataforma de monitoreo y control IoT para agricultura

Coriot conecta dispositivos y sensores de campo con una plataforma web para
consultar telemetría, configurar dashboards y administrar actuadores y sus
temporizadores. El proyecto incluye una API FastAPI, una aplicación Flutter,
un consumidor MQTT y servicios de persistencia y mensajería.

## Arquitectura

```mermaid
flowchart LR
    Device[Dispositivos IoT] -->|telemetría MQTT| Broker[Broker MQTT]
    Broker --> Consumer[Consumidor mqtt-influx]
    Consumer -->|registro de apps y dispositivos| DB[(PostgreSQL)]
    Consumer -->|telemetría| Influx[(InfluxDB)]
    Consumer -->|eventos en tiempo real| Redis[(Redis)]
    Redis --> API[API FastAPI]
    DB <--> API
    Influx <--> API
    API <-->|REST y WebSocket| Web[Aplicación Flutter]
    API -->|comandos MQTT| Broker
```

En producción, la aplicación web está disponible en
[https://agriculturia.coriotlab.co](https://agriculturia.coriotlab.co).

## Configuración del despliegue

Docker Compose lee el archivo `.env` desde la raíz del repositorio. Crea ese
archivo antes de desplegar; no guardes credenciales reales en Git. Estas
variables son necesarias para iniciar el stack:

| Variable | Uso |
| --- | --- |
| `POSTGRES_DB` | Base de datos creada por el contenedor PostgreSQL. |
| `POSTGRES_USER` | Usuario de PostgreSQL. |
| `POSTGRES_PASSWORD` | Contraseña de PostgreSQL. |
| `PGADMIN_DEFAULT_EMAIL` | Usuario de acceso a pgAdmin. |
| `PGADMIN_DEFAULT_PASSWORD` | Contraseña de pgAdmin. |
| `INFLUXDB_TOKEN` | Token usado por el consumidor MQTT y la API para InfluxDB. |
| `INFLUXDB_ORG` | Organización de InfluxDB. |
| `INFLUXDB_BUCKET` | Bucket de telemetría. |

Configura también estos valores para el entorno de producción:

| Variable | Valor predeterminado | Descripción |
| --- | --- | --- |
| `AUTH_SECRET` | `change-this-secret` | Clave de firma de sesiones. Reemplázala por un valor aleatorio, largo y privado. |
| `AUTH_COOKIE_SECURE` | `false` | Actívala (`true`) cuando el sitio se sirva por HTTPS. |
| `DATABASE_URL` | `postgresql+psycopg://coriot:coriot@db:5432/coriot` | Cadena de conexión PostgreSQL; en Compose usa `db` como host. |
| `INFLUXDB_URL` | `http://172.20.10.190:8086` | URL del servicio InfluxDB. |
| `MQTT_HOST` | `172.20.10.190` | Host del broker MQTT. |
| `MQTT_PORT` | `1883` | Puerto del broker MQTT. |
| `MQTT_USERNAME`, `MQTT_PASSWORD` | Sin valor | Credenciales MQTT, si el broker las requiere. |

Los puertos publicados por Compose se pueden cambiar con `PORT` (API, `8000`),
`FRONTEND_PORT` (web, `8088`), `POSTGRES_PORT` (`5432`) y `PGADMIN_PORT`
(`5050`). La API y el consumidor comparten las variables `INFLUXDB_URL`,
`INFLUXDB_ORG`, `INFLUXDB_BUCKET` e `INFLUXDB_TOKEN`.

El resto de ajustes es opcional y tiene valores predeterminados en
`app/core/config.py` o en `app/services/mqtt_influx.py`: `APP_NAME`, `APP_ENV`,
`DEBUG`, `API_PREFIX`, `AUTH_SESSION_SECONDS`,
`APPLICATION_ONLINE_THRESHOLD_SECONDS`, `DEVICE_ONLINE_THRESHOLD_SECONDS`,
`INFLUXDB_MEASUREMENT`, `INFLUX_TIMEOUT_MS`, `INFLUX_QUERY_LOOKBACK_DAYS`,
`INFLUX_QUERY_FUTURE_HOURS`, `REDIS_HOST`, `REDIS_PORT`, `REDIS_CHANNEL`,
`MQTT_TOPIC`, `MQTT_CLIENT_ID`, `MQTT_RECONNECT_MAX_SECONDS`,
`MQTT_COMMAND_POLL_SECONDS`, `MQTT_COMMAND_TIMEOUT_SECONDS`,
`MQTT_MAX_FUTURE_SKEW_SECONDS`, `MQTT_QUEUE_MAX_SIZE`,
`MQTT_MAX_PAYLOAD_BYTES`, `MQTT_SPOOL_PATH`, `MQTT_REPLAY_INTERVAL_SECONDS`,
`MQTT_HEALTH_PATH` y `MQTT_HEALTH_UNHEALTHY_SECONDS`.

## Arranque con Docker

```bash
docker compose up --build
```

La API estará disponible en `http://localhost:8000`, su documentación en
`http://localhost:8000/docs` y pgAdmin en `http://localhost:5050`.
La aplicación Flutter web estará disponible en `http://localhost:8088`.

Para registrar PostgreSQL en pgAdmin, usa `db` como servidor, `5432` como
puerto y las credenciales `POSTGRES_*` del archivo `.env`.

El endpoint de comprobación es `GET /api/v1/health`.

## Temporizadores de dispositivos

- `POST /api/v1/dispositivos/{idDispositivo}/temporizadores`
- `GET /api/v1/dispositivos/{idDispositivo}/temporizadores`
- `PATCH /api/v1/dispositivos/{idDispositivo}/temporizadores/{idTemporizador}`
- `DELETE /api/v1/dispositivos/{idDispositivo}/temporizadores/{idTemporizador}`
- `POST /api/v1/dispositivos/{idDispositivo}/temporizadores/{idTemporizador}/retry`

Crear, editar, activar, desactivar o eliminar un temporizador genera un comando
persistente que un worker publica con QoS 1 en
`coriot/{codigoAplicacion}/commands`. Las confirmaciones recibidas en
`coriot/{codigoAplicacion}/command-response` actualizan el estado del
temporizador a `PENDING`, `SYNCED` o `ERROR`.

La zona horaria pertenece a la aplicación, utiliza un nombre IANA y por defecto
es `America/Bogota`. Las horas de inicio son locales a la aplicación; las fechas
del backend se almacenan en UTC.

## Dashboards configurables

- `POST /api/v1/dashboards`
- `GET /api/v1/dashboards`
- `GET /api/v1/dashboards/{idDashboard}`
- `PATCH /api/v1/dashboards/{idDashboard}`
- `DELETE /api/v1/dashboards/{idDashboard}`
- `GET /api/v1/dashboards/{idDashboard}/dispositivos`
- `PUT /api/v1/dashboards/{idDashboard}/dispositivos`
- `GET /api/v1/dashboards/{idDashboard}/componentes`
- `POST /api/v1/dashboards/{idDashboard}/componentes`
- `PATCH /api/v1/dashboards/{idDashboard}/componentes/{idComponente}`
- `DELETE /api/v1/dashboards/{idDashboard}/componentes/{idComponente}`

El `PUT` de dispositivos recibe un arreglo completo de objetos con
`idDispositivo` y `orden`, y reemplaza la selección anterior.

## MQTT a InfluxDB

El servicio `mqtt-influx` escucha `coriot/+/+`, interpreta los tópicos como
`coriot/{codigoAplicacion}/{tipoDatos}` y obtiene `device_code` del mensaje JSON.
Valida la aplicación y registra automáticamente los dispositivos nuevos en
PostgreSQL antes de almacenar la telemetría en InfluxDB.

El protocolo MQTT usa exclusivamente nombres `snake_case`:

```json
{
  "protocol_version": 1,
  "boot_id": 0,
  "message_counter": 1,
  "device_code": "NODE-001",
  "timestamp": 1786051994,
  "measurements": {
    "water_ph": 7.21,
    "water_turb": 11.4
  }
}
```

`deviceCode` no es un alias válido. Los valores dentro de `measurements` se
escriben como campos y `device_code` se utiliza para idempotencia, registro del
dispositivo, tags y trazabilidad en logs.

El consumidor admite hasta `MQTT_MAX_FUTURE_SKEW_SECONDS` segundos de adelanto
en `timestamp`. Si el reloj del micro supera ese margen, conserva el payload
para idempotencia pero escribe el punto usando la hora UTC de recepción y el tag
`timestamp_source=received_at`. Los timestamps válidos usan
`timestamp_source=device`.
Antes de iniciarlo, configura en `.env` los valores reales de
`INFLUXDB_TOKEN`, `INFLUXDB_ORG` e `INFLUXDB_BUCKET`.

El listado `GET /api/v1/aplicaciones/{idAplicacion}/dispositivos` consulta
exclusivamente PostgreSQL.

Las variables medidas disponibles para configurar dashboards se consultan con
`GET /api/v1/aplicaciones/{idAplicacion}/variables`. El endpoint valida el
acceso del usuario, cruza los sensores registrados en PostgreSQL con sus campos
en InfluxDB y devuelve el último valor conocido de cada variable.

## Telemetría en tiempo real

Después de persistir un mensaje MQTT en InfluxDB, `mqtt-influx` publica un
evento efímero en el canal Redis `coriot:telemetry`. FastAPI consume ese canal y
lo distribuye mediante el WebSocket autenticado
`/api/v1/telemetria/stream`, únicamente a usuarios asociados con la aplicación.
Flutter carga primero el último estado por REST y mantiene el WebSocket mientras
el dashboard está abierto. Tras una desconexión aplica espera progresiva, vuelve
a consultar REST y restablece el stream.

Redis no almacena telemetría. Si no está disponible, el punto ya confirmado en
InfluxDB se considera procesado y el fallo de publicación Redis solo se registra
en logs y métricas del consumidor.

## API de usuarios

- `POST /api/v1/usuarios`
- `GET /api/v1/usuarios`
- `GET /api/v1/usuarios/{id_usuario}`
- `PATCH /api/v1/usuarios/{id_usuario}`
- `DELETE /api/v1/usuarios/{id_usuario}`

Ejemplo para crear un usuario:

```json
{
  "nombre": "Ada Lovelace",
  "correo": "ada@example.com",
  "password": "una-clave-segura",
  "estado": true
}
```

## Desarrollo local

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```
