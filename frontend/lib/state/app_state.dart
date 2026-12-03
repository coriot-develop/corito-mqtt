import 'dart:async';

import 'package:flutter/foundation.dart';

import '../models/application.dart';
import '../models/device.dart';
import '../models/device_timer.dart';
import '../models/dashboard.dart';
import '../models/user.dart';
import '../models/telemetry_variable.dart';
import '../models/telemetry_history.dart';
import '../services/auth_service.dart';
import '../services/iot_service.dart';

class AppState extends ChangeNotifier {
  AppState({required AuthService authService, required IotService iotService})
      : _authService = authService,
        _iotService = iotService;

  final AuthService _authService;
  final IotService _iotService;

  UserProfile? user;
  List<IotApplication> applications = const [];
  final Map<String, List<Device>> devicesByApplication = {};
  final Map<String, List<DeviceTimer>> timersByDevice = {};
  final Map<String, List<TelemetryVariable>> variablesByApplication = {};
  List<IotDashboard> dashboards = const [];
  bool loading = false;
  bool applicationsLoading = false;
  bool creatingApplication = false;
  bool creatingActuator = false;
  bool creatingDevice = false;
  final Map<String, bool> devicesLoading = {};
  final Map<String, String?> deviceErrors = {};
  final Map<String, bool> variablesLoading = {};
  final Map<String, String?> variableErrors = {};
  bool usingFallback = false;
  String? error;
  String? applicationsError;
  bool timersLoading = false;
  bool creatingTimer = false;
  String? timersError;
  bool dashboardsLoading = false;
  bool creatingDashboard = false;
  String? dashboardsError;
  final Map<String, int> _timerRefreshGeneration = {};
  int telemetryConnectionGeneration = 0;

  bool get authenticated => user != null;
  int get deviceCount =>
      devicesByApplication.values.fold(0, (a, b) => a + b.length);

  void markTelemetryConnected() {
    telemetryConnectionGeneration++;
    notifyListeners();
  }

  Future<TelemetryHistory> loadTelemetryHistory({
    required String idAplicacion,
    required String idDispositivo,
    required String variable,
    required String range,
  }) =>
      _iotService.telemetryHistory(
        idAplicacion: idAplicacion,
        idDispositivo: idDispositivo,
        variable: variable,
        range: range,
      );

  Future<Map<String, Object?>> createTelemetryExport(
    String idAplicacion,
    Map<String, Object?> data,
  ) =>
      _iotService.createTelemetryExport(idAplicacion, data);

  Future<Map<String, Object?>> telemetryExport(String idExportacion) =>
      _iotService.telemetryExport(idExportacion);

  Uri telemetryExportDownloadUri(String path) =>
      _iotService.telemetryExportDownloadUri(path);

  Future<bool> login(String correo, String password) async {
    loading = true;
    error = null;
    notifyListeners();
    try {
      final result = await _authService.login(correo, password);
      user = result.user;
      usingFallback = result.fallback;
      await loadApplications();
      return true;
    } catch (exception) {
      error = exception.toString();
      return false;
    } finally {
      loading = false;
      notifyListeners();
    }
  }

  Future<void> loadApplications() async {
    applicationsLoading = true;
    applicationsError = null;
    notifyListeners();
    try {
      final result = await _iotService.applications();
      applications = result.data;
      usingFallback = false;
      await Future.wait(
        applications.map((item) => loadDevices(item.idAplicacion)),
      );
    } catch (exception) {
      applicationsError = exception.toString();
    } finally {
      applicationsLoading = false;
      notifyListeners();
    }
  }

  Future<void> loadDashboards() async {
    dashboardsLoading = true;
    dashboardsError = null;
    notifyListeners();
    try {
      dashboards = await _iotService.dashboards();
    } catch (exception) {
      dashboardsError = exception.toString();
    } finally {
      dashboardsLoading = false;
      notifyListeners();
    }
  }

  Future<IotDashboard> createDashboard(Map<String, Object?> data) async {
    creatingDashboard = true;
    dashboardsError = null;
    notifyListeners();
    try {
      final dashboard = await _iotService.createDashboard(data);
      dashboards = [dashboard, ...dashboards];
      return dashboard;
    } catch (exception) {
      dashboardsError = exception.toString();
      rethrow;
    } finally {
      creatingDashboard = false;
      notifyListeners();
    }
  }

  Future<IotDashboard> updateDashboard(
    IotDashboard dashboard,
    Map<String, Object?> data,
  ) async {
    final updated = await _iotService.updateDashboard(
      dashboard.idDashboard,
      data,
    );
    final items = [...dashboards];
    final index = items.indexWhere(
      (item) => item.idDashboard == dashboard.idDashboard,
    );
    if (index >= 0) items[index] = updated;
    dashboards = items;
    notifyListeners();
    return updated;
  }

