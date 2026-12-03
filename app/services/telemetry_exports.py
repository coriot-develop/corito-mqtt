from __future__ import annotations

import asyncio
import csv
import json
import logging
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

from influxdb_client import InfluxDBClient
from sqlalchemy import select, update

from app.core.config import settings
from app.db.session import SessionLocal
from app.orm.aplicacion import Aplicacion
from app.orm.telemetry_export import TelemetryExport

logger = logging.getLogger(__name__)
EXPORT_POLL_SECONDS = 2
EXPORT_RETENTION_DAYS = settings.telemetry_export_retention_days


def _flux_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def _flux_time(value: datetime) -> str:
    value = value.astimezone(timezone.utc)
    return f'time(v: "{value.isoformat(timespec="microseconds").replace("+00:00", "Z")}")'


def build_export_query(
    codigo_aplicacion: str,
    device_codes: list[str],
    sensors: list[str],
    start_at: datetime | None,
    end_at: datetime | None,
) -> str:
    start = _flux_time(start_at) if start_at else 'time(v: "1970-01-01T00:00:00Z")'
    stop = _flux_time(end_at) if end_at else "now()"
    query = [
        f"from(bucket: {_flux_string(settings.influxdb_bucket)})",
        f"  |> range(start: {start}, stop: {stop})",
        f'  |> filter(fn: (r) => r["_measurement"] == {_flux_string(settings.influxdb_measurement)})',
        f'  |> filter(fn: (r) => r["codigo_aplicacion"] == {_flux_string(codigo_aplicacion)})',
    ]
    if device_codes:
        values = ", ".join(_flux_string(code) for code in device_codes)
        query.append(
            f'  |> filter(fn: (r) => contains(value: r["device_code"], set: [{values}]))'
        )
    if sensors:
        values = ", ".join(_flux_string(sensor) for sensor in sensors)
        query.append(
            f'  |> filter(fn: (r) => contains(value: r["_field"], set: [{values}]))'
        )
    query.extend(
        [
            '  |> filter(fn: (r) => exists r._value)',
            '  |> keep(columns: ["_time", "_field", "_value", "device_code"])',
        ]
    )
    return "\n".join(query)


def _export_file_path(export_id: UUID) -> Path:
    return Path(settings.telemetry_export_dir) / f"{export_id}.csv"


def _claim_next_export() -> UUID | None:
    with SessionLocal.begin() as db:
        export_id = db.scalar(
            select(TelemetryExport.id_exportacion)
            .where(TelemetryExport.status == "PENDING")
            .order_by(TelemetryExport.created_at)
            .limit(1)
        )
        if export_id is None:
            return None
        claimed = db.execute(
            update(TelemetryExport)
            .where(
                TelemetryExport.id_exportacion == export_id,
                TelemetryExport.status == "PENDING",
            )
            .values(status="PROCESSING", started_at=datetime.now(timezone.utc))
        )
        return export_id if claimed.rowcount == 1 else None


def _generate_export(export_id: UUID) -> None:
    temporary_path: Path | None = None
    try:
        with SessionLocal() as db:
            job = db.get(TelemetryExport, export_id)
            if job is None:
                return
            application = db.get(Aplicacion, job.id_aplicacion)
            if application is None:
                raise ValueError("La aplicación asociada a la exportación ya no existe")
            device_codes = list(job.device_codes)
            app_code = application.codigo_aplicacion
            app_name = application.nombre
            sensors = list(job.sensors)
            start_at = job.start_at
            end_at = job.end_at

        output_path = _export_file_path(export_id)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = output_path.with_suffix(".csv.tmp")
        query = build_export_query(app_code, device_codes, sensors, start_at, end_at)
        client = InfluxDBClient(
            url=settings.influxdb_url,
            token=settings.influxdb_token,
            org=settings.influxdb_org,
            timeout=settings.telemetry_export_timeout_ms,
        )
        row_count = 0
        try:
            with temporary_path.open("w", encoding="utf-8-sig", newline="") as csv_file:
                writer = csv.writer(csv_file)
                writer.writerow(["time", "application", "device", "sensor", "value"])
                for record in client.query_api().query_stream(query):
                    writer.writerow(
                        [
                            record.get_time().astimezone(timezone.utc).isoformat(),
                            app_name,
                            record.values.get("device_code", ""),
                            record.get_field(),
                            record.get_value(),
                        ]
                    )
                    row_count += 1
        finally:
            client.close()
        os.replace(temporary_path, output_path)
        with SessionLocal.begin() as db:
            db.execute(
                update(TelemetryExport)
                .where(TelemetryExport.id_exportacion == export_id)
                .values(
                    status="COMPLETED",
                    row_count=row_count,
                    finished_at=datetime.now(timezone.utc),
                    error=None,
                )
            )
    except Exception:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
        _export_file_path(export_id).unlink(missing_ok=True)
        logger.exception("Falló la exportación de telemetría id=%s", export_id)
        with SessionLocal.begin() as db:
            db.execute(
                update(TelemetryExport)
                .where(TelemetryExport.id_exportacion == export_id)
                .values(
                    status="FAILED",
                    error="No fue posible generar el CSV. Intente crear la exportación nuevamente.",
                    finished_at=datetime.now(timezone.utc),
                )
            )


def _expire_old_exports() -> None:
    cutoff = datetime.now(timezone.utc) - timedelta(days=EXPORT_RETENTION_DAYS)
    with SessionLocal.begin() as db:
        old_ids = list(
            db.scalars(
                select(TelemetryExport.id_exportacion).where(
                    TelemetryExport.status == "COMPLETED",
                    TelemetryExport.finished_at < cutoff,
                )
            ).all()
        )
        for export_id in old_ids:
            _export_file_path(export_id).unlink(missing_ok=True)
        if old_ids:
            db.execute(
                update(TelemetryExport)
                .where(TelemetryExport.id_exportacion.in_(old_ids))
                .values(status="EXPIRED")
            )


class TelemetryExportWorker:
    async def run(self) -> None:
        await asyncio.to_thread(self._recover_interrupted_exports)
        last_cleanup = 0.0
        while True:
            try:
                if time.monotonic() - last_cleanup > 3600:
                    await asyncio.to_thread(_expire_old_exports)
                    last_cleanup = time.monotonic()
                export_id = await asyncio.to_thread(_claim_next_export)
                if export_id is not None:
                    await asyncio.to_thread(_generate_export, export_id)
                    continue
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Error inesperado en el worker de exportaciones")
            await asyncio.sleep(EXPORT_POLL_SECONDS)

    @staticmethod
    def _recover_interrupted_exports() -> None:
        with SessionLocal.begin() as db:
            db.execute(
                update(TelemetryExport)
                .where(TelemetryExport.status == "PROCESSING")
                .values(status="PENDING", started_at=None)
            )


telemetry_export_worker = TelemetryExportWorker()


def main() -> None:
    asyncio.run(telemetry_export_worker.run())


if __name__ == "__main__":
    main()
