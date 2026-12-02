class TelemetryVariable {
  const TelemetryVariable({
    required this.idDispositivo,
    required this.codigoDispositivo,
    required this.nombreDispositivo,
    required this.variable,
    required this.valor,
    required this.fechaMedicion,
    required this.tipoDatos,
  });

  final String idDispositivo;
  final String codigoDispositivo;
  final String nombreDispositivo;
  final String variable;
  final Object? valor;
  final DateTime fechaMedicion;
  final String tipoDatos;

  String get selectionKey => '$idDispositivo::$variable';

  factory TelemetryVariable.fromJson(Map<String, Object?> json) =>
      TelemetryVariable(
        idDispositivo: json['id_dispositivo']! as String,
        codigoDispositivo: json['codigo_dispositivo']! as String,
        nombreDispositivo: json['nombre_dispositivo']! as String,
        variable: json['variable']! as String,
        valor: json['valor'],
        fechaMedicion: DateTime.parse(json['fecha_medicion']! as String),
        tipoDatos: json['tipo_datos']! as String,
      );
}