  Future<void> deleteDashboard(IotDashboard dashboard) async {
    await _iotService.deleteDashboard(dashboard.idDashboard);
    dashboards = dashboards
        .where((item) => item.idDashboard != dashboard.idDashboard)
        .toList(growable: false);
    notifyListeners();
  }

  Future<void> loadDevices(String idAplicacion) async {
    devicesLoading[idAplicacion] = true;
    deviceErrors[idAplicacion] = null;
    notifyListeners();
    try {
      final result = await _iotService.devices(idAplicacion);
      devicesByApplication[idAplicacion] = result.data;
    } catch (exception) {
      deviceErrors[idAplicacion] = exception.toString();
    } finally {
      devicesLoading[idAplicacion] = false;
      notifyListeners();
    }
  }

  Future<void> loadTelemetryVariables(String idAplicacion) async {
    variablesLoading[idAplicacion] = true;
    variableErrors[idAplicacion] = null;
    notifyListeners();
    try {
      variablesByApplication[idAplicacion] =
          await _iotService.telemetryVariables(idAplicacion);
    } catch (exception) {
      variableErrors[idAplicacion] = exception.toString();
    } finally {
      variablesLoading[idAplicacion] = false;
      notifyListeners();
    }
  }

  void applyTelemetryEvent(Map<String, Object?> event) {
    final applicationId = event['id_aplicacion'] as String?;
    final deviceId = event['id_dispositivo'] as String?;
    final deviceCode = event['device_code'] as String?;
    final dataType = event['tipo_datos'] as String?;
    final timestampValue = event['timestamp'] as String?;
    final rawMeasurements = event['measurements'];
    if (applicationId == null ||
        deviceId == null ||
        deviceCode == null ||
        dataType == null ||
        timestampValue == null ||
        rawMeasurements is! Map) {
      return;
    }
    final timestamp = DateTime.tryParse(timestampValue);
    if (timestamp == null) return;
    final measurements = Map<String, Object?>.from(rawMeasurements);
    final current = [
      ...?variablesByApplication[applicationId],
    ];
    final devices = devicesByApplication[applicationId] ?? const <Device>[];
    var deviceName = deviceCode;
    for (final device in devices) {
      if (device.idDispositivo == deviceId) {
        deviceName = device.nombre;
        break;
      }
    }
    for (final entry in measurements.entries) {
      final updated = TelemetryVariable(
        idDispositivo: deviceId,
        codigoDispositivo: deviceCode,
        nombreDispositivo: deviceName,
        variable: entry.key,
        valor: entry.value,
        fechaMedicion: timestamp,
        tipoDatos: dataType,
      );
      final index = current.indexWhere(
        (item) => item.selectionKey == updated.selectionKey,
      );
      if (index < 0) {
        current.add(updated);
      } else {
        current[index] = updated;
      }
    }
    variablesByApplication[applicationId] = current;
    notifyListeners();
  }

  Future<IotApplication> createApplication(Map<String, Object?> data) async {
    creatingApplication = true;
    applicationsError = null;
    notifyListeners();
    try {
      final result = await _iotService.createApplication(data);
      applications = [result.data, ...applications];
      devicesByApplication[result.data.idAplicacion] = const [];
      return result.data;
    } catch (exception) {
      applicationsError = exception.toString();
      rethrow;
    } finally {
      creatingApplication = false;
      notifyListeners();
    }
  }

  Future<Device> updateDevice(
    Device device,
    String nombre,
    String tipoDispositivo,
  ) async {
    final result =
        await _iotService.renameDevice(device, nombre, tipoDispositivo);
    final list = [...?devicesByApplication[device.idAplicacion]];
    final index =
        list.indexWhere((item) => item.idDispositivo == device.idDispositivo);
    if (index >= 0) list[index] = result.data;
    devicesByApplication[device.idAplicacion] = list;
    usingFallback = usingFallback || result.fallback;
    notifyListeners();
    return result.data;
  }

  Future<void> deleteDevice(Device device) async {
    await _iotService.deleteDevice(device);
    devicesByApplication[device.idAplicacion] = [
      ...?devicesByApplication[device.idAplicacion],
    ]..removeWhere(
        (item) => item.idDispositivo == device.idDispositivo,
      );
    timersByDevice.remove(device.idDispositivo);
    notifyListeners();
  }

  Future<Device> createActuator(
    String idAplicacion,
    Map<String, Object?> data,
  ) async {
    creatingActuator = true;
    deviceErrors[idAplicacion] = null;
    notifyListeners();
    try {
      final actuator = await _iotService.createActuator(idAplicacion, data);
      devicesByApplication[idAplicacion] = [
        actuator,
        ...?devicesByApplication[idAplicacion],
      ];
      return actuator;
    } catch (exception) {
      deviceErrors[idAplicacion] = exception.toString();
      rethrow;
    } finally {
      creatingActuator = false;
      notifyListeners();
    }
  }

