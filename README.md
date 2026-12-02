# Coriot backend

Backend base construido con FastAPI.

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
