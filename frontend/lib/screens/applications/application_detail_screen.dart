import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/theme/app_styles.dart';
import '../../models/application.dart';
import '../../models/device.dart';
import '../../state/app_state.dart';

class ApplicationDetailScreen extends StatefulWidget {
  const ApplicationDetailScreen({required this.application, super.key});

  final IotApplication application;

  @override
  State<ApplicationDetailScreen> createState() =>
      _ApplicationDetailScreenState();
}

class _ApplicationDetailScreenState extends State<ApplicationDetailScreen> {
  @override
  void initState() {
    super.initState();
    Future.microtask(() {
      if (mounted) {
        context.read<AppState>().loadDevices(widget.application.idAplicacion);
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final applicationId = widget.application.idAplicacion;
    final allDevices = state.devicesByApplication[applicationId] ?? const [];
    final sensors = allDevices
        .where((device) => device.tipoDispositivo == 'SENSOR')
        .toList(growable: false);
    final actuators = allDevices
        .where((device) => device.tipoDispositivo == 'ACTUADOR')
        .toList(growable: false);
    final loading = state.devicesLoading[applicationId] ?? false;
    final error = state.deviceErrors[applicationId];

    return DefaultTabController(
      length: 2,
      child: Scaffold(
        appBar: AppBar(title: Text(widget.application.nombre)),
        body: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 900),
            child: Padding(
              padding: const EdgeInsets.all(24),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text(
                    widget.application.nombre,
                    style: Theme.of(context).textTheme.headlineMedium,
                  ),
                  if (widget.application.descripcion case final description?
                      when description.isNotEmpty) ...[
                    const SizedBox(height: 8),
                    Text(description),
                  ],
                  const SizedBox(height: 12),
                  Text(
                    'Technical code (read only)',
                    style: Theme.of(context).textTheme.labelLarge,
                  ),
                  const SizedBox(height: 4),
                  SelectableText(
                    widget.application.codigoAplicacion,
                    style: AppTextStyles.technicalCode(context),
                  ),
                  const SizedBox(height: 20),
                  const TabBar(
                    tabs: [
                      Tab(icon: Icon(Icons.sensors), text: 'Devices'),
                      Tab(
                        icon: Icon(Icons.settings_remote),
                        text: 'Actuators',
                      ),
                    ],
                  ),
                  const SizedBox(height: 12),
                  Expanded(
                    child: TabBarView(
                      children: [
                        _DevicesPanel(
                          application: widget.application,
                          devices: sensors,
                          loading: loading,
                          error: error,
                        ),
                        _ActuatorsPanel(
                          application: widget.application,
                          actuators: actuators,
                          loading: loading,
                          error: error,
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _DevicesPanel extends StatelessWidget {
  const _DevicesPanel({
    required this.application,
    required this.devices,
    required this.loading,
    required this.error,
  });

  final IotApplication application;
  final List<Device> devices;
  final bool loading;
  final String? error;

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    return Column(
      children: [
        Align(
          alignment: Alignment.centerRight,
          child: FilledButton.icon(
            onPressed: state.creatingDevice
                ? null
                : () => showDialog<void>(
                      context: context,
                      barrierDismissible: false,
                      builder: (_) =>
                          _CreateDeviceDialog(application: application),
                    ),
            icon: const Icon(Icons.add),
            label: const Text('Add device'),
          ),
        ),
        const SizedBox(height: 12),
        Expanded(
          child: _DeviceList(
            devices: devices,
            loading: loading,
            error: error,
            emptyMessage: 'No devices registered.',
            onRefresh: () => state.loadDevices(application.idAplicacion),
          ),
        ),
      ],
    );
  }
}

class _CreateDeviceDialog extends StatefulWidget {
  const _CreateDeviceDialog({required this.application});

  final IotApplication application;

  @override
  State<_CreateDeviceDialog> createState() => _CreateDeviceDialogState();
}

class _CreateDeviceDialogState extends State<_CreateDeviceDialog> {
  final _formKey = GlobalKey<FormState>();
  final _code = TextEditingController();
  final _name = TextEditingController();
  bool _active = true;
  String? _error;

  @override
  void dispose() {
    _code.dispose();
    _name.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() => _error = null);
    try {
      await context.read<AppState>().createDevice(
        widget.application.idAplicacion,
        {
          'codigoDispositivo': _code.text.trim(),
          'nombre': _name.text.trim(),
          'tipoDispositivo': 'SENSOR',
          'estado': _active,
        },
      );
      if (mounted) Navigator.pop(context);
    } catch (error) {
      if (mounted) setState(() => _error = error.toString());
    }
  }

  @override
  Widget build(BuildContext context) {
    final creating = context.watch<AppState>().creatingDevice;
    return AlertDialog(
      title: const Text('Add device'),
      content: SizedBox(
        width: 460,
        child: Form(
          key: _formKey,
          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                InputDecorator(
                  decoration: const InputDecoration(labelText: 'Application'),
                  child: Text(widget.application.nombre),
                ),
                const SizedBox(height: 12),
                TextFormField(
                  controller: _code,
                  maxLength: 100,
                  decoration: const InputDecoration(
                    labelText: 'Technical code',
                    helperText: 'This code cannot be changed later.',
                  ),
                  validator: (value) => value == null || value.trim().isEmpty
                      ? 'Enter the technical code.'
                      : null,
                ),
                const SizedBox(height: 12),
                TextFormField(
                  controller: _name,
                  maxLength: 100,
                  decoration: const InputDecoration(labelText: 'Name'),
                  validator: (value) => value == null || value.trim().isEmpty
                      ? 'Enter a name.'
                      : null,
                ),
                SwitchListTile(
                  contentPadding: EdgeInsets.zero,
                  title: const Text('Active'),
                  value: _active,
                  onChanged: (value) => setState(() => _active = value),
                ),
                if (_error != null) Text(_error!),
              ],
            ),
          ),
        ),
      ),
      actions: [
        TextButton(
          onPressed: creating ? null : () => Navigator.pop(context),
          child: const Text('Cancel'),
        ),
        FilledButton(
          onPressed: creating ? null : _submit,
          child: creating
              ? const SizedBox.square(
                  dimension: 20,
                  child: CircularProgressIndicator(strokeWidth: 2),
                )
              : const Text('Create'),
        ),
      ],
    );
  }
}

class _DeviceList extends StatelessWidget {
  const _DeviceList({
    required this.devices,
    required this.loading,
    required this.error,
    required this.emptyMessage,
    required this.onRefresh,
  });

  final List<Device> devices;
  final bool loading;
  final String? error;
  final String emptyMessage;
  final Future<void> Function() onRefresh;

  @override
  Widget build(BuildContext context) {
    if (loading && devices.isEmpty) {
      return const Center(child: CircularProgressIndicator());
    }
    if (error != null && devices.isEmpty) {
      return Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(error!, textAlign: TextAlign.center),
            const SizedBox(height: 12),
            OutlinedButton.icon(
              onPressed: onRefresh,
              icon: const Icon(Icons.refresh),
              label: const Text('Retry'),
            ),
          ],
        ),
      );
    }
    if (devices.isEmpty) return Center(child: Text(emptyMessage));
    return RefreshIndicator(
      onRefresh: onRefresh,
      child: ListView.separated(
        physics: const AlwaysScrollableScrollPhysics(),
        itemCount: devices.length,
        separatorBuilder: (_, __) => const SizedBox(height: 8),
        itemBuilder: (context, index) {
          final device = devices[index];
          return Card(
            child: ListTile(
              leading: Icon(
                device.tipoDispositivo == 'ACTUADOR'
                    ? Icons.settings_remote
                    : Icons.sensors,
              ),
              title: Text(device.nombre),
              subtitle: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    device.codigoDispositivo,
                    style: AppTextStyles.technicalCode(context),
                  ),
                  const SizedBox(height: 5),
                  Text(
                    device.lastSeen == null
                        ? 'Last seen: Never'
                        : 'Last seen: ${_formatLastSeen(device.lastSeen!)}',
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                ],
              ),
              trailing: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  _DeviceStatusBadge(device: device),
                  PopupMenuButton<String>(
                    tooltip: 'Device options',
                    onSelected: (action) =>
                        _handleDeviceAction(context, device, action),
                    itemBuilder: (_) => const [
                      PopupMenuItem(value: 'edit', child: Text('Edit')),
                      PopupMenuItem(value: 'delete', child: Text('Delete')),
                    ],
                  ),
                ],
              ),
            ),
          );
        },
      ),
    );
  }

  Future<void> _handleDeviceAction(
    BuildContext context,
    Device device,
    String action,
  ) async {
    final state = context.read<AppState>();
    try {
      if (action == 'edit') {
        await showDialog<void>(
          context: context,
          barrierDismissible: false,
          builder: (_) => _EditDeviceDialog(device: device),
        );
      } else if (action == 'delete') {
        final confirmed = await showDialog<bool>(
              context: context,
              builder: (_) => AlertDialog(
                title: const Text('Delete device?'),
                content: Text(
                  'Delete ${device.nombre}? This action cannot be undone.',
                ),
                actions: [
                  TextButton(
                    onPressed: () => Navigator.pop(context, false),
                    child: const Text('Cancel'),
                  ),
                  FilledButton(
                    onPressed: () => Navigator.pop(context, true),
                    child: const Text('Delete'),
                  ),
                ],
              ),
            ) ??
            false;
        if (confirmed) await state.deleteDevice(device);
      }
    } catch (error) {
      if (context.mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(error.toString())),
        );
      }
    }
  }
}

