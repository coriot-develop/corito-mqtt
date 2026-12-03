import '../core/http/api_client.dart';
import '../models/application.dart';
import '../models/device.dart';
import '../models/device_timer.dart';
import '../models/dashboard.dart';
import '../models/telemetry_variable.dart';
import '../models/telemetry_history.dart';

class IotService {
  IotService(this._api);

  final ApiClient _api;

  Future<List<IotDashboard>> dashboards() async {
    final json = await _api.get('/dashboards') as List<Object?>;
    return json
        .cast<Map<String, Object?>>()
        .map(IotDashboard.fromJson)
        .toList(growable: false);
  }

  Future<IotDashboard> dashboard(String idDashboard) async {
    final json = await _api.get('/dashboards/$idDashboard');
    return IotDashboard.fromJson(json! as Map<String, Object?>);
  }

  Future<IotDashboard> createDashboard(Map<String, Object?> data) async {
    final json = await _api.post('/dashboards', data);
    return IotDashboard.fromJson(json! as Map<String, Object?>);
  }

  Future<IotDashboard> updateDashboard(
    String idDashboard,
    Map<String, Object?> data,
  ) async {
    final json = await _api.patch('/dashboards/$idDashboard', data);
    return IotDashboard.fromJson(json! as Map<String, Object?>);
  }

  Future<void> deleteDashboard(String idDashboard) async {
    await _api.delete('/dashboards/$idDashboard');
  }

  Future<({List<IotApplication> data, bool fallback})> applications() async {
    final json = await _api.get('/aplicaciones') as List<Object?>;
    return (
      data: json
          .cast<Map<String, Object?>>()
          .map(IotApplication.fromJson)
          .toList(growable: false),
      fallback: false,
    );
  }

  Future<({IotApplication data, bool fallback})> createApplication(
    Map<String, Object?> data,
  ) async {
    final json = await _api.post('/aplicaciones', data);
    return (
      data: IotApplication.fromJson(json! as Map<String, Object?>),
      fallback: false,
    );
  }

  Future<({List<Device> data, bool fallback})> devices(
    String idAplicacion,
  ) async {
    final json = await _api.get(
      '/aplicaciones/$idAplicacion/dispositivos',
    ) as List<Object?>;
    return (
      data: json
          .cast<Map<String, Object?>>()
          .map(Device.fromJson)
          .toList(growable: false),
      fallback: false,
    );
  }

  Future<List<TelemetryVariable>> telemetryVariables(
    String idAplicacion,
  ) async {
    final json = await _api.get(
      '/aplicaciones/$idAplicacion/variables',
    ) as List<Object?>;
    return json
        .cast<Map<String, Object?>>()
        .map(TelemetryVariable.fromJson)
        .toList(growable: false);
  }

  Future<TelemetryHistory> telemetryHistory({
    required String idAplicacion,
    required String idDispositivo,
    required String variable,
    required String range,
  }) async {
    final query = Uri(
      queryParameters: {
        'id_aplicacion': idAplicacion,
        'id_dispositivo': idDispositivo,
        'variable': variable,
        'range': range,
      },
    ).query;
    final json = await _api.get('/telemetria/historico?$query');
    return TelemetryHistory.fromJson(json! as Map<String, Object?>);
  }

  Future<Map<String, Object?>> createTelemetryExport(
    String idAplicacion,
    Map<String, Object?> data,
  ) async {
    final json = await _api.post(
      '/telemetria/aplicaciones/$idAplicacion/exportaciones',
      data,
    );
    return Map<String, Object?>.from(json! as Map);
  }

  Future<Map<String, Object?>> telemetryExport(String idExportacion) async {
    final json = await _api.get('/telemetria/exportaciones/$idExportacion');
    return Map<String, Object?>.from(json! as Map);
  }

  Uri telemetryExportDownloadUri(String path) => _api.resolveUri(path);

  Future<Device> createActuator(
    String idAplicacion,
    Map<String, Object?> data,
  ) async {
    final json = await _api.post(
      '/aplicaciones/$idAplicacion/dispositivos',
      data,
    );
    return Device.fromJson(json! as Map<String, Object?>);
  }

  Future<Device> createDevice(
    String idAplicacion,
    Map<String, Object?> data,
  ) =>
      createActuator(idAplicacion, data);

  Future<({Device data, bool fallback})> renameDevice(
    Device device,
    String nombre,
    String tipoDispositivo,
  ) async {
    final json = await _api.patch(
      '/dispositivos/${device.idDispositivo}',
      {'nombre': nombre, 'tipoDispositivo': tipoDispositivo},
    );
    return (
      data: Device.fromJson(json! as Map<String, Object?>),
      fallback: false,
    );
  }

  Future<void> deleteDevice(Device device) async {
    await _api.delete('/dispositivos/${device.idDispositivo}');
  }

  Future<List<DeviceTimer>> timers(String idDispositivo) async {
    final json = await _api.get(
      '/dispositivos/$idDispositivo/temporizadores',
    ) as List<Object?>;
    return json
        .cast<Map<String, Object?>>()
        .map(DeviceTimer.fromJson)
        .toList(growable: false);
  }

  Future<DeviceTimer> createTimer(
    String idDispositivo,
    Map<String, Object?> data,
  ) async {
    final json = await _api.post(
      '/dispositivos/$idDispositivo/temporizadores',
      data,
    );
    return DeviceTimer.fromJson(json! as Map<String, Object?>);
  }

  Future<DeviceTimer> updateTimer(
    DeviceTimer timer,
    Map<String, Object?> data,
  ) async {
    final json = await _api.patch(
      '/dispositivos/${timer.idDispositivo}/temporizadores/${timer.idTemporizador}',
      data,
    );
    return DeviceTimer.fromJson(json! as Map<String, Object?>);
  }

  Future<void> deleteTimer(DeviceTimer timer) async {
    await _api.delete(
      '/dispositivos/${timer.idDispositivo}/temporizadores/${timer.idTemporizador}',
    );
  }

  Future<DeviceTimer> retryTimer(DeviceTimer timer) async {
    final json = await _api.post(
      '/dispositivos/${timer.idDispositivo}/temporizadores/${timer.idTemporizador}/retry',
      const {},
    );
    return DeviceTimer.fromJson(json! as Map<String, Object?>);
  }
}
