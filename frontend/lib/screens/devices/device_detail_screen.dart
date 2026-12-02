import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/theme/app_styles.dart';
import '../../models/device.dart';
import '../../state/app_state.dart';

class DeviceDetailScreen extends StatefulWidget {
  const DeviceDetailScreen({required this.device, super.key});
  final Device device;

  @override
  State<DeviceDetailScreen> createState() => _DeviceDetailScreenState();
}

class _DeviceDetailScreenState extends State<DeviceDetailScreen> {
  late Device _device = widget.device;
  late final TextEditingController _name =
      TextEditingController(text: _device.nombre);
  late String _type = _device.tipoDispositivo;
  bool _saving = false;

  @override
  void dispose() {
    _name.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    final value = _name.text.trim();
    if (value.isEmpty) return;
    setState(() => _saving = true);
    try {
      final updated =
          await context.read<AppState>().updateDevice(_device, value, _type);
      if (mounted) {
        setState(() => _device = updated);
        ScaffoldMessenger.of(context)
            .showSnackBar(const SnackBar(content: Text('Nombre actualizado')));
      }
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Dispositivo')),
      body: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 620),
            child: Card(
              child: Padding(
                padding: const EdgeInsets.all(24),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Row(
                      children: [
                        Icon(
                          _device.isOnline
                              ? Icons.cloud_done_outlined
                              : Icons.cloud_off_outlined,
                        ),
                        const SizedBox(width: 8),
                        Text(_device.isOnline ? 'Online' : 'Offline'),
                      ],
                    ),
                    const SizedBox(height: 8),
                    Text(
                      _device.lastSeen == null
                          ? 'Last seen: Never'
                          : 'Last seen: ${_device.lastSeen!.toLocal()}',
                      style: Theme.of(context).textTheme.bodySmall,
                    ),
                    const SizedBox(height: 24),
                    Text('Código técnico',
                        style: Theme.of(context).textTheme.labelLarge),
                    const SizedBox(height: 6),
                    SelectableText(
                      _device.codigoDispositivo,
                      style: AppTextStyles.technicalCode(context),
                    ),
                    const SizedBox(height: 24),
                    TextField(
                      controller: _name,
                      maxLength: 100,
                      decoration: const InputDecoration(labelText: 'Nombre'),
                    ),
                    const SizedBox(height: 12),
                    DropdownButtonFormField<String>(
                      initialValue: _type,
                      decoration: const InputDecoration(
                        labelText: 'Tipo de dispositivo',
                      ),
                      items: const [
                        DropdownMenuItem(
                          value: 'SENSOR',
                          child: Text('Sensor'),
                        ),
                        DropdownMenuItem(
                          value: 'ACTUADOR',
                          child: Text('Actuador'),
                        ),
                      ],
                      onChanged: (value) => setState(() => _type = value!),
                    ),
                    const SizedBox(height: 12),
                    FilledButton.icon(
                      onPressed: _saving ? null : _save,
                      icon: _saving
                          ? const SizedBox.square(
                              dimension: 18,
                              child: CircularProgressIndicator(strokeWidth: 2))
                          : const Icon(Icons.save_outlined),
                      label: const Text('Guardar nombre'),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
