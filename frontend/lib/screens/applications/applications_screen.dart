import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';

import '../../core/theme/app_styles.dart';
import '../../models/application.dart';
import '../../models/device.dart';
import '../../state/app_state.dart';
import '../../widgets/page_frame.dart';

class ApplicationsScreen extends StatefulWidget {
  const ApplicationsScreen({super.key});

  @override
  State<ApplicationsScreen> createState() => _ApplicationsScreenState();
}

class _ApplicationsScreenState extends State<ApplicationsScreen> {
  @override
  void initState() {
    super.initState();
    Future.microtask(() {
      if (!mounted) return;
      final state = context.read<AppState>();
      if (state.applications.isEmpty && !state.applicationsLoading) {
        state.loadApplications();
      }
    });
  }

  Future<void> _create() async {
    final application = await showDialog<IotApplication>(
      context: context,
      barrierDismissible: false,
      builder: (_) => const _CreateApplicationDialog(),
    );
    if (application == null || !mounted) return;
    await showDialog<void>(
      context: context,
      builder: (_) => _ApplicationCreatedDialog(application: application),
    );
  }

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    return PageFrame(
      title: 'Apps',
      actions: [
        IconButton(
          onPressed: state.creatingApplication ? null : _create,
          icon: const Icon(Icons.add),
          tooltip: 'Create application',
        ),
      ],
      child: _content(state),
    );
  }

  Widget _content(AppState state) {
    if (state.applicationsLoading && state.applications.isEmpty) {
      return const Center(child: CircularProgressIndicator());
    }
    if (state.applicationsError != null && state.applications.isEmpty) {
      return _ErrorState(
        message: state.applicationsError!,
        onRetry: state.loadApplications,
      );
    }
    if (state.applications.isEmpty) {
      return Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(Icons.apps_outlined, size: 56),
            const SizedBox(height: 16),
            const Text('No hay aplicaciones registradas.'),
            const SizedBox(height: 16),
            FilledButton.icon(
              onPressed: _create,
              icon: const Icon(Icons.add),
              label: const Text('Crear primera aplicación'),
            ),
          ],
        ),
      );
    }
    return RefreshIndicator(
      onRefresh: state.loadApplications,
      child: ListView.separated(
        physics: const AlwaysScrollableScrollPhysics(),
        itemCount: state.applications.length +
            (state.applicationsError == null ? 0 : 1),
        separatorBuilder: (_, __) => const SizedBox(height: 8),
        itemBuilder: (context, index) {
          if (index == 0 && state.applicationsError != null) {
            return Card(
              child: ListTile(
                leading: const Icon(Icons.error_outline),
                title: Text(state.applicationsError!),
                trailing: IconButton(
                  onPressed: state.loadApplications,
                  icon: const Icon(Icons.refresh),
                ),
              ),
            );
          }
          final offset = state.applicationsError == null ? 0 : 1;
          final item = state.applications[index - offset];
          return Card(
            child: ListTile(
              leading: const CircleAvatar(child: Icon(Icons.apps)),
              title: Text(item.nombre),
              subtitle: Text(
                item.codigoAplicacion,
                style: AppTextStyles.technicalCode(context),
              ),
              trailing: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Icon(
                    item.isOnline
                        ? Icons.cloud_done_outlined
                        : Icons.cloud_off_outlined,
                    semanticLabel: item.isOnline ? 'Online' : 'Offline',
                  ),
                  const SizedBox(width: 6),
                  Text(item.isOnline ? 'Online' : 'Offline'),
                  const SizedBox(width: 4),
                  const Icon(Icons.chevron_right),
                ],
              ),
              onTap: () => context.push(
                '/applications/${item.idAplicacion}',
                extra: item,
              ),
            ),
          );
        },
      ),
    );
  }
}

// Kept private while older routed states finish transitioning to application detail.
// ignore: unused_element
class _ActuatorsTab extends StatelessWidget {
  const _ActuatorsTab();

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final actuators = state.devicesByApplication.entries
        .expand((entry) => entry.value
            .where((device) => device.tipoDispositivo == 'ACTUADOR')
            .map((device) => (entry.key, device)))
        .toList(growable: false);

