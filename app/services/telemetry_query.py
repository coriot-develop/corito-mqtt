from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Any

from influxdb_client import InfluxDBClient

from app.core.config import settings
from app.orm.dispositivo import Dispositivo
from app.schemas.telemetria import (
    HistoricoTelemetriaResponse,
    PuntoHistoricoResponse,
    VariableTelemetriaResponse,
)

RANGOS_HISTORICOS: dict[str, tuple[str, str]] = {
    "1m": ("1m", "100ms"),
    "5m": ("5m", "500ms"),
    "15m": ("15m", "1s"),
    "30m": ("30m", "2s"),
    "1h": ("1h", "5s"),
    "3h": ("3h", "15s"),
    "6h": ("6h", "30s"),
    "12h": ("12h", "1m"),
    "24h": ("24h", "2m"),
    "7d": ("7d", "15m"),
    "30d": ("30d", "1h"),
}

UNIDADES_VARIABLE: dict[str, str] = {
    "water_ph": "pH",
    "water_turb": "NTU",
    "temperature": "°C",
    "humidity": "%",
}


def _flux_string(value: str) -> str:
    """JSON string escaping is compatible with Flux string literals."""
    return json.dumps(value, ensure_ascii=False)


def construir_consulta_variables(codigo_aplicacion: str) -> str:
    stop = (
        f"{settings.influx_query_future_hours}h"
        if settings.influx_query_future_hours > 0
        else "now()"
    )
    return f'''from(bucket: {_flux_string(settings.influxdb_bucket)})
  |> range(
    start: -{settings.influx_query_lookback_days}d,
    stop: {stop},
  )
  |> filter(fn: (r) => r["_measurement"] == {_flux_string(settings.influxdb_measurement)})
  |> filter(fn: (r) => r["codigo_aplicacion"] == {_flux_string(codigo_aplicacion)})
  |> group(columns: ["device_code", "_field", "tipo_datos"])
  |> last()
  |> keep(columns: ["_time", "_field", "_value", "device_code", "tipo_datos"])
'''


def construir_consulta_historica(
    codigo_aplicacion: str,
    id_dispositivo: str,
    variable: str,
    rango: str,
) -> str:
    duration, window = RANGOS_HISTORICOS[rango]
    return f'''from(bucket: {_flux_string(settings.influxdb_bucket)})
  |> range(start: -{duration})
  |> filter(fn: (r) => r["_measurement"] == {_flux_string(settings.influxdb_measurement)})
  |> filter(fn: (r) => r["codigo_aplicacion"] == {_flux_string(codigo_aplicacion)})
  |> filter(fn: (r) => r["id_dispositivo"] == {_flux_string(id_dispositivo)})
  |> filter(fn: (r) => r["_field"] == {_flux_string(variable)})
  |> filter(fn: (r) => exists r._value and (r._value == float(v: r._value)))
  |> aggregateWindow(every: {window}, fn: mean, createEmpty: false)
  |> keep(columns: ["_time", "_value"])
  |> sort(columns: ["_time"])
'''


def consultar_historico(
    codigo_aplicacion: str,
    id_dispositivo: str,
    variable: str,
    rango: str,
) -> HistoricoTelemetriaResponse:
    client = InfluxDBClient(
        url=settings.influxdb_url,
        token=settings.influxdb_token,
        org=settings.influxdb_org,
        timeout=settings.influx_timeout_ms,
    )
    try:
        tables = client.query_api().query(
            construir_consulta_historica(
                codigo_aplicacion, id_dispositivo, variable, rango
            )
        )
        points = [
            PuntoHistoricoResponse(
                timestamp=record.get_time(), value=float(record.get_value())
            )
            for table in tables
            for record in table.records
            if isinstance(record.get_value(), (int, float))
        ]
        return HistoricoTelemetriaResponse(
            variable=variable,
            unit=UNIDADES_VARIABLE.get(variable),
            range=rango,
            points=points,
        )
    finally:
        client.close()


def consultar_variables_aplicacion(
    codigo_aplicacion: str,
    dispositivos: Iterable[Dispositivo],
) -> list[VariableTelemetriaResponse]:
    dispositivos_por_codigo = {
        dispositivo.codigo_dispositivo: dispositivo
        for dispositivo in dispositivos
    }
    if not dispositivos_por_codigo:
        return []

    client = InfluxDBClient(
        url=settings.influxdb_url,
        token=settings.influxdb_token,
        org=settings.influxdb_org,
        timeout=settings.influx_timeout_ms,
    )
    try:
        tables = client.query_api().query(construir_consulta_variables(codigo_aplicacion))
        variables: list[VariableTelemetriaResponse] = []
        for record in (record for table in tables for record in table.records):
            device_code = record.values.get("device_code")
            dispositivo = dispositivos_por_codigo.get(device_code)
            if dispositivo is None:
                continue
            value: Any = record.get_value()
            variables.append(
                VariableTelemetriaResponse(
                    id_dispositivo=dispositivo.id_dispositivo,
                    codigo_dispositivo=dispositivo.codigo_dispositivo,
                    nombre_dispositivo=dispositivo.nombre,
                    variable=record.get_field(),
                    valor=value,
                    fecha_medicion=record.get_time(),
                    tipo_datos=record.values.get("tipo_datos") or "telemetria",
                )
            )
        return sorted(
            variables,
            key=lambda item: (item.nombre_dispositivo.lower(), item.variable.lower()),
        )
    finally:
        client.close()
