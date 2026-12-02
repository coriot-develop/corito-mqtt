from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.schemas.dashboard import DashboardConfiguration, DashboardCreate


def test_configuracion_dashboard_valida_y_reconstruible():
    device_id = uuid4()
    configuracion = DashboardConfiguration.model_validate(
        {
            "dispositivos": [{"id_dispositivo": str(device_id), "orden": 1}],
            "cards": [
                {
                    "id_dispositivo": str(device_id),
                    "titulo": "Temperatura",
                    "variable": "temperature",
                    "configuracion": {"unit": "°C"},
                    "ancho": 2,
                    "alto": 1,
                }
            ],
            "charts": [],
            "map": [],
            "visual": {"columns": 12, "theme": "light"},
        }
    )
    serialized = configuracion.model_dump(mode="json")
    assert DashboardConfiguration.model_validate(serialized) == configuracion
    assert configuracion.ids_dispositivos() == {device_id}


def test_configuracion_rechaza_dispositivos_duplicados_y_campos_desconocidos():
    device_id = uuid4()
    with pytest.raises(ValidationError):
        DashboardConfiguration.model_validate(
            {
                "dispositivos": [
                    {"id_dispositivo": str(device_id)},
                    {"id_dispositivo": str(device_id)},
                ]
            }
        )
    with pytest.raises(ValidationError):
        DashboardCreate.model_validate(
            {
                "id_aplicacion": str(uuid4()),
                "nombre": "Dashboard",
                "configuracion": {"telemetria": []},
            }
        )
