class DashboardConfiguration {
  const DashboardConfiguration({
    this.dispositivos = const [],
    this.cards = const [],
    this.charts = const [],
    this.map = const [],
    this.visual = const {},
  });

  final List<Map<String, Object?>> dispositivos;
  final List<Map<String, Object?>> cards;
  final List<Map<String, Object?>> charts;
  final List<Map<String, Object?>> map;
  final Map<String, Object?> visual;

  factory DashboardConfiguration.fromJson(Map<String, Object?> json) =>
      DashboardConfiguration(
        dispositivos: _mapList(json['dispositivos']),
        cards: _mapList(json['cards']),
        charts: _mapList(json['charts']),
        map: _mapList(json['map']),
        visual: Map<String, Object?>.from(
          json['visual'] as Map? ?? const {},
        ),
      );

  Map<String, Object?> toJson() => {
        'dispositivos': dispositivos,
        'cards': cards,
        'charts': charts,
        'map': map,
        'visual': visual,
      };

  DashboardConfiguration copyWith({
    List<Map<String, Object?>>? dispositivos,
    List<Map<String, Object?>>? cards,
    List<Map<String, Object?>>? charts,
    List<Map<String, Object?>>? map,
    Map<String, Object?>? visual,
  }) =>
      DashboardConfiguration(
        dispositivos: dispositivos ?? this.dispositivos,
        cards: cards ?? this.cards,
        charts: charts ?? this.charts,
        map: map ?? this.map,
        visual: visual ?? this.visual,
      );

  static List<Map<String, Object?>> _mapList(Object? value) =>
      (value as List<Object?>? ?? const [])
          .map((item) => Map<String, Object?>.from(item! as Map))
          .toList(growable: false);
}

class IotDashboard {
  const IotDashboard({
    required this.idDashboard,
    required this.idUsuario,
    required this.idAplicacion,
    required this.nombre,
    required this.configuracion,
    required this.fechaCreacion,
    required this.fechaActualizacion,
    this.descripcion,
  });

  final String idDashboard;
  final String idUsuario;
  final String idAplicacion;
  final String nombre;
  final String? descripcion;
  final DashboardConfiguration configuracion;
  final DateTime fechaCreacion;
  final DateTime fechaActualizacion;

  factory IotDashboard.fromJson(Map<String, Object?> json) => IotDashboard(
        idDashboard: json['id_dashboard']! as String,
        idUsuario: json['id_usuario']! as String,
        idAplicacion: json['id_aplicacion']! as String,
        nombre: json['nombre']! as String,
        descripcion: json['descripcion'] as String?,
        configuracion: DashboardConfiguration.fromJson(
          json['configuracion']! as Map<String, Object?>,
        ),
        fechaCreacion: DateTime.parse(json['fecha_creacion']! as String),
        fechaActualizacion:
            DateTime.parse(json['fecha_actualizacion']! as String),
      );

  Map<String, Object?> toSavePayload() => {
        'id_aplicacion': idAplicacion,
        'nombre': nombre,
        'descripcion': descripcion,
        'configuracion': configuracion.toJson(),
      };
}