    return Column(
      children: [
        Align(
          alignment: Alignment.centerRight,
          child: FilledButton.icon(
            onPressed: state.creatingActuator || state.applications.isEmpty
                ? null
                : () => _showCreateActuator(context, state.applications),
            icon: const Icon(Icons.add),
            label: const Text('Add actuator'),
          ),
        ),
        const SizedBox(height: 12),
        Expanded(
          child: state.applicationsLoading
              ? const Center(child: CircularProgressIndicator())
              : actuators.isEmpty
                  ? const _ActuatorsEmptyState()
                  : RefreshIndicator(
                      onRefresh: state.loadApplications,
                      child: ListView.separated(
                        itemCount: actuators.length,
                        separatorBuilder: (_, __) => const SizedBox(height: 8),
                        itemBuilder: (context, index) {
                          final item = actuators[index];
                          final application = state.applications.firstWhere(
                            (app) => app.idAplicacion == item.$1,
                          );
                          return _ActuatorCard(
                            actuator: item.$2,
                            application: application,
                          );
                        },
                      ),
                    ),
        ),
      ],
    );
  }
}

class _ActuatorCard extends StatelessWidget {
  const _ActuatorCard({required this.actuator, required this.application});

  final Device actuator;
  final IotApplication application;

  @override
  Widget build(BuildContext context) => Card(
        child: ListTile(
          leading: const CircleAvatar(child: Icon(Icons.settings_remote)),
          title: Text(actuator.nombre),
          subtitle: Text(
            '${application.nombre}\n${actuator.codigoDispositivo}',
            style: AppTextStyles.technicalCode(context),
          ),
          isThreeLine: true,
          trailing: const Icon(Icons.chevron_right),
          onTap: () => context.push(
            '/devices/${actuator.idDispositivo}',
            extra: actuator,
          ),
        ),
      );
}

class _ActuatorsEmptyState extends StatelessWidget {
  const _ActuatorsEmptyState();

  @override
  Widget build(BuildContext context) => const Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.settings_remote, size: 56),
            SizedBox(height: 16),
            Text('No actuators registered.'),
            SizedBox(height: 6),
            Text('Use Add actuator to register one.'),
          ],
        ),
      );
}

Future<void> _showCreateActuator(
  BuildContext context,
  List<IotApplication> applications,
) =>
    showDialog<void>(
      context: context,
      barrierDismissible: false,
      builder: (_) => _CreateActuatorDialog(applications: applications),
    );

class _CreateActuatorDialog extends StatefulWidget {
  const _CreateActuatorDialog({required this.applications});

  final List<IotApplication> applications;

  @override
  State<_CreateActuatorDialog> createState() => _CreateActuatorDialogState();
}

