from app.services.telemetry_query import (
    RANGOS_HISTORICOS,
    construir_consulta_historica,
    construir_consulta_variables,
)


def test_consulta_variables_filtra_aplicacion_y_ultimo_valor():
    query = construir_consulta_variables('APP"SEGURA')

    assert 'r["codigo_aplicacion"] == "APP\\"SEGURA"' in query
    assert 'group(columns: ["device_code", "_field", "tipo_datos"])' in query
    assert "|> last()" in query
    assert "|> keep(" in query
    assert "stop: now()" in query


def test_consulta_historica_filtra_serie_y_agrega_resolucion():
    query = construir_consulta_historica(
        "APP-01", "4ecce6f8-a274-49ca-adde-b014c939237c", "water_ph", "24h"
    )

    assert '|> range(start: -24h)' in query
    assert 'r["codigo_aplicacion"] == "APP-01"' in query
    assert 'r["id_dispositivo"] == "4ecce6f8-a274-49ca-adde-b014c939237c"' in query
    assert 'r["_field"] == "water_ph"' in query
    assert "aggregateWindow(every: 2m, fn: mean, createEmpty: false)" in query


def test_resoluciones_historicas_limitan_buckets_a_mil():
    milliseconds = {
        "1m": 60_000,
        "5m": 300_000,
        "15m": 900_000,
        "30m": 1_800_000,
        "1h": 3_600_000,
        "3h": 10_800_000,
        "6h": 21_600_000,
        "12h": 43_200_000,
        "24h": 86_400_000,
        "7d": 604_800_000,
        "30d": 2_592_000_000,
    }
    window_ms = {
        "100ms": 100,
        "500ms": 500,
        "1s": 1_000,
        "2s": 2_000,
        "5s": 5_000,
        "15s": 15_000,
        "30s": 30_000,
        "1m": 60_000,
        "2m": 120_000,
        "15m": 900_000,
        "1h": 3_600_000,
    }

    for range_name, (_, window) in RANGOS_HISTORICOS.items():
        buckets = milliseconds[range_name] / window_ms[window]
        assert 300 <= buckets <= 1_000
