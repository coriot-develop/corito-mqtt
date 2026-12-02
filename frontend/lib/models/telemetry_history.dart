class TelemetryPoint {
  const TelemetryPoint({required this.timestamp, required this.value});

  final DateTime timestamp;
  final double value;

  factory TelemetryPoint.fromJson(Map<String, Object?> json) => TelemetryPoint(
        timestamp: DateTime.parse(json['timestamp']! as String),
        value: (json['value']! as num).toDouble(),
      );
}

class TelemetryHistory {
  const TelemetryHistory({
    required this.variable,
    required this.range,
    required this.points,
    this.unit,
  });

  final String variable;
  final String? unit;
  final String range;
  final List<TelemetryPoint> points;

  factory TelemetryHistory.fromJson(Map<String, Object?> json) =>
      TelemetryHistory(
        variable: json['variable']! as String,
        unit: json['unit'] as String?,
        range: json['range']! as String,
        points: (json['points']! as List<Object?>)
            .cast<Map<String, Object?>>()
            .map(TelemetryPoint.fromJson)
            .toList(growable: false),
      );
}
