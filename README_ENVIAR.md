# Guía de integración MQTT con CORIOT

Versión 1.0

## Propósito

Esta guía describe cómo integrar un dispositivo IoT con la plataforma CORIOT mediante MQTT para:

- Enviar telemetría (Dispositivo → Plataforma).
- Recibir comandos de automatización (Plataforma → Dispositivo).

El diccionario oficial de variables se encuentra en:

https://github.com/CORIOTLAB/iot-sensor-payload-spec

---

# 1. Antes de comenzar

Para conectar un dispositivo a CORIOT se requiere:

- Código de la aplicación generado por la plataforma.
- Broker MQTT: `emqx.coriotlab.co`, puerto `1883`.
- El ejemplo de la biblioteca se conecta sin usuario ni contraseña MQTT; no configures credenciales para esta conexión.
- Identificador único del dispositivo (`device_code`).
- Conectividad de red.

---

# 2. Envío de telemetría

## Tópico MQTT

```
coriot/{codigoAplicacion}/{tipoDatos}
```

Ejemplo:

```
coriot/A7F3C9/agua_calidad
```

Donde:

- **codigoAplicacion**: código generado por la plataforma.
- **tipoDatos**: categoría de datos definida por CORIOT (por ejemplo: `agua_calidad`, `clima`, `energia`).

## Payload

```json
{
  "protocol_version": 1,
  "boot_id": 8,
  "message_counter": 1254,
  "device_code": "NODE-001",
  "timestamp": 1785965940,
  "measurements": {
    "water_ph": 7.21,
    "water_turb": 11.4
  }
}
```

## Descripción de los campos

| Campo | Descripción |
|-------|-------------|
| protocol_version | Versión del protocolo. Valor actual: **1**. |
| boot_id | Se incrementa cada vez que el dispositivo reinicia. Recomendado. |
| message_counter | Se incrementa con cada mensaje enviado durante la ejecución actual. |
| device_code | Identificador único e inmutable del dispositivo. |
| timestamp | Marca de tiempo Unix (UTC, segundos). |
| measurements | Mediciones utilizando los nombres oficiales del diccionario de variables. |

## Registro automático del dispositivo

La plataforma registra automáticamente un dispositivo cuando recibe el primer mensaje si:

- La aplicación existe.
- El `device_code` no está registrado.
- El payload es válido.

Inicialmente el nombre del dispositivo será igual al `device_code`. Posteriormente podrá modificarse desde la plataforma sin cambiar el firmware.

> El `device_code` debe ser único dentro de la aplicación y no debe modificarse después del registro.

---

# 3. Recepción de comandos

El dispositivo debe suscribirse al tópico:

```
coriot/{codigoAplicacion}/commands
```

## Payload

```json
{
  "command_id": "uuid",
  "action": "upsert",
  "timer_id": "uuid",
  "pump_code": "PUMP-01",
  "enabled": true,
  "start_time": "06:00",
  "interval_seconds": 7200,
  "duration_seconds": 600,
  "days_of_week": [1,2,3,4,5]
}
```

Para eliminar un temporizador:

```json
{
  "command_id": "uuid",
  "action": "delete",
  "timer_id": "uuid",
  "pump_code": "PUMP-01"
}
```

Todos los nombres del protocolo MQTT usan exclusivamente `snake_case`.
`pump_code` lo obtiene la plataforma del actuador registrado; el frontend y el
microcontrolador no pueden sustituirlo por un código arbitrario.

### Repetición periódica

`interval_seconds` es opcional. Cuando es `null`, `0` o no está configurado,
el temporizador conserva el comportamiento anterior y se ejecuta una sola vez
en `start_time` durante cada día seleccionado.

Cuando tiene un valor positivo, el ciclo comienza en `start_time` y vuelve a
iniciarse cada `interval_seconds`. `duration_seconds` siempre indica cuánto
tiempo permanece encendido el actuador en cada ejecución. Por ejemplo, con
`start_time: "06:00"`, `interval_seconds: 7200` y `duration_seconds: 120`, el
actuador se enciende dos minutos a las 06:00, 08:00, 10:00 y así sucesivamente
durante cada día configurado.

Ejemplo sin repetición:

```json
{
  "start_time": "06:00",
  "interval_seconds": null,
  "duration_seconds": 120,
  "days_of_week": [1,2,3,4,5,6,7]
}
```

Ejemplo con repetición cada dos horas:

```json
{
  "start_time": "06:00",
  "interval_seconds": 7200,
  "duration_seconds": 120,
  "days_of_week": [1,2,3,4,5,6,7]
}
```

El dispositivo debe:

1. Recibir la configuración.
2. Validarla.
3. Guardarla localmente.
4. Ejecutarla sin depender de Internet.
5. Publicar una confirmación.

## Confirmación

Publicar en:

```
coriot/{codigoAplicacion}/command-response
```

Payload:

```json
{
  "protocol_version": 1,
  "command_id": "cmd-001",
  "pump_code": "PUMP-01",
  "status": "applied",
  "timestamp": 1785965945
}
```

Los estados recomendados son:

- received
- applied
- rejected
- error

La plataforma relaciona la confirmación únicamente mediante `command_id`. Un
comando aplicado cambia el temporizador a `SYNCED`; `rejected` o `error` lo
cambian a `ERROR`. Mientras espera publicación o confirmación permanece en
`PENDING`.

## Zona horaria

- Cada aplicación tiene una zona horaria IANA; el valor predeterminado es
  `America/Bogota`.
- `start_time` es la hora local de esa aplicación.
- No se envía `timezone` dentro de cada comando.
- Las fechas del backend se almacenan en UTC.
- Los campos MQTT `timestamp` son Unix timestamp en segundos.

---

# 4. Recomendaciones de implementación

## boot_id

- Guardarlo en memoria no volátil.
- Incrementarlo en cada reinicio.
- Mantener el mismo valor durante toda la ejecución.

## message_counter

- Mantenerlo en RAM.
- Iniciar en cero después de cada reinicio.
- Incrementarlo con cada publicación.

## timestamp

- Utilizar tiempo Unix UTC en segundos.
- Si el dispositivo aún no dispone de una hora válida, no debe generar un valor ficticio.

---

# 5. Flujo de comunicación

## Telemetría

```
Dispositivo
      │
      ▼
coriot/{codigoAplicacion}/{tipoDatos}
      │
      ▼
Plataforma CORIOT
```

## Automatización

```
Plataforma
      │
      ▼
coriot/{codigoAplicacion}/commands
      │
      ▼
Dispositivo
```

## Confirmación

```
Dispositivo
      │
      ▼
coriot/{codigoAplicacion}/command-response
      │
      ▼
Plataforma CORIOT
```

---

# 6. Ejemplos

Los ejemplos de integración se encuentran en la carpeta `examples/` del repositorio y muestran la forma de enviar telemetría y recibir comandos utilizando la estructura definida en esta guía.