class _DeviceStatusBadge extends StatelessWidget {
  const _DeviceStatusBadge({required this.device});

  final Device device;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final background = device.isOnline
        ? scheme.primaryContainer
        : scheme.surfaceContainerHighest;
    final foreground =
        device.isOnline ? scheme.onPrimaryContainer : scheme.onSurfaceVariant;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 5),
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(999),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(
            device.isOnline
                ? Icons.cloud_done_outlined
                : Icons.cloud_off_outlined,
            size: 15,
            color: foreground,
          ),
          const SizedBox(width: 4),
          Text(
            device.isOnline ? 'Online' : 'Offline',
            style: Theme.of(context).textTheme.labelSmall?.copyWith(
                  color: foreground,
                  fontWeight: FontWeight.w700,
                ),
          ),
        ],
      ),
    );
  }
}

class _EditDeviceDialog extends StatefulWidget {
  const _EditDeviceDialog({required this.device});

  final Device device;

  @override
  State<_EditDeviceDialog> createState() => _EditDeviceDialogState();
}

class _EditDeviceDialogState extends State<_EditDeviceDialog> {
  final _formKey = GlobalKey<FormState>();
  late final TextEditingController _name =
      TextEditingController(text: widget.device.nombre);
  late String _type = widget.device.tipoDispositivo;
  bool _saving = false;
  String? _error;

