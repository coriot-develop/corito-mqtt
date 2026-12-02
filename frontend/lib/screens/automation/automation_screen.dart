import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:provider/provider.dart';

import '../../models/application.dart';
import '../../models/device.dart';
import '../../models/device_timer.dart';
import '../../state/app_state.dart';
import '../../widgets/page_frame.dart';

class AutomationScreen extends StatefulWidget {
  const AutomationScreen({super.key});

  @override
  State<AutomationScreen> createState() => _AutomationScreenState();
}

class _AutomationScreenState extends State<AutomationScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      context.read<AppState>().loadTimers();
    });
  }

  @override
  Widget build(BuildContext context) {
    return DefaultTabController(
      length: 2,
      child: PageFrame(
        title: 'Automation',
        child: Column(
          children: [
            const TabBar(
              tabs: [
                Tab(icon: Icon(Icons.timer_outlined), text: 'Timers'),
                Tab(icon: Icon(Icons.notifications_outlined), text: 'Alerts'),
              ],
            ),
            const SizedBox(height: 16),
            const Expanded(
              child: TabBarView(
                children: [
                  _TimersTab(),
                  _EmptyAutomationState(
                    icon: Icons.notifications_none,
                    title: 'No alerts',
                    message: 'Device alerts will appear here.',
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _TimersTab extends StatelessWidget {
  const _TimersTab();

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final devices =
        state.devicesByApplication.values.expand((items) => items).toList();
    final timers = state.timersByDevice.entries
        .expand((entry) => entry.value.map((timer) => (entry.key, timer)))
        .toList();

    final content = switch ((state.timersLoading, state.timersError)) {
      (true, _) => const Center(child: CircularProgressIndicator()),
      (false, final String error) => _ErrorState(
          message: error,
          onRetry: state.loadTimers,
        ),
      _ when timers.isEmpty => const _EmptyAutomationState(
          icon: Icons.timer_outlined,
          title: 'No timers configured',
          message: 'Use + to create a timer for one of your devices.',
        ),
      _ => RefreshIndicator(
          onRefresh: state.loadTimers,
          child: ListView.separated(
            itemCount: timers.length,
            separatorBuilder: (_, __) => const SizedBox(height: 10),
            itemBuilder: (context, index) {
              final item = timers[index];
              final device = devices
                  .where((device) => device.idDispositivo == item.$1)
                  .firstOrNull;
              return _TimerCard(
                key: ValueKey(item.$2.idTemporizador),
                timer: item.$2,
                device: device,
              );
            },
          ),
        ),
    };

    return Column(
      children: [
        Align(
          alignment: Alignment.centerRight,
          child: FilledButton.icon(
            onPressed: state.timersLoading
                ? null
                : () => _showCreateTimerDialog(
                      context,
                      state.applications,
                      devices,
                    ),
            icon: const Icon(Icons.add),
            label: const Text('Add timer'),
          ),
        ),
        const SizedBox(height: 12),
        Expanded(child: content),
      ],
    );
  }
}

class _TimerCard extends StatefulWidget {
  const _TimerCard({super.key, required this.timer, required this.device});

  final DeviceTimer timer;
  final Device? device;

  @override
  State<_TimerCard> createState() => _TimerCardState();
}

class _TimerCardState extends State<_TimerCard> {
  late bool _confirmedActive;
  bool _toggleInFlight = false;

  @override
  void initState() {
    super.initState();
    _confirmedActive = widget.timer.activo;
  }

  @override
  void didUpdateWidget(covariant _TimerCard oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.timer.idTemporizador != oldWidget.timer.idTemporizador) {
      _confirmedActive = widget.timer.activo;
      _toggleInFlight = false;
    } else if (widget.timer.estadoSincronizacion == 'SYNCED') {
      _confirmedActive = widget.timer.activo;
      _toggleInFlight = false;
    } else if (widget.timer.estadoSincronizacion == 'ERROR') {
      _toggleInFlight = false;
    }
  }

  @override
  Widget build(BuildContext context) {
    final timer = widget.timer;
    final syncing = _toggleInFlight || timer.estadoSincronizacion == 'PENDING';
    return Card(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(16, 12, 8, 12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    timer.nombre,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: Theme.of(context).textTheme.titleMedium?.copyWith(
                          fontWeight: FontWeight.w700,
                        ),
                  ),
                ),
                PopupMenuButton<String>(
                  tooltip: 'Timer options',
                  onSelected: (action) => _handleAction(context, action),
                  itemBuilder: (_) => const [
                    PopupMenuItem(value: 'edit', child: Text('Edit')),
                    PopupMenuItem(value: 'delete', child: Text('Delete')),
                  ],
                ),
              ],
            ),
            Row(
              children: [
                const Icon(Icons.precision_manufacturing_outlined, size: 17),
                const SizedBox(width: 6),
                Expanded(
                  child: Text(
                    widget.device?.nombre ?? 'Actuator',
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: Theme.of(context).textTheme.bodyMedium,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 10),
            Wrap(
              spacing: 14,
              runSpacing: 8,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                _TimerFact(
                  icon: Icons.schedule,
                  label: timer.horaInicio.substring(0, 5),
                ),
                _TimerFact(
                  icon: Icons.timelapse,
                  label: _formatDuration(timer.duracionSegundos),
                ),
                if (timer.intervalSeconds case final interval?)
                  _TimerFact(
                    icon: Icons.repeat,
                    label: 'Every ${_formatInterval(interval)}',
                  ),
                _TimerDays(days: timer.diasSemana),
              ],
            ),
            const SizedBox(height: 10),
            Row(
              children: [
                _SyncBadge(timer: timer, forcePending: _toggleInFlight),
                if (timer.estadoSincronizacion == 'ERROR') ...[
                  const SizedBox(width: 4),
                  TextButton(
                    onPressed: () => _handleAction(context, 'retry'),
                    child: const Text('Retry'),
                  ),
                ],
                const Spacer(),
                Text(
                  _confirmedActive ? 'On' : 'Off',
                  style: Theme.of(context).textTheme.labelLarge,
                ),
                Switch(
                  value: _confirmedActive,
                  onChanged: syncing ? null : _toggle,
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Future<void> _toggle(bool value) async {
    setState(() => _toggleInFlight = true);
    try {
      await context.read<AppState>().updateTimer(
        widget.timer,
        {'activo': value},
      );
    } catch (error) {
      if (!mounted) return;
      setState(() => _toggleInFlight = false);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(error.toString())),
      );
    }
  }

  Future<void> _handleAction(BuildContext context, String action) async {
    final state = context.read<AppState>();
    try {
      if (action == 'edit' && widget.device != null) {
        await showDialog<void>(
          context: context,
          builder: (_) => _CreateTimerDialog(
            applications: state.applications,
            devices: state.devicesByApplication.values
                .expand((items) => items)
                .toList(),
            timer: widget.timer,
            device: widget.device,
          ),
        );
      } else if (action == 'retry') {
        await state.retryTimer(widget.timer);
      } else if (action == 'delete') {
        if (!context.mounted) return;
        final confirmed = await showDialog<bool>(
              context: context,
              builder: (_) => AlertDialog(
                title: const Text('Delete timer?'),
                content: Text('Delete ${widget.timer.nombre}?'),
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
        if (confirmed) await state.deleteTimer(widget.timer);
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

class _TimerFact extends StatelessWidget {
  const _TimerFact({required this.icon, required this.label});

  final IconData icon;
  final String label;

  @override
  Widget build(BuildContext context) => Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 17),
          const SizedBox(width: 5),
          Text(label, style: Theme.of(context).textTheme.labelLarge),
        ],
      );
}

class _TimerDays extends StatelessWidget {
  const _TimerDays({required this.days});

  final List<int> days;

  @override
  Widget build(BuildContext context) {
    if (days.length == 7) {
      return const _TimerFact(icon: Icons.calendar_today, label: 'Every day');
    }
    final scheme = Theme.of(context).colorScheme;
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: List.generate(7, (index) {
        final selected = days.contains(index + 1);
        return Container(
          width: 22,
          height: 22,
          margin: EdgeInsets.only(right: index == 6 ? 0 : 3),
          alignment: Alignment.center,
          decoration: BoxDecoration(
            color: selected
                ? scheme.primaryContainer
                : scheme.surfaceContainerHighest,
            shape: BoxShape.circle,
          ),
          child: Text(
            _compactDayLabels[index],
            style: Theme.of(context).textTheme.labelSmall?.copyWith(
                  color: selected
                      ? scheme.onPrimaryContainer
                      : scheme.onSurfaceVariant,
                  fontWeight: selected ? FontWeight.w700 : FontWeight.w500,
                ),
          ),
        );
      }),
    );
  }
}

class _SyncBadge extends StatelessWidget {
  const _SyncBadge({required this.timer, required this.forcePending});

  final DeviceTimer timer;
  final bool forcePending;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final status = forcePending ? 'PENDING' : timer.estadoSincronizacion;
    final (icon, label, background, foreground) = switch (status) {
      'SYNCED' => (
          Icons.check_circle_outline,
          'Synced',
          scheme.primaryContainer,
          scheme.onPrimaryContainer,
        ),
      'ERROR' => (
          Icons.warning_amber_rounded,
          'Sync error',
          scheme.errorContainer,
          scheme.onErrorContainer,
        ),
      _ => (
          Icons.sync,
          'Syncing...',
          scheme.secondaryContainer,
          scheme.onSecondaryContainer,
        ),
    };
    final synchronizedAt = timer.fechaSincronizacion;
    final tooltip = synchronizedAt == null
        ? label
        : 'Last synchronized: ${synchronizedAt.toLocal()}';
    return Tooltip(
      message: tooltip,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
        decoration: BoxDecoration(
          color: background,
          borderRadius: BorderRadius.circular(999),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, size: 16, color: foreground),
            const SizedBox(width: 5),
            Text(
              label,
              style: Theme.of(context).textTheme.labelMedium?.copyWith(
                    color: foreground,
                    fontWeight: FontWeight.w700,
                  ),
            ),
          ],
        ),
      ),
    );
  }
}

String _formatDuration(int seconds) {
  if (seconds < 60) return '$seconds sec';
  final minutes = seconds ~/ 60;
  final remaining = seconds % 60;
  if (minutes < 60) {
    return remaining == 0 ? '$minutes min' : '$minutes min $remaining sec';
  }
  final hours = minutes ~/ 60;
  final remainingMinutes = minutes % 60;
  return remainingMinutes == 0
      ? '$hours hr'
      : '$hours hr $remainingMinutes min';
}

String _formatInterval(int seconds) {
  if (seconds % 3600 == 0) {
    final hours = seconds ~/ 3600;
    return '$hours h';
  }
  if (seconds % 60 == 0) {
    final minutes = seconds ~/ 60;
    return '$minutes min';
  }
  return '$seconds sec';
}

Future<void> _showCreateTimerDialog(
  BuildContext context,
  List<IotApplication> applications,
  List<Device> devices,
) async {
  final actuators = devices
      .where((device) => device.tipoDispositivo == 'ACTUADOR')
      .toList(growable: false);
  await showDialog<void>(
    context: context,
    builder: (_) => _CreateTimerDialog(
      applications: applications,
      devices: actuators,
    ),
  );
}

class _CreateTimerDialog extends StatefulWidget {
  const _CreateTimerDialog({
    required this.applications,
    required this.devices,
    this.timer,
    this.device,
  });

  final List<IotApplication> applications;
  final List<Device> devices;
  final DeviceTimer? timer;
  final Device? device;

  @override
  State<_CreateTimerDialog> createState() => _CreateTimerDialogState();
}

class _CreateTimerDialogState extends State<_CreateTimerDialog> {
  final _formKey = GlobalKey<FormState>();
  final _nameController = TextEditingController();
  final _durationController = TextEditingController();
  final _repeatController = TextEditingController();
  String? _applicationId;
  String? _deviceId;
  TimeOfDay _startTime = TimeOfDay.now();
  final Set<int> _days = {};
  bool _active = true;
  bool _repeatEnabled = false;
  String _repeatUnit = 'hours';
  String? _error;

  bool get editing => widget.timer != null;

  @override
  void initState() {
    super.initState();
    final timer = widget.timer;
    final device = widget.device;
    if (timer != null && device != null) {
      _applicationId = device.idAplicacion;
      _deviceId = device.idDispositivo;
      _nameController.text = timer.nombre;
      _durationController.text = timer.duracionSegundos.toString();
      if (timer.intervalSeconds case final interval?) {
        _repeatEnabled = true;
        if (interval % 3600 == 0) {
          _repeatUnit = 'hours';
          _repeatController.text = '${interval ~/ 3600}';
        } else {
          _repeatUnit = 'minutes';
          _repeatController.text = '${interval ~/ 60}';
        }
      }
      final parts = timer.horaInicio.split(':');
      _startTime = TimeOfDay(
        hour: int.parse(parts[0]),
        minute: int.parse(parts[1]),
      );
      _days.addAll(timer.diasSemana);
      _active = timer.activo;
    }
  }

  @override
  void dispose() {
    _nameController.dispose();
    _durationController.dispose();
    _repeatController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    return AlertDialog(
      title: Text(editing ? 'Edit timer' : 'Add timer'),
      content: SizedBox(
        width: 480,
        child: SingleChildScrollView(
          child: Form(
            key: _formKey,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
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
                  onChanged: editing
                      ? null
                      : (value) => setState(() {
                            _applicationId = value;
                            _deviceId = null;
                          }),
                  validator: (value) =>
                      value == null ? 'Select an application.' : null,
                ),
                const SizedBox(height: 12),
                DropdownButtonFormField<String>(
                  key: ValueKey(_applicationId),
                  initialValue: _deviceId,
                  decoration: const InputDecoration(labelText: 'Actuator'),
                  items: widget.devices
                      .where(
                        (device) => device.idAplicacion == _applicationId,
                      )
                      .map((device) => DropdownMenuItem(
                            value: device.idDispositivo,
                            child: Text(device.nombre),
                          ))
                      .toList(),
                  onChanged: editing || _applicationId == null
                      ? null
                      : (value) => setState(() => _deviceId = value),
                  validator: (value) =>
                      value == null ? 'Select an actuator.' : null,
                ),
                if (_applicationId != null &&
                    !widget.devices.any(
                      (device) => device.idAplicacion == _applicationId,
                    )) ...[
                  const SizedBox(height: 8),
                  const Text(
                    'This application has no devices classified as actuators.',
                  ),
                ],
                const SizedBox(height: 12),
                TextFormField(
                  controller: _nameController,
                  decoration: const InputDecoration(labelText: 'Name'),
                  maxLength: 100,
                  validator: (value) => value == null || value.trim().isEmpty
                      ? 'Enter a name.'
                      : null,
                ),
                const SizedBox(height: 12),
                TextFormField(
                  controller: _durationController,
                  decoration: const InputDecoration(
                    labelText: 'Duration in seconds',
                  ),
                  keyboardType: TextInputType.number,
                  inputFormatters: [FilteringTextInputFormatter.digitsOnly],
                  validator: (value) {
                    final duration = int.tryParse(value ?? '');
                    return duration == null || duration <= 0
                        ? 'Enter a duration greater than zero.'
                        : null;
                  },
                ),
                OutlinedButton.icon(
                  onPressed: _pickTime,
                  icon: const Icon(Icons.schedule),
                  label: Text('Start time: ${_startTime.format(context)}'),
                ),
                const SizedBox(height: 8),
                SwitchListTile(
                  contentPadding: EdgeInsets.zero,
                  title: const Text('Repeat every'),
                  subtitle: const Text('Optional periodic execution'),
                  value: _repeatEnabled,
                  onChanged: (value) => setState(() {
                    _repeatEnabled = value;
                    if (!value) _repeatController.clear();
                  }),
                ),
                if (_repeatEnabled) ...[
                  Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Expanded(
                        child: TextFormField(
                          controller: _repeatController,
                          decoration: const InputDecoration(labelText: 'Value'),
                          keyboardType: TextInputType.number,
                          inputFormatters: [
                            FilteringTextInputFormatter.digitsOnly,
                          ],
                          validator: (value) {
                            if (!_repeatEnabled) return null;
                            final amount = int.tryParse(value ?? '');
                            return amount == null || amount <= 0
                                ? 'Enter a value greater than zero.'
                                : null;
                          },
                        ),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: DropdownButtonFormField<String>(
                          initialValue: _repeatUnit,
                          decoration: const InputDecoration(labelText: 'Unit'),
                          items: const [
                            DropdownMenuItem(
                              value: 'minutes',
                              child: Text('Minutes'),
                            ),
                            DropdownMenuItem(
                              value: 'hours',
                              child: Text('Hours'),
                            ),
                          ],
                          onChanged: (value) =>
                              setState(() => _repeatUnit = value!),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                ],
                const SizedBox(height: 12),
                Text('Days of the week',
                    style: Theme.of(context).textTheme.labelLarge),
                const SizedBox(height: 8),
                Wrap(
                  spacing: 6,
                  children: List.generate(7, (index) {
                    final day = index + 1;
                    return FilterChip(
                      label: Text(_dayLabels[index]),
                      selected: _days.contains(day),
                      showCheckmark: false,
                      selectedColor:
                          Theme.of(context).colorScheme.primaryContainer,
                      onSelected: (selected) => setState(() {
                        selected ? _days.add(day) : _days.remove(day);
                      }),
                    );
                  }),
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
          onPressed: state.creatingTimer ? null : () => Navigator.pop(context),
          child: const Text('Cancel'),
        ),
        FilledButton(
          onPressed: state.creatingTimer ? null : _submit,
          child: state.creatingTimer
              ? const SizedBox.square(
                  dimension: 20,
                  child: CircularProgressIndicator(strokeWidth: 2),
                )
              : Text(editing ? 'Save' : 'Create'),
        ),
      ],
    );
  }

  Future<void> _pickTime() async {
    final selected = await showTimePicker(
      context: context,
      initialTime: _startTime,
    );
    if (selected != null) setState(() => _startTime = selected);
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    if (_days.isEmpty) {
      setState(() => _error = 'Select at least one day.');
      return;
    }
    setState(() => _error = null);
    final hour = _startTime.hour.toString().padLeft(2, '0');
    final minute = _startTime.minute.toString().padLeft(2, '0');
    try {
      final payload = <String, Object?>{
        'nombre': _nameController.text.trim(),
        'horaInicio': '$hour:$minute:00',
        'duracionSegundos': int.parse(_durationController.text),
        'intervalSeconds': _repeatEnabled
            ? int.parse(_repeatController.text) *
                (_repeatUnit == 'hours' ? 3600 : 60)
            : null,
        'diasSemana': (_days.toList()..sort()),
        'activo': _active,
      };
      if (editing) {
        await context.read<AppState>().updateTimer(widget.timer!, payload);
      } else {
        await context.read<AppState>().createTimer(_deviceId!, payload);
      }
      if (mounted) Navigator.pop(context);
    } catch (exception) {
      if (mounted) setState(() => _error = exception.toString());
    }
  }
}

class _ErrorState extends StatelessWidget {
  const _ErrorState({required this.message, required this.onRetry});

  final String message;
  final Future<void> Function() onRetry;

  @override
  Widget build(BuildContext context) => Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(message, textAlign: TextAlign.center),
            const SizedBox(height: 12),
            OutlinedButton(onPressed: onRetry, child: const Text('Retry')),
          ],
        ),
      );
}

class _EmptyAutomationState extends StatelessWidget {
  const _EmptyAutomationState({
    required this.icon,
    required this.title,
    required this.message,
  });

  final IconData icon;
  final String title;
  final String message;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 64),
          const SizedBox(height: 16),
          Text(title, style: Theme.of(context).textTheme.titleMedium),
          const SizedBox(height: 6),
          Text(message, textAlign: TextAlign.center),
        ],
      ),
    );
  }
}

const _dayLabels = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const _compactDayLabels = ['M', 'T', 'W', 'T', 'F', 'S', 'S'];
