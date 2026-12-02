class DeviceTimer {
  const DeviceTimer({
    required this.idTemporizador,
    required this.idDispositivo,
    required this.nombre,
    required this.horaInicio,
    required this.duracionSegundos,
    this.intervalSeconds,
    required this.diasSemana,
    required this.activo,
    required this.estadoSincronizacion,
    this.fechaSincronizacion,
  });

  final String idTemporizador;
  final String idDispositivo;
  final String nombre;
  final String horaInicio;
  final int duracionSegundos;
  final int? intervalSeconds;
  final List<int> diasSemana;
  final bool activo;
  final String estadoSincronizacion;
  final DateTime? fechaSincronizacion;

  factory DeviceTimer.fromJson(Map<String, Object?> json) => DeviceTimer(
        idTemporizador: json['idTemporizador']! as String,
        idDispositivo: json['idDispositivo']! as String,
        nombre: json['nombre']! as String,
        horaInicio: json['horaInicio']! as String,
        duracionSegundos: json['duracionSegundos']! as int,
        intervalSeconds: json['intervalSeconds'] as int?,
        diasSemana: (json['diasSemana']! as List<Object?>).cast<int>(),
        activo: json['activo']! as bool,
        estadoSincronizacion: json['estadoSincronizacion']! as String,
        fechaSincronizacion: json['fechaSincronizacion'] == null
            ? null
            : DateTime.parse(json['fechaSincronizacion']! as String),
      );
}
