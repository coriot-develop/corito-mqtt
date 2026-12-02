class IotApplication {
  const IotApplication({
    required this.idAplicacion,
    required this.codigoAplicacion,
    required this.nombre,
    required this.estado,
    required this.timezone,
    required this.fechaCreacion,
    required this.status,
    this.descripcion,
    this.lastSeen,
  });

  final String idAplicacion;
  final String codigoAplicacion;
  final String nombre;
  final String? descripcion;
  final bool estado;
  final String timezone;
  final DateTime fechaCreacion;
  final DateTime? lastSeen;
  final String status;

  bool get isOnline => status == 'ONLINE';

  factory IotApplication.fromJson(Map<String, Object?> json) => IotApplication(
        idAplicacion: json['idAplicacion']! as String,
        codigoAplicacion: json['codigoAplicacion']! as String,
        nombre: json['nombre']! as String,
        descripcion: json['descripcion'] as String?,
        estado: json['estado']! as bool,
        timezone: json['timezone']! as String,
        fechaCreacion: DateTime.parse(json['fechaCreacion']! as String),
        lastSeen: json['last_seen'] == null
            ? null
            : DateTime.parse(json['last_seen']! as String),
        status: json['status'] as String? ?? 'OFFLINE',
      );
}
