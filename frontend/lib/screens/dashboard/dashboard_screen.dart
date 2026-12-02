import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';

import '../../models/application.dart';
import '../../models/dashboard.dart';
import '../../models/device.dart';
import '../../state/app_state.dart';
import '../../widgets/page_frame.dart';

class DashboardScreen extends StatefulWidget {
  const DashboardScreen({super.key});

  @override
  State<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends State<DashboardScreen> {
  @override
  void initState() {
    super.initState();
    Future.microtask(() {
      if (mounted) context.read<AppState>().loadDashboards();
    });
  }

  Future<void> _create() async {
    final state = context.read<AppState>();
    final dashboard = await showDialog<IotDashboard>(
      context: context,
      barrierDismissible: false,
      builder: (_) => _CreateDashboardDialog(
        applications: state.applications,
      ),
    );
    if (dashboard != null && mounted) {
      context.push('/dashboard/${dashboard.idDashboard}', extra: dashboard);
    }
  }

  Future<void> _edit(IotDashboard dashboard) async {
    await showDialog<void>(
      context: context,
      builder: (_) => _EditDashboardDialog(dashboard: dashboard),
    );
  }

  Future<void> _showDashboardOptions(IotDashboard dashboard) async {
    final action = await showModalBottomSheet<String>(
      context: context,
      showDragHandle: true,
      builder: (sheetContext) => SafeArea(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            ListTile(
              leading: const Icon(Icons.edit_outlined),
              title: const Text('Edit'),
              onTap: () => Navigator.pop(sheetContext, 'edit'),
            ),
            ListTile(
              leading: const Icon(Icons.delete_outline),
              title: const Text('Delete'),
              onTap: () => Navigator.pop(sheetContext, 'delete'),
            ),
            const SizedBox(height: 8),
          ],
        ),
      ),
    );
    if (!mounted || action == null) return;
    await WidgetsBinding.instance.endOfFrame;
    if (!mounted) return;
    if (action == 'edit') {
      await _edit(dashboard);
    } else if (action == 'delete') {
      await _delete(dashboard);
    }
  }

  Future<void> _delete(IotDashboard dashboard) async {
    final confirmed = await showDialog<bool>(
          context: context,
          builder: (dialogContext) => AlertDialog(
            title: const Text('Delete dashboard?'),
            content: Text(
              'Delete "${dashboard.nombre}"? This action cannot be undone.',
            ),
            actions: [
              TextButton(
                onPressed: () => Navigator.pop(dialogContext, false),
                child: const Text('Cancel'),
              ),
              FilledButton(
                onPressed: () => Navigator.pop(dialogContext, true),
                child: const Text('Delete'),
              ),
            ],
          ),
        ) ??
        false;
    if (!confirmed || !mounted) return;
    try {
      await context.read<AppState>().deleteDashboard(dashboard);
    } catch (error) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(error.toString())),
        );
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    return PageFrame(
      title: 'Dashboard',
      actions: [
        FilledButton.icon(
          onPressed: state.creatingDashboard ? null : _create,
          icon: const Icon(Icons.add),
          label: const Text('Create dashboard'),
        ),
      ],
      child: _content(state),
    );
  }

  Widget _content(AppState state) {
    if (state.dashboardsLoading && state.dashboards.isEmpty) {
      return const Center(child: CircularProgressIndicator());
    }
    if (state.dashboardsError != null && state.dashboards.isEmpty) {
      return _DashboardEmpty(
        icon: Icons.error_outline,
        title: state.dashboardsError!,
        action: OutlinedButton.icon(
          onPressed: state.loadDashboards,
          icon: const Icon(Icons.refresh),
          label: const Text('Retry'),
        ),
      );
    }
    if (state.dashboards.isEmpty) {
      return _DashboardEmpty(
        icon: Icons.dashboard_customize_outlined,
        title: 'No dashboards yet',
        subtitle: 'Create one to organize devices and visualizations.',
        action: FilledButton.icon(
          onPressed: _create,
          icon: const Icon(Icons.add),
          label: const Text('Create dashboard'),
        ),
      );
    }
    return RefreshIndicator(
      onRefresh: state.loadDashboards,
      child: LayoutBuilder(
        builder: (context, constraints) {
          final columns = constraints.maxWidth >= 900
              ? 3
              : constraints.maxWidth >= 560
                  ? 2
                  : 1;
          return GridView.builder(
            physics: const AlwaysScrollableScrollPhysics(),
            gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
              crossAxisCount: columns,
              mainAxisSpacing: 12,
              crossAxisSpacing: 12,
              childAspectRatio: columns == 1 ? 2.4 : 1.8,
            ),
            itemCount: state.dashboards.length,
            itemBuilder: (context, index) {
              final dashboard = state.dashboards[index];
              final devices = dashboard.configuracion.dispositivos.length;
              return Card(
                clipBehavior: Clip.antiAlias,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Padding(
                      padding: const EdgeInsets.fromLTRB(16, 8, 6, 0),
                      child: Row(
                        children: [
                          const Icon(Icons.dashboard_outlined),
                          const Spacer(),
                          IconButton(
                            tooltip: 'Dashboard options',
                            icon: const Icon(Icons.more_vert),
                            onPressed: () => _showDashboardOptions(dashboard),
                          ),
                        ],
                      ),
                    ),
                    Expanded(
                      child: InkWell(
                        onTap: () => context.push(
                          '/dashboard/${dashboard.idDashboard}',
                          extra: dashboard,
                        ),
                        child: Padding(
                          padding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            mainAxisAlignment: MainAxisAlignment.end,
                            children: [
                              Text(
                                dashboard.nombre,
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                                style: Theme.of(context).textTheme.titleMedium,
                              ),
                              if (dashboard.descripcion case final description?
                                  when description.isNotEmpty)
                                Text(
                                  description,
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                ),
                              const SizedBox(height: 6),
                              Text(
                                '$devices selected device${devices == 1 ? '' : 's'}',
                              ),
                            ],
                          ),
                        ),
                      ),
                    ),
                  ],
                ),
              );
            },
          );
        },
      ),
    );
  }
}