  @override
  void dispose() {
    _name.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await context.read<AppState>().updateDevice(
            widget.device,
            _name.text.trim(),
            _type,
          );
      if (mounted) Navigator.pop(context);
    } catch (error) {
      if (mounted) setState(() => _error = error.toString());
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) => AlertDialog(
        title: const Text('Edit device'),
        content: SizedBox(
          width: 440,
          child: Form(
            key: _formKey,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                InputDecorator(
                  decoration: const InputDecoration(
                    labelText: 'Technical code',
                  ),
                  child: Text(
                    widget.device.codigoDispositivo,
                    style: AppTextStyles.technicalCode(context),
                  ),
                ),
                const SizedBox(height: 12),
                TextFormField(
                  controller: _name,
                  maxLength: 100,
                  decoration: const InputDecoration(labelText: 'Name'),
                  validator: (value) => value == null || value.trim().isEmpty
                      ? 'Enter a name.'
                      : null,
                ),
                const SizedBox(height: 12),
                DropdownButtonFormField<String>(
                  initialValue: _type,
                  decoration: const InputDecoration(labelText: 'Type'),
                  items: const [
                    DropdownMenuItem(value: 'SENSOR', child: Text('Device')),
                    DropdownMenuItem(
                      value: 'ACTUADOR',
                      child: Text('Actuator'),
                    ),
                  ],
                  onChanged: (value) => setState(() => _type = value!),
                ),
                if (_error != null) ...[
                  const SizedBox(height: 8),
                  Text(_error!),
                ],
              ],
            ),
          ),
        ),
        actions: [
          TextButton(
            onPressed: _saving ? null : () => Navigator.pop(context),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: _saving ? null : _save,
            child: _saving
                ? const SizedBox.square(
                    dimension: 18,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  )
                : const Text('Save'),
          ),
        ],
      );
}

