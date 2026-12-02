import 'package:coriot_app/models/dashboard.dart';
import 'package:coriot_app/models/telemetry_history.dart';
import 'package:coriot_app/models/telemetry_variable.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('reconstruye toda la configuración JSONB del dashboard', () {
    final source = <String, Object?>{
      'dispositivos': [
        {'id_dispositivo': 'device-1', 'orden': 1}
      ],
      'cards': [
        {
          'titulo': 'Temperature',
          'variable': 'temperature',
          'configuracion': {'unit': '°C'},
          'posicion_x': 0,
          'posicion_y': 0,
          'ancho': 2,
          'alto': 1,
        }
      ],
      'charts': [
        {
          'titulo': 'History',
          'configuracion': {'range': '24h'}
        }
      ],
      'map': const <Map<String, Object?>>[],
      'visual': {'columns': 12, 'gap': 16},
    };

    final configuration = DashboardConfiguration.fromJson(source);
    expect(configuration.toJson(), source);
  });

  test('interpreta una variable medida entregada por la API', () {
    final variable = TelemetryVariable.fromJson({
      'id_dispositivo': 'device-1',
      'codigo_dispositivo': 'NODE-001',
      'nombre_dispositivo': 'Sensor de agua',
      'variable': 'water_ph',
      'valor': 7.21,
      'fecha_medicion': '2026-08-11T23:05:09Z',
      'tipo_datos': 'agua_calidad',
    });

    expect(variable.selectionKey, 'device-1::water_ph');
    expect(variable.valor, 7.21);
    expect(variable.tipoDatos, 'agua_calidad');
  });

  test('interpreta puntos históricos numéricos', () {
    final history = TelemetryHistory.fromJson({
      'variable': 'water_ph',
      'unit': 'pH',
      'range': '24h',
      'points': [
        {'timestamp': '2026-08-12T00:00:00Z', 'value': 7.21},
      ],
    });

    expect(history.unit, 'pH');
    expect(history.points.single.value, 7.21);
    expect(history.points.single.timestamp.isUtc, isTrue);
  });
}
