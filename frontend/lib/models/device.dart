class Device {
  const Device({
    required this.idDispositivo,
    required this.idAplicacion,
    required this.codigoDispositivo,
    required this.nombre,
    required this.tipoDispositivo,
    required this.estado,
    required this.fechaRegistro,
    required this.status,
    this.lastSeen,
  });

  final String idDispositivo;
  final String idAplicacion;
  final String codigoDispositivo;
  final String nombre;
  final String tipoDispositivo;
  final bool estado;
  final DateTime fechaRegistro;
  final DateTime? lastSeen;
  final String status;

  bool get isOnline => status == 'ONLINE';

  factory Device.fromJson(Map<String, Object?> json) => Device(
        idDispositivo: json['idDispositivo']! as String,
        idAplicacion: json['idAplicacion']! as String,
        codigoDispositivo: json['codigoDispositivo']! as String,
        nombre: json['nombre']! as String,
        tipoDispositivo: json['tipoDispositivo']! as String,
        estado: json['estado']! as bool,
        fechaRegistro: DateTime.parse(json['fechaRegistro']! as String),
        lastSeen: json['last_seen'] == null
            ? null
            : DateTime.parse(json['last_seen']! as String),
        status: json['status'] as String? ?? 'OFFLINE',
      );

  Device copyWith({String? nombre, String? tipoDispositivo}) => Device(
        idDispositivo: idDispositivo,
        idAplicacion: idAplicacion,
        codigoDispositivo: codigoDispositivo,
        nombre: nombre ?? this.nombre,
        tipoDispositivo: tipoDispositivo ?? this.tipoDispositivo,
        estado: estado,
        fechaRegistro: fechaRegistro,
        lastSeen: lastSeen,
        status: status,
      );
}