  Future<Device> createDevice(
    String idAplicacion,
    Map<String, Object?> data,
  ) async {
    creatingDevice = true;
    deviceErrors[idAplicacion] = null;
    notifyListeners();
    try {
      final device = await _iotService.createDevice(idAplicacion, data);
      devicesByApplication[idAplicacion] = [
        device,
        ...?devicesByApplication[idAplicacion],
      ];
      return device;
    } catch (exception) {
      deviceErrors[idAplicacion] = exception.toString();
      rethrow;
    } finally {
      creatingDevice = false;
      notifyListeners();
    }
  }

  Future<void> loadTimers() async {
    timersLoading = true;
    timersError = null;
    notifyListeners();
    try {
      final devices = devicesByApplication.values.expand((items) => items);
      await Future.wait(devices.map((device) async {
        timersByDevice[device.idDispositivo] =
            await _iotService.timers(device.idDispositivo);
      }));
    } catch (exception) {
      timersError = exception.toString();
    } finally {
      timersLoading = false;
      notifyListeners();
    }
  }

  Future<DeviceTimer> createTimer(
    String idDispositivo,
    Map<String, Object?> data,
  ) async {
    creatingTimer = true;
    timersError = null;
    notifyListeners();
    try {
      final timer = await _iotService.createTimer(idDispositivo, data);
      timersByDevice[idDispositivo] = [
        timer,
        ...?timersByDevice[idDispositivo],
      ];
      _scheduleTimerRefresh(timer);
      return timer;
    } catch (exception) {
      timersError = exception.toString();
      rethrow;
    } finally {
      creatingTimer = false;
      notifyListeners();
    }
  }

  void _replaceTimer(DeviceTimer timer) {
    final list = [...?timersByDevice[timer.idDispositivo]];
    final index = list.indexWhere(
      (item) => item.idTemporizador == timer.idTemporizador,
    );
    if (index >= 0) list[index] = timer;
    timersByDevice[timer.idDispositivo] = list;
  }

  void _scheduleTimerRefresh(DeviceTimer timer) {
    final deviceId = timer.idDispositivo;
    final timerId = timer.idTemporizador;
    final generation = (_timerRefreshGeneration[timerId] ?? 0) + 1;
    _timerRefreshGeneration[timerId] = generation;
    unawaited(_refreshTimerUntilSettled(deviceId, timerId, generation));
  }

  Future<void> _refreshTimerUntilSettled(
    String deviceId,
    String timerId,
    int generation,
  ) async {
    const delays = [
      Duration(seconds: 1),
      Duration(seconds: 2),
      Duration(seconds: 4),
      Duration(seconds: 8),
    ];
    for (final delay in delays) {
      await Future<void>.delayed(delay);
      if (_timerRefreshGeneration[timerId] != generation || user == null) {
        return;
      }
      try {
        final refreshed = await _iotService.timers(deviceId);
        if (_timerRefreshGeneration[timerId] != generation) return;
        timersByDevice[deviceId] = refreshed;
        notifyListeners();
        final timer = refreshed
            .where((item) => item.idTemporizador == timerId)
            .firstOrNull;
        if (timer == null || timer.estadoSincronizacion != 'PENDING') {
          _timerRefreshGeneration.remove(timerId);
          return;
        }
      } catch (_) {
        // Conserva el estado visible y reintenta únicamente dentro de esta ventana acotada.
      }
    }
    _timerRefreshGeneration.remove(timerId);
  }

  Future<DeviceTimer> updateTimer(
    DeviceTimer timer,
    Map<String, Object?> data,
  ) async {
    final updated = await _iotService.updateTimer(timer, data);
    _replaceTimer(updated);
    _scheduleTimerRefresh(updated);
    notifyListeners();
    return updated;
  }

  Future<void> deleteTimer(DeviceTimer timer) async {
    await _iotService.deleteTimer(timer);
    _timerRefreshGeneration.remove(timer.idTemporizador);
    timersByDevice[timer.idDispositivo] = [
      ...?timersByDevice[timer.idDispositivo],
    ]..removeWhere(
        (item) => item.idTemporizador == timer.idTemporizador,
      );
    notifyListeners();
  }

  Future<DeviceTimer> retryTimer(DeviceTimer timer) async {
    final updated = await _iotService.retryTimer(timer);
    _replaceTimer(updated);
    _scheduleTimerRefresh(updated);
    notifyListeners();
    return updated;
  }

  void logout() {
    _authService.logout();
    user = null;
    applications = const [];
    devicesByApplication.clear();
    timersByDevice.clear();
    variablesByApplication.clear();
    dashboards = const [];
    _timerRefreshGeneration.clear();
    devicesLoading.clear();
    deviceErrors.clear();
    variablesLoading.clear();
    variableErrors.clear();
    usingFallback = false;
    applicationsError = null;
    dashboardsError = null;
    notifyListeners();
  }
}
