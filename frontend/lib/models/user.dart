class UserProfile {
  const UserProfile({
    required this.idUsuario,
    required this.nombre,
    required this.usuario,
    required this.estado,
    required this.fechaCreacion,
  });

  final String idUsuario;
  final String nombre;
  final String usuario;
  final bool estado;
  final DateTime fechaCreacion;

  factory UserProfile.fromJson(Map<String, Object?> json) => UserProfile(
        idUsuario: json['idUsuario']! as String,
        nombre: json['nombre']! as String,
        usuario: json['usuario']! as String,
        estado: json['estado']! as bool,
        fechaCreacion: DateTime.parse(json['fechaCreacion']! as String),
      );
}