String _formatLastSeen(DateTime value) {
  final local = value.toLocal();
  String two(int number) => number.toString().padLeft(2, '0');
  return '${local.year}-${two(local.month)}-${two(local.day)} '
      '${two(local.hour)}:${two(local.minute)}';
}

class _ActuatorsPanel extends StatelessWidget {
  const _ActuatorsPanel({
    required this.application,
    required this.actuators,
    required this.loading,
    required this.error,
  });

  final IotApplication application;
  final List<Device> actuators;
  final bool loading;
  final String? error;

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    return Column(
      children: [
        Align(
          alignment: Alignment.centerRight,
          child: FilledButton.icon(
            onPressed: state.creatingActuator
                ? null
                : () => showDialog<void>(
                      context: context,
                      barrierDismissible: false,
                      builder: (_) =>
                          _CreateActuatorDialog(application: application),
                    ),
            icon: const Icon(Icons.add),
            label: const Text('Add actuator'),
          ),
        ),
        const SizedBox(height: 12),
        Expanded(
          child: _DeviceList(
            devices: actuators,
            loading: loading,
            error: error,
            emptyMessage: 'No actuators registered.',
            onRefresh: () => state.loadDevices(application.idAplicacion),
          ),
        ),
      ],
    );
  }
}

class _CreateActuatorDialog extends StatefulWidget {
  const _CreateActuatorDialog({required this.application});

  final IotApplication application;

  @override
  State<_CreateActuatorDialog> createState() => _CreateActuatorDialogState();
}

class _CreateActuatorDialogState extends State<_CreateActuatorDialog> {
  final _formKey = GlobalKey<FormState>();
  final _code = TextEditingController();
  final _name = TextEditingController();
  bool _active = true;
  String? _error;

  @override
  void dispose() {
    _code.dispose();
    _name.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() => _error = null);
    try {
      await context.read<AppState>().createActuator(
        widget.application.idAplicacion,
        {
          'codigoDispositivo': _code.text.trim(),
          'nombre': _name.text.trim(),
          'tipoDispositivo': 'ACTUADOR',
          'estado': _active,
        },
      );
      if (mounted) Navigator.pop(context);
    } catch (error) {
      if (mounted) setState(() => _error = error.toString());
    }
  }

  @override
  Widget build(BuildContext context) {
    final creating = context.watch<AppState>().creatingActuator;
    return AlertDialog(
      title: const Text('Add actuator'),
      content: SizedBox(
        width: 460,
        child: Form(
          key: _formKey,
          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                InputDecorator(
                  decoration: const InputDecoration(labelText: 'Application'),
                  child: Text(widget.application.nombre),
                ),
                const SizedBox(height: 12),
                TextFormField(
                  controller: _code,
                  maxLength: 100,
                  decoration: const InputDecoration(
                    labelText: 'Technical code',
                    helperText: 'This code cannot be changed later.',
                  ),
                  validator: (value) => value == null || value.trim().isEmpty
                      ? 'Enter the technical code.'
                      : null,
                ),
                const SizedBox(height: 12),
                TextFormField(
                  controller: _name,
                  maxLength: 100,
                  decoration: const InputDecoration(labelText: 'Name'),
                  validator: (value) => value == null || value.trim().isEmpty
                      ? 'Enter a name.'
                      : null,
                ),
                SwitchListTile(
                  contentPadding: EdgeInsets.zero,
                  title: const Text('Active'),
                  value: _active,
                  onChanged: (value) => setState(() => _active = value),
                ),
                if (_error != null) Text(_error!),
              ],
            ),
          ),
        ),
      ),
      actions: [
        TextButton(
          onPressed: creating ? null : () => Navigator.pop(context),
          child: const Text('Cancel'),
        ),
        FilledButton(
          onPressed: creating ? null : _submit,
          child: creating
              ? const SizedBox.square(
                  dimension: 20,
                  child: CircularProgressIndicator(strokeWidth: 2),
                )
              : const Text('Create'),
        ),
      ],
    );
  }
}