class _CreateActuatorDialogState extends State<_CreateActuatorDialog> {
  final _formKey = GlobalKey<FormState>();
  final _code = TextEditingController();
  final _name = TextEditingController();
  String? _applicationId;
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
      await context.read<AppState>().createActuator(_applicationId!, {
        'codigoDispositivo': _code.text.trim(),
        'nombre': _name.text.trim(),
        'estado': _active,
      });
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
              children: [
                DropdownButtonFormField<String>(
                  initialValue: _applicationId,
                  decoration: const InputDecoration(labelText: 'Application'),
                  items: widget.applications
                      .map((application) => DropdownMenuItem(
                            value: application.idAplicacion,
                            child: Text(application.nombre),
                          ))
                      .toList(),
                  onChanged: (value) => setState(() => _applicationId = value),
                  validator: (value) =>
                      value == null ? 'Select an application.' : null,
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

class _CreateApplicationDialog extends StatefulWidget {
  const _CreateApplicationDialog();

  @override
  State<_CreateApplicationDialog> createState() =>
      _CreateApplicationDialogState();
}

class _CreateApplicationDialogState extends State<_CreateApplicationDialog> {
  final _formKey = GlobalKey<FormState>();
  final _code = TextEditingController();
  final _name = TextEditingController();
  final _description = TextEditingController();
  final _timezone = TextEditingController(text: 'America/Bogota');
  String? _error;
  bool _submitting = false;

  @override
  void dispose() {
    _code.dispose();
    _name.dispose();
    _description.dispose();
    _timezone.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() {
      _submitting = true;
      _error = null;
    });
    final payload = <String, Object?>{
      'nombre': _name.text.trim(),
      'timezone': _timezone.text.trim(),
    };
    if (_description.text.trim().isNotEmpty) {
      payload['descripcion'] = _description.text.trim();
    }
    if (_code.text.trim().isNotEmpty) {
      payload['codigoAplicacion'] = _code.text.trim();
    }
    try {
      final created = await context.read<AppState>().createApplication(payload);
      if (mounted) Navigator.pop(context, created);
    } catch (error) {
      if (mounted) setState(() => _error = error.toString());
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Nueva aplicación'),
      content: SizedBox(
        width: 440,
        child: Form(
          key: _formKey,
          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                TextFormField(
                  controller: _name,
                  autofocus: true,
                  maxLength: 100,
                  decoration: const InputDecoration(labelText: 'Nombre'),
                  validator: (value) => value == null || value.trim().isEmpty
                      ? 'Ingresa el nombre de la aplicación'
                      : null,
                ),
                const SizedBox(height: 12),
                TextFormField(
                  controller: _description,
                  maxLength: 255,
                  decoration: const InputDecoration(
                    labelText: 'Descripción (opcional)',
                  ),
                ),
                const SizedBox(height: 12),
                TextFormField(
                  controller: _code,
                  maxLength: 50,
                  decoration: const InputDecoration(
                    labelText: 'Código de aplicación (opcional)',
                    helperText:
                        'Si lo dejas vacío, el servidor genera uno hexadecimal.',
                  ),
                ),
                const SizedBox(height: 12),
                TextFormField(
                  controller: _timezone,
                  maxLength: 100,
                  decoration: const InputDecoration(
                    labelText: 'Timezone (IANA)',
                    helperText: 'Example: America/Bogota',
                  ),
                  validator: (value) => value == null || value.trim().isEmpty
                      ? 'Enter an IANA timezone.'
                      : null,
                ),
                if (_error != null) ...[
                  const SizedBox(height: 12),
                  Text(
                    _error!,
                    style:
                        TextStyle(color: Theme.of(context).colorScheme.error),
                  ),
                ],
              ],
            ),
          ),
        ),
      ),
      actions: [
        TextButton(
          onPressed: _submitting ? null : () => Navigator.pop(context),
          child: const Text('Cancelar'),
        ),
        FilledButton(
          onPressed: _submitting ? null : _submit,
          child: _submitting
              ? const SizedBox.square(
                  dimension: 20,
                  child: CircularProgressIndicator(strokeWidth: 2),
                )
              : const Text('Crear'),
        ),
      ],
    );
  }
}

class _ApplicationCreatedDialog extends StatelessWidget {
  const _ApplicationCreatedDialog({required this.application});

  final IotApplication application;

  String get topic => 'coriot/${application.codigoAplicacion}/agua_calidad';

  Future<void> _copy(BuildContext context, String value, String label) async {
    await Clipboard.setData(ClipboardData(text: value));
    if (context.mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('$label copiado')),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Row(
        children: [
          Icon(Icons.check_circle_outline),
          SizedBox(width: 12),
          Text('Aplicación creada'),
        ],
      ),
      content: SizedBox(
        width: 520,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(application.nombre,
                style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: 20),
            const Text('Código de aplicación'),
            ListTile(
              contentPadding: EdgeInsets.zero,
              title: SelectableText(
                application.codigoAplicacion,
                style: AppTextStyles.technicalCode(context),
              ),
              trailing: IconButton(
                tooltip: 'Copiar código',
                onPressed: () => _copy(
                  context,
                  application.codigoAplicacion,
                  'Código',
                ),
                icon: const Icon(Icons.copy),
              ),
            ),
            const Text('Tópico MQTT de ejemplo'),
            ListTile(
              contentPadding: EdgeInsets.zero,
              title: SelectableText(
                topic,
                style: AppTextStyles.technicalCode(context),
              ),
              trailing: IconButton(
                tooltip: 'Copiar tópico',
                onPressed: () => _copy(context, topic, 'Tópico'),
                icon: const Icon(Icons.copy),
              ),
            ),
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: const Text('Cerrar'),
        ),
      ],
    );
  }
}

class _ErrorState extends StatelessWidget {
  const _ErrorState({required this.message, required this.onRetry});

  final String message;
  final Future<void> Function() onRetry;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Icon(Icons.cloud_off_outlined, size: 56),
          const SizedBox(height: 16),
          Text(message, textAlign: TextAlign.center),
          const SizedBox(height: 16),
          OutlinedButton.icon(
            onPressed: onRetry,
            icon: const Icon(Icons.refresh),
            label: const Text('Reintentar'),
          ),
        ],
      ),
    );
  }
}