class _EditDashboardDialog extends StatefulWidget {
  const _EditDashboardDialog({required this.dashboard});

  final IotDashboard dashboard;

  @override
  State<_EditDashboardDialog> createState() => _EditDashboardDialogState();
}

class _EditDashboardDialogState extends State<_EditDashboardDialog> {
  final _formKey = GlobalKey<FormState>();
  late final TextEditingController _name =
      TextEditingController(text: widget.dashboard.nombre);
  late final TextEditingController _description =
      TextEditingController(text: widget.dashboard.descripcion ?? '');
  bool _saving = false;
  String? _error;

  @override
  void dispose() {
    _name.dispose();
    _description.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await context.read<AppState>().updateDashboard(widget.dashboard, {
        'nombre': _name.text.trim(),
        'descripcion':
            _description.text.trim().isEmpty ? null : _description.text.trim(),
      });
      if (mounted) Navigator.pop(context);
    } catch (error) {
      if (mounted) setState(() => _error = error.toString());
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) => AlertDialog(
        title: const Text('Edit dashboard'),
        content: SizedBox(
          width: 480,
          child: Form(
            key: _formKey,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                TextFormField(
                  controller: _name,
                  maxLength: 100,
                  decoration: const InputDecoration(labelText: 'Name'),
                  validator: (value) => value == null || value.trim().isEmpty
                      ? 'Enter a dashboard name.'
                      : null,
                ),
                const SizedBox(height: 12),
                TextFormField(
                  controller: _description,
                  maxLength: 255,
                  decoration: const InputDecoration(
                    labelText: 'Description (optional)',
                  ),
                ),
                if (_error != null) Text(_error!),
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
            onPressed: _saving ? null : _submit,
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

class _CreateDashboardDialog extends StatefulWidget {
  const _CreateDashboardDialog({required this.applications});

  final List<IotApplication> applications;

  @override
  State<_CreateDashboardDialog> createState() => _CreateDashboardDialogState();
}

class _CreateDashboardDialogState extends State<_CreateDashboardDialog> {
  final _formKey = GlobalKey<FormState>();
  final _name = TextEditingController();
  final _description = TextEditingController();
  String? _selectedDeviceId;
  String? _applicationId;
  String? _error;

  @override
  void dispose() {
    _name.dispose();
    _description.dispose();
    super.dispose();
  }

  Future<void> _selectApplication(String? value) async {
    setState(() {
      _applicationId = value;
      _selectedDeviceId = null;
      _error = null;
    });
    if (value != null) await context.read<AppState>().loadDevices(value);
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    if (_selectedDeviceId == null) {
      setState(() => _error = 'Select a device.');
      return;
    }
    setState(() => _error = null);
    try {
      final dashboard = await context.read<AppState>().createDashboard({
        'id_aplicacion': _applicationId,
        'nombre': _name.text.trim(),
        'descripcion':
            _description.text.trim().isEmpty ? null : _description.text.trim(),
        'configuracion': {
          'dispositivos': [
            {
              'id_dispositivo': _selectedDeviceId,
              'orden': 1,
            },
          ],
          'cards': <Object?>[],
          'charts': <Object?>[],
          'map': <Object?>[],
          'visual': <String, Object?>{},
        },
      });
      if (mounted) Navigator.pop(context, dashboard);
    } catch (error) {
      if (mounted) setState(() => _error = error.toString());
    }
  }

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final devices = _applicationId == null
        ? const <Device>[]
        : (state.devicesByApplication[_applicationId] ?? const <Device>[])
            .where((device) => device.tipoDispositivo == 'SENSOR')
            .toList(growable: false);
    final loadingDevices = _applicationId != null &&
        (state.devicesLoading[_applicationId] ?? false);
    return AlertDialog(
      title: const Text('Create dashboard'),
      content: SizedBox(
        width: 520,
        child: Form(
          key: _formKey,
          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                TextFormField(
                  controller: _name,
                  maxLength: 100,
                  decoration: const InputDecoration(labelText: 'Name'),
                  validator: (value) => value == null || value.trim().isEmpty
                      ? 'Enter a dashboard name.'
                      : null,
                ),
                const SizedBox(height: 12),
                TextFormField(
                  controller: _description,
                  maxLength: 255,
                  decoration: const InputDecoration(
                    labelText: 'Description (optional)',
                  ),
                ),
                const SizedBox(height: 12),
                DropdownButtonFormField<String>(
                  initialValue: _applicationId,
                  decoration: const InputDecoration(labelText: 'Application'),
                  items: widget.applications
                      .map(
                        (application) => DropdownMenuItem(
                          value: application.idAplicacion,
                          child: Text(application.nombre),
                        ),
                      )
                      .toList(),
                  onChanged: _selectApplication,
                  validator: (value) =>
                      value == null ? 'Select an application.' : null,
                ),
                const SizedBox(height: 16),
                Text(
                  'Device',
                  style: Theme.of(context).textTheme.titleSmall,
                ),
                const SizedBox(height: 6),
                if (_applicationId == null)
                  const Text('Select an application to load its devices.')
                else if (loadingDevices)
                  const Center(child: CircularProgressIndicator())
                else if (devices.isEmpty)
                  const Text('This application has no sensor devices.')
                else
                  DropdownButtonFormField<String>(
                    initialValue: _selectedDeviceId,
                    decoration: const InputDecoration(
                      labelText: 'Device',
                    ),
                    items: devices
                        .map(
                          (device) => DropdownMenuItem(
                            value: device.idDispositivo,
                            child: Text(device.nombre),
                          ),
                        )
                        .toList(growable: false),
                    onChanged: (value) =>
                        setState(() => _selectedDeviceId = value),
                    validator: (value) =>
                        value == null ? 'Select a device.' : null,
                  ),
                if (_error != null) ...[
                  const SizedBox(height: 8),
                  Text(_error!),
                ],
              ],
            ),
          ),
        ),
      ),
      actions: [
        TextButton(
          onPressed:
              state.creatingDashboard ? null : () => Navigator.pop(context),
          child: const Text('Cancel'),
        ),
        FilledButton(
          onPressed: state.creatingDashboard ? null : _submit,
          child: state.creatingDashboard
              ? const SizedBox.square(
                  dimension: 18,
                  child: CircularProgressIndicator(strokeWidth: 2),
                )
              : const Text('Create'),
        ),
      ],
    );
  }
}

class _DashboardEmpty extends StatelessWidget {
  const _DashboardEmpty({
    required this.icon,
    required this.title,
    required this.action,
    this.subtitle,
  });

  final IconData icon;
  final String title;
  final String? subtitle;
  final Widget action;

  @override
  Widget build(BuildContext context) => Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, size: 56),
            const SizedBox(height: 14),
            Text(title, textAlign: TextAlign.center),
            if (subtitle != null) ...[
              const SizedBox(height: 6),
              Text(subtitle!, textAlign: TextAlign.center),
            ],
            const SizedBox(height: 16),
            action,
          ],
        ),
      );
}
