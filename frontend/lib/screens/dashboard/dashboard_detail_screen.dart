import 'package:flutter/material.dart';
import 'package:fl_chart/fl_chart.dart';
import 'package:provider/provider.dart';

import '../../models/dashboard.dart';
import '../../models/device.dart';
import '../../models/telemetry_history.dart';
import '../../models/telemetry_variable.dart';
import '../../state/app_state.dart';
import '../../services/export_download.dart';
import '../../services/telemetry_stream_service.dart';

class DashboardDetailScreen extends StatefulWidget {
  const DashboardDetailScreen({required this.dashboard, super.key});

  final IotDashboard dashboard;

  @override
  State<DashboardDetailScreen> createState() => _DashboardDetailScreenState();
}

class _DashboardDetailScreenState extends State<DashboardDetailScreen> {
  late IotDashboard _dashboard = widget.dashboard;
  final TelemetryStreamService _telemetryStream = TelemetryStreamService();
  bool _listenRealtime = true;

  @override
  void initState() {
    super.initState();
    Future.microtask(() {
      if (mounted) {
        final state = context.read<AppState>();
        state.loadDevices(_dashboard.idAplicacion);
        _runRealtime(state);
      }
    });
  }

  Future<void> _runRealtime(AppState state) async {
    var retrySeconds = 1;
    while (_listenRealtime && mounted) {
      await state.loadTelemetryVariables(_dashboard.idAplicacion);
      if (!_listenRealtime || !mounted) return;
      try {
        final stream = await _telemetryStream.connect();
        state.markTelemetryConnected();
        retrySeconds = 1;
        await for (final event in stream) {
          if (!_listenRealtime || !mounted) return;
          if (event['id_aplicacion'] == _dashboard.idAplicacion) {
            state.applyTelemetryEvent(event);
          }
        }
      } catch (_) {
        // La vista conserva el último dato REST mientras reconecta.
      }
      if (!_listenRealtime || !mounted) return;
      await Future<void>.delayed(Duration(seconds: retrySeconds));
      retrySeconds = retrySeconds >= 15 ? 30 : retrySeconds * 2;
    }
  }

  @override
  void dispose() {
    _listenRealtime = false;
    _telemetryStream.close();
    super.dispose();
  }

  Future<void> _addSensor() async {
    final selectedIds = _dashboard.configuracion.dispositivos
        .map((item) => item['id_dispositivo'])
        .whereType<String>()
        .toSet();
    final configuredVariables = _dashboard.configuracion.cards
        .map(
          (card) => '${card['id_dispositivo']}::${card['variable']}',
        )
        .toSet();
    final variables = (context
                .read<AppState>()
                .variablesByApplication[_dashboard.idAplicacion] ??
            const <TelemetryVariable>[])
        .where(
          (item) =>
              selectedIds.contains(item.idDispositivo) &&
              !configuredVariables.contains(item.selectionKey),
        )
        .toList(growable: false);
    if (variables.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('There are no unconfigured measured variables.'),
        ),
      );
      return;
    }
    final definition = await showDialog<Map<String, Object?>>(
      context: context,
      builder: (_) => _AddSensorDialog(variables: variables),
    );
    if (definition == null || !mounted) return;
    final configuration = _dashboard.configuracion.copyWith(
      cards: [
        ..._dashboard.configuracion.cards,
        {
          ...definition,
          'orden': _dashboard.configuracion.cards.length + 1,
        },
      ],
    );
    await _saveConfiguration(configuration);
  }

  Future<void> _deleteSensor(int index) async {
    final card = _dashboard.configuracion.cards[index];
    final confirmed = await _confirmDelete('${card['titulo']}');
    if (!confirmed || !mounted) return;
    final cards = [..._dashboard.configuracion.cards]..removeAt(index);
    await _saveConfiguration(
      _dashboard.configuracion.copyWith(cards: _reorder(cards)),
    );
  }

  Future<void> _addChart() async {
    final selectedIds = _dashboard.configuracion.dispositivos
        .map((item) => item['id_dispositivo'])
        .whereType<String>()
        .toSet();
    final variables = (context
                .read<AppState>()
                .variablesByApplication[_dashboard.idAplicacion] ??
            const <TelemetryVariable>[])
        .where((item) => selectedIds.contains(item.idDispositivo))
        .toList(growable: false);
    if (variables.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
            content: Text('There are no measured sensors available.')),
      );
      return;
    }
    final definition = await showDialog<Map<String, Object?>>(
      context: context,
      builder: (_) => _AddChartDialog(variables: variables),
    );
    if (definition == null || !mounted) return;
    await _saveConfiguration(
      _dashboard.configuracion.copyWith(
        charts: [
          ..._dashboard.configuracion.charts,
          {
            ...definition,
            'orden': _dashboard.configuracion.charts.length + 1,
          },
        ],
      ),
    );
  }

  Future<void> _deleteChart(int index) async {
    final chart = _dashboard.configuracion.charts[index];
    final confirmed = await _confirmDelete('${chart['titulo']}');
    if (!confirmed || !mounted) return;
    final charts = [..._dashboard.configuracion.charts]..removeAt(index);
    await _saveConfiguration(
      _dashboard.configuracion.copyWith(charts: _reorder(charts)),
    );
  }

  List<Map<String, Object?>> _reorder(List<Map<String, Object?>> items) =>
      List.generate(
          items.length, (index) => {...items[index], 'orden': index + 1});

  Future<bool> _confirmDelete(String title) async =>
      await showDialog<bool>(
        context: context,
        builder: (context) => AlertDialog(
          title: const Text('Delete dashboard item?'),
          content: Text('Remove "$title" from this dashboard?'),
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

  Future<void> _saveConfiguration(
    DashboardConfiguration configuration,
  ) async {
    try {
      final updated = await context.read<AppState>().updateDashboard(
        _dashboard,
        {'configuracion': configuration.toJson()},
      );
      if (mounted) setState(() => _dashboard = updated);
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
    final devices =
        state.devicesByApplication[_dashboard.idAplicacion] ?? const <Device>[];
    final variables = state.variablesByApplication[_dashboard.idAplicacion] ??
        const <TelemetryVariable>[];
    return DefaultTabController(
      length: 3,
      child: Scaffold(
        appBar: AppBar(title: Text(_dashboard.nombre)),
        body: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 1100),
            child: Padding(
              padding: const EdgeInsets.fromLTRB(16, 8, 16, 16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  if (_dashboard.descripcion case final description?
                      when description.isNotEmpty) ...[
                    Text(description),
                    const SizedBox(height: 12),
                  ],
                  const TabBar(
                    tabs: [
                      Tab(icon: Icon(Icons.sensors), text: 'Sensors'),
                      Tab(icon: Icon(Icons.show_chart), text: 'Charts'),
                      Tab(icon: Icon(Icons.map_outlined), text: 'Map'),
                    ],
                  ),
                  const SizedBox(height: 12),
                  Expanded(
                    child: TabBarView(
                      children: [
                        _SensorsDashboardTab(
                          idApplication: _dashboard.idAplicacion,
                          devices: devices,
                          loading:
                              (state.devicesLoading[_dashboard.idAplicacion] ??
                                      false) ||
                                  (state.variablesLoading[
                                          _dashboard.idAplicacion] ??
                                      false),
                          cards: _dashboard.configuracion.cards,
                          variables: variables,
                          onAddSensor: _addSensor,
                          onDeleteSensor: _deleteSensor,
                        ),
                        _ChartsDashboardTab(
                          idApplication: _dashboard.idAplicacion,
                          charts: _dashboard.configuracion.charts,
                          variables: variables,
                          connectionGeneration:
                              state.telemetryConnectionGeneration,
                          onAddChart: _addChart,
                          onDeleteChart: _deleteChart,
                        ),
                        _ConfigurationPlaceholder(
                          icon: Icons.map_outlined,
                          title: 'Map',
                          count: _dashboard.configuracion.map.length,
                          message: 'Map configuration will appear here.',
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

class _SensorsDashboardTab extends StatefulWidget {
  const _SensorsDashboardTab({
    required this.idApplication,
    required this.devices,
    required this.loading,
    required this.cards,
    required this.variables,
    required this.onAddSensor,
    required this.onDeleteSensor,
  });

  final String idApplication;
  final List<Device> devices;
  final bool loading;
  final List<Map<String, Object?>> cards;
  final List<TelemetryVariable> variables;
  final Future<void> Function() onAddSensor;
  final Future<void> Function(int index) onDeleteSensor;

  @override
  State<_SensorsDashboardTab> createState() => _SensorsDashboardTabState();
}

enum _ExportDateBound { start, end }

class _SensorsDashboardTabState extends State<_SensorsDashboardTab> {
  static const _excelGreen = Color(0xFF217346);

  final Set<String> _selectedDeviceIds = {};
  final Set<String> _selectedSensors = {};
  bool _selectionInitialized = false;
  bool _exporting = false;
  bool _allTime = true;
  DateTime? _startDate;
  DateTime? _endDate;
  _ExportDateBound _activeDateBound = _ExportDateBound.start;
  String? _exportStatus;
  String? _exportError;

  @override
  Widget build(BuildContext context) {
    if (widget.loading) {
      return const Center(child: CircularProgressIndicator());
    }
    _initializeSelection();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Align(
          alignment: Alignment.centerRight,
          child: Wrap(
            spacing: 8,
            children: [
              FilledButton.icon(
                onPressed: widget.onAddSensor,
                icon: const Icon(Icons.add),
                label: const Text('Add sensor'),
              ),
              FilledButton(
                onPressed: _showExportSheet,
                style: FilledButton.styleFrom(
                  backgroundColor: _excelGreen,
                  foregroundColor: Colors.white,
                ),
                child: const Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(Icons.arrow_downward_rounded, size: 20),
                    SizedBox(width: 8),
                    Text('Export'),
                  ],
                ),
              ),
            ],
          ),
        ),
        const SizedBox(height: 12),
        Expanded(
          child: widget.cards.isEmpty
              ? const _ConfigurationPlaceholder(
                  icon: Icons.sensors_off_outlined,
                  title: 'No sensors added',
                  count: 0,
                  message: 'Add a sensor to create your first dashboard card.',
                )
              : LayoutBuilder(
                  builder: (context, constraints) {
                    final columns = constraints.maxWidth >= 820
                        ? 3
                        : constraints.maxWidth >= 520
                            ? 2
                            : 1;
                    return GridView.builder(
                      gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
                        crossAxisCount: columns,
                        mainAxisSpacing: 12,
                        crossAxisSpacing: 12,
                        childAspectRatio: columns == 1 ? 2.25 : 1.55,
                      ),
                      itemCount: widget.cards.length,
                      itemBuilder: (context, index) {
                        final card = widget.cards[index];
                        final latest = _latestValue(card);
                        final device = _deviceFor(card);
                        return Card(
                          child: Padding(
                            padding: const EdgeInsets.all(16),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Row(
                                  children: [
                                    const Icon(Icons.sensors),
                                    const SizedBox(width: 8),
                                    Expanded(
                                      child: Text(
                                        '${card['titulo']}',
                                        maxLines: 1,
                                        overflow: TextOverflow.ellipsis,
                                        style: Theme.of(context)
                                            .textTheme
                                            .titleMedium,
                                      ),
                                    ),
                                    PopupMenuButton<String>(
                                      tooltip: 'Sensor options',
                                      onSelected: (_) =>
                                          widget.onDeleteSensor(index),
                                      itemBuilder: (_) => const [
                                        PopupMenuItem(
                                          value: 'delete',
                                          child: Row(
                                            children: [
                                              Icon(Icons.delete_outline),
                                              SizedBox(width: 8),
                                              Text('Delete'),
                                            ],
                                          ),
                                        ),
                                      ],
                                    ),
                                  ],
                                ),
                                if (device != null) ...[
                                  const SizedBox(height: 4),
                                  Text(device.nombre),
                                ],
                                const Spacer(),
                                Text(
                                  latest?.valor.toString() ?? '—',
                                  style: Theme.of(context)
                                      .textTheme
                                      .headlineMedium,
                                ),
                                const SizedBox(height: 6),
                                Text(
                                  latest == null
                                      ? 'No measurements received yet'
                                      : 'Last measurement: ${_formatMeasurementDate(latest.fechaMedicion)}',
                                  maxLines: 2,
                                  overflow: TextOverflow.ellipsis,
                                  style: Theme.of(context).textTheme.bodySmall,
                                ),
                              ],
                            ),
                          ),
                        );
                      },
                    );
                  },
                ),
        ),
      ],
    );
  }

  Device? _deviceFor(Map<String, Object?> card) {
    for (final device in widget.devices) {
      if (device.idDispositivo == card['id_dispositivo']) return device;
    }
    return null;
  }

  TelemetryVariable? _latestValue(Map<String, Object?> card) {
    for (final item in widget.variables) {
      if (item.idDispositivo == card['id_dispositivo'] &&
          item.variable == card['variable']) {
        return item;
      }
    }
    return null;
  }

  List<String> get _availableSensors => widget.variables
      .map((item) => item.variable)
      .toSet()
      .toList()
    ..sort();

  void _initializeSelection() {
    if (_selectionInitialized) return;
    _selectionInitialized = true;
    _selectedDeviceIds
        .addAll(widget.devices.map((item) => item.idDispositivo));
    _selectedSensors.addAll(_availableSensors);
  }

  Future<void> _showExportSheet() async {
    await showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      showDragHandle: true,
      builder: (sheetContext) => StatefulBuilder(
        builder: (context, refreshSheet) => DraggableScrollableSheet(
          expand: false,
          initialChildSize: 0.9,
          minChildSize: 0.55,
          maxChildSize: 0.96,
          builder: (context, scrollController) => SingleChildScrollView(
            controller: scrollController,
            child: Padding(
              padding: const EdgeInsets.fromLTRB(16, 0, 16, 24),
              child: _buildExportSheet(
                context,
                refreshSheet,
                () => sheetContext.mounted,
              ),
            ),
          ),
        ),
      ),
    );
  }

  void _updateSheet(StateSetter refreshSheet, VoidCallback update) {
    if (!mounted) return;
    setState(update);
    refreshSheet(() {});
  }

  Widget _buildExportSheet(
    BuildContext context,
    StateSetter refreshSheet,
    bool Function() isSheetOpen,
  ) =>
      Card(
        child: Padding(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Row(
                children: [
                  const Expanded(
                    child: Text(
                      'Export data',
                      style: TextStyle(fontWeight: FontWeight.w700),
                    ),
                  ),
                  IconButton(
                    tooltip: 'Close export options',
                    onPressed: () => Navigator.of(context).pop(),
                    icon: const Icon(Icons.close),
                  ),
                ],
              ),
              const Divider(height: 1),
              const SizedBox(height: 12),
              _buildDateOptions(context, refreshSheet),
              const SizedBox(height: 12),
              LayoutBuilder(
                builder: (context, constraints) {
                  final width = constraints.maxWidth >= 760
                      ? (constraints.maxWidth - 12) / 2
                      : constraints.maxWidth;
                  return Wrap(
                    spacing: 12,
                    runSpacing: 8,
                    children: [
                      _buildChecklist(
                        refreshSheet: refreshSheet,
                        width: width,
                        title: 'Devices',
                        options: widget.devices
                            .map((device) => (
                                  id: device.idDispositivo,
                                  label:
                                      '${device.nombre} (${device.codigoDispositivo})',
                                ))
                            .toList(growable: false),
                        selected: _selectedDeviceIds,
                      ),
                      _buildChecklist(
                        refreshSheet: refreshSheet,
                        width: width,
                        title: 'Sensors',
                        options: _availableSensors
                            .map((sensor) => (id: sensor, label: sensor))
                            .toList(growable: false),
                        selected: _selectedSensors,
                      ),
                    ],
                  );
                },
              ),
              const SizedBox(height: 10),
              if (_exportError case final error?) ...[
                Text(
                  error,
                  style: TextStyle(color: Theme.of(context).colorScheme.error),
                ),
                const SizedBox(height: 8),
              ],
              if (_exportStatus case final status?) ...[
                Text(status, style: Theme.of(context).textTheme.bodySmall),
                const SizedBox(height: 8),
              ],
              Align(
                alignment: Alignment.centerRight,
                child: FilledButton.icon(
                  onPressed: _exporting
                      ? null
                      : () => _startExport(refreshSheet, isSheetOpen),
                  style: FilledButton.styleFrom(
                    backgroundColor: _excelGreen,
                    foregroundColor: Colors.white,
                  ),
                  icon: _exporting
                      ? const SizedBox(
                          width: 18,
                          height: 18,
                          child: CircularProgressIndicator(
                            strokeWidth: 2,
                            color: Colors.white,
                          ),
                        )
                      : const Icon(Icons.download),
                  label: Text(_exporting ? 'Preparing…' : 'Export'),
                ),
              ),
            ],
          ),
        ),
      );

  Widget _buildDateOptions(BuildContext context, StateSetter refreshSheet) {
    final localizations = MaterialLocalizations.of(context);
    final today = DateUtils.dateOnly(DateTime.now());
    final initialDate = _activeDateBound == _ExportDateBound.start
        ? _startDate ?? today
        : _endDate ?? _startDate ?? today;
    final firstDate = _activeDateBound == _ExportDateBound.end &&
            _startDate != null
        ? _startDate!
        : DateTime(1970);
    final startLabel = _startDate == null
        ? 'Start date'
        : localizations.formatMediumDate(_startDate!);
    final endLabel = _endDate == null
        ? 'End date'
        : localizations.formatMediumDate(_endDate!);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Text('Date range', style: TextStyle(fontWeight: FontWeight.w600)),
        const SizedBox(height: 8),
        Wrap(
          spacing: 8,
          children: [
            ChoiceChip(
              label: const Text('All time'),
              selected: _allTime,
              onSelected: (selected) => _updateSheet(
                refreshSheet,
                () => _allTime = true,
              ),
            ),
            ChoiceChip(
              label: const Text('Custom range'),
              selected: !_allTime,
              onSelected: (selected) => _updateSheet(
                refreshSheet,
                () => _allTime = false,
              ),
            ),
          ],
        ),
        if (!_allTime) ...[
          const SizedBox(height: 8),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              ChoiceChip(
                label: Text('From: $startLabel'),
                selected: _activeDateBound == _ExportDateBound.start,
                onSelected: (_) => _updateSheet(
                  refreshSheet,
                  () => _activeDateBound = _ExportDateBound.start,
                ),
              ),
              ChoiceChip(
                label: Text('To: $endLabel'),
                selected: _activeDateBound == _ExportDateBound.end,
                onSelected: (_) => _updateSheet(
                  refreshSheet,
                  () => _activeDateBound = _ExportDateBound.end,
                ),
              ),
            ],
          ),
          const SizedBox(height: 4),
          SizedBox(
            height: 300,
            child: CalendarDatePicker(
              key: ValueKey(
                '$_activeDateBound-${_startDate?.millisecondsSinceEpoch}-'
                '${_endDate?.millisecondsSinceEpoch}',
              ),
              initialDate: initialDate.isAfter(today) ? today : initialDate,
              firstDate: firstDate,
              lastDate: today,
              onDateChanged: (date) => _selectDate(date, refreshSheet),
            ),
          ),
          if (_startDate == null || _endDate == null)
            const Text('Select both dates. Your choices apply immediately.'),
        ],
      ],
    );
  }

  void _selectDate(DateTime date, StateSetter refreshSheet) {
    _updateSheet(refreshSheet, () {
      if (_activeDateBound == _ExportDateBound.start) {
        _startDate = date;
        if (_endDate != null && _endDate!.isBefore(date)) _endDate = null;
        _activeDateBound = _ExportDateBound.end;
      } else if (_startDate == null || date.isBefore(_startDate!)) {
        _startDate = date;
        _endDate = null;
        _activeDateBound = _ExportDateBound.end;
      } else {
        _endDate = date;
      }
    });
  }

  Widget _buildChecklist({
    required StateSetter refreshSheet,
    required double width,
    required String title,
    required List<({String id, String label})> options,
    required Set<String> selected,
  }) {
    final selectedCount =
        options.where((item) => selected.contains(item.id)).length;
    return SizedBox(
      width: width,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  '$title ($selectedCount/${options.length})',
                  style: const TextStyle(fontWeight: FontWeight.w600),
                ),
              ),
              TextButton(
                onPressed: options.isEmpty
                    ? null
                    : () => _updateSheet(refreshSheet, () {
                        selected
                          ..clear()
                          ..addAll(options.map((item) => item.id));
                      }),
                child: const Text('Select all'),
              ),
              TextButton(
                onPressed: selected.isEmpty
                    ? null
                    : () => _updateSheet(refreshSheet, selected.clear),
                child: const Text('Clear'),
              ),
            ],
          ),
          SizedBox(
            height: 112,
            child: options.isEmpty
                ? const Align(
                    alignment: Alignment.centerLeft,
                    child: Text('No options available.'),
                  )
                : ListView.builder(
                    itemCount: options.length,
                    itemBuilder: (context, index) {
                      final option = options[index];
                      return CheckboxListTile(
                        dense: true,
                        visualDensity: VisualDensity.compact,
                        contentPadding: EdgeInsets.zero,
                        controlAffinity: ListTileControlAffinity.leading,
                        title: Text(
                          option.label,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                        value: selected.contains(option.id),
                        onChanged: (checked) => _updateSheet(refreshSheet, () {
                          if (checked == true) {
                            selected.add(option.id);
                          } else {
                            selected.remove(option.id);
                          }
                        }),
                      );
                    },
                  ),
          ),
        ],
      ),
    );
  }

  Future<void> _startExport(
    StateSetter refreshSheet,
    bool Function() isSheetOpen,
  ) async {
    if (_selectedDeviceIds.isEmpty || _selectedSensors.isEmpty) {
      _updateSheet(refreshSheet, () {
        _exportError = 'Select at least one device and one sensor.';
        _exportStatus = null;
      });
      return;
    }

    _updateSheet(refreshSheet, () {
      _exporting = true;
      _exportError = null;
      _exportStatus = 'Creating export…';
    });
    try {
      final state = context.read<AppState>();
      final payload = <String, Object?>{
        'id_dispositivos': _selectedDeviceIds.toList()..sort(),
        'sensores': _selectedSensors.toList()..sort(),
      };
      if (!_allTime) {
        if (_startDate == null || _endDate == null) {
          throw StateError('Select both dates for the custom range.');
        }
        final start = DateTime(
          _startDate!.year,
          _startDate!.month,
          _startDate!.day,
        );
        final end = DateTime(_endDate!.year, _endDate!.month, _endDate!.day + 1);
        payload['desde'] = start.toUtc().toIso8601String();
        payload['hasta'] = end.toUtc().toIso8601String();
      }
      final created = await state.createTelemetryExport(
        widget.idApplication,
        payload,
      );
      final exportId = created['id_exportacion'] as String;
      if (isSheetOpen()) {
        _updateSheet(refreshSheet, () {
          _exportStatus = 'Export queued. Preparing CSV…';
        });
      }
      while (mounted) {
        await Future<void>.delayed(const Duration(seconds: 2));
        if (!mounted) return;
        final job = await state.telemetryExport(exportId);
        switch (job['status']) {
          case 'PENDING':
            if (isSheetOpen()) {
              _updateSheet(refreshSheet, () => _exportStatus = 'Export queued…');
            }
            break;
          case 'PROCESSING':
            if (isSheetOpen()) {
              _updateSheet(refreshSheet, () => _exportStatus = 'Preparing CSV…');
            }
            break;
          case 'FAILED':
            throw StateError(
              job['error'] as String? ?? 'The export could not be generated.',
            );
          case 'EXPIRED':
            throw StateError('The export file has expired. Please export again.');
          case 'COMPLETED':
            final downloadPath = job['download_url'] as String?;
            if (downloadPath == null) {
              throw StateError('The export is ready but has no download link.');
            }
            await downloadExport(state.telemetryExportDownloadUri(downloadPath));
            if (mounted && isSheetOpen()) {
              _updateSheet(refreshSheet, () => _exportStatus = 'Download started.');
            }
            return;
          default:
            throw StateError('Unknown export status: ${job['status']}');
        }
      }
    } catch (error) {
      if (mounted && isSheetOpen()) {
        _updateSheet(refreshSheet, () => _exportError = error.toString());
      }
    } finally {
      if (mounted) {
        setState(() => _exporting = false);
        if (isSheetOpen()) refreshSheet(() {});
      }
    }
  }
}

class _AddSensorDialog extends StatefulWidget {
  const _AddSensorDialog({required this.variables});

  final List<TelemetryVariable> variables;

  @override
  State<_AddSensorDialog> createState() => _AddSensorDialogState();
}

class _AddSensorDialogState extends State<_AddSensorDialog> {
  final _formKey = GlobalKey<FormState>();
  String? _selectionKey;

  void _save() {
    if (!_formKey.currentState!.validate()) return;
    final selected = widget.variables.firstWhere(
      (item) => item.selectionKey == _selectionKey,
    );
    Navigator.pop(context, <String, Object?>{
      'id_dispositivo': selected.idDispositivo,
      'titulo': _variableTitle(selected.variable),
      'variable': selected.variable,
      'configuracion': <String, Object?>{
        'tipo_datos': selected.tipoDatos,
      },
    });
  }

  @override
  Widget build(BuildContext context) => AlertDialog(
        title: const Text('Add sensor'),
        content: SizedBox(
          width: 420,
          child: Form(
            key: _formKey,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                DropdownButtonFormField<String>(
                  initialValue: _selectionKey,
                  decoration: const InputDecoration(
                    labelText: 'Sensor',
                  ),
                  items: widget.variables
                      .map(
                        (item) => DropdownMenuItem(
                          value: item.selectionKey,
                          child: Text(_variableTitle(item.variable)),
                        ),
                      )
                      .toList(growable: false),
                  onChanged: (value) => setState(() => _selectionKey = value),
                  validator: (value) =>
                      value == null ? 'Select a sensor.' : null,
                ),
              ],
            ),
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Cancel'),
          ),
          FilledButton(onPressed: _save, child: const Text('Add')),
        ],
      );
}

class _ChartsDashboardTab extends StatelessWidget {
  const _ChartsDashboardTab({
    required this.idApplication,
    required this.charts,
    required this.variables,
    required this.connectionGeneration,
    required this.onAddChart,
    required this.onDeleteChart,
  });

  final String idApplication;
  final List<Map<String, Object?>> charts;
  final List<TelemetryVariable> variables;
  final int connectionGeneration;
  final Future<void> Function() onAddChart;
  final Future<void> Function(int index) onDeleteChart;

  @override
  Widget build(BuildContext context) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Align(
            alignment: Alignment.centerRight,
            child: FilledButton.icon(
              onPressed: onAddChart,
              icon: const Icon(Icons.add),
              label: const Text('Add chart'),
            ),
          ),
          const SizedBox(height: 12),
          Expanded(
            child: charts.isEmpty
                ? const _ConfigurationPlaceholder(
                    icon: Icons.show_chart,
                    title: 'No charts added',
                    count: 0,
                    message: 'Add a chart to prepare its visualization.',
                  )
                : GridView.builder(
                    itemCount: charts.length,
                    gridDelegate:
                        const SliverGridDelegateWithMaxCrossAxisExtent(
                      maxCrossAxisExtent: 760,
                      mainAxisExtent: 390,
                      mainAxisSpacing: 12,
                      crossAxisSpacing: 12,
                    ),
                    itemBuilder: (context, index) {
                      final chart = charts[index];
                      TelemetryVariable? liveVariable;
                      for (final item in variables) {
                        if (item.idDispositivo == chart['id_dispositivo'] &&
                            item.variable == chart['variable']) {
                          liveVariable = item;
                          break;
                        }
                      }
                      return _HistoricalChartCard(
                        key: ValueKey(
                          '${chart['id_dispositivo']}::${chart['variable']}::${chart['orden']}',
                        ),
                        idApplication: idApplication,
                        definition: chart,
                        liveVariable: liveVariable,
                        connectionGeneration: connectionGeneration,
                        onDelete: () => onDeleteChart(index),
                      );
                    },
                  ),
          ),
        ],
      );
}

class _HistoricalChartCard extends StatefulWidget {
  const _HistoricalChartCard({
    required this.idApplication,
    required this.definition,
    required this.connectionGeneration,
    required this.onDelete,
    this.liveVariable,
    super.key,
  });

  final String idApplication;
  final Map<String, Object?> definition;
  final TelemetryVariable? liveVariable;
  final int connectionGeneration;
  final Future<void> Function() onDelete;

  @override
  State<_HistoricalChartCard> createState() => _HistoricalChartCardState();
}

class _HistoricalChartCardState extends State<_HistoricalChartCard> {
  String _range = '24h';
  TelemetryHistory? _history;
  bool _loading = true;
  String? _error;

  String get _deviceId => '${widget.definition['id_dispositivo']}';
  String get _variable => '${widget.definition['variable']}';

  @override
  void initState() {
    super.initState();
    Future.microtask(_load);
  }

  @override
  void didUpdateWidget(covariant _HistoricalChartCard oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.connectionGeneration != oldWidget.connectionGeneration &&
        oldWidget.connectionGeneration != 0) {
      _load();
      return;
    }
    final live = widget.liveVariable;
    if (live != null &&
        live.fechaMedicion != oldWidget.liveVariable?.fechaMedicion) {
      _applyLive(live);
    }
  }

  Future<void> _load() async {
    if (!mounted) return;
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final history = await context.read<AppState>().loadTelemetryHistory(
            idAplicacion: widget.idApplication,
            idDispositivo: _deviceId,
            variable: _variable,
            range: _range,
          );
      if (mounted) setState(() => _history = history);
    } catch (error) {
      if (mounted) setState(() => _error = error.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  void _applyLive(TelemetryVariable live) {
    final numeric = live.valor;
    final history = _history;
    if (numeric is! num || history == null) return;
    final cutoff = DateTime.now().toUtc().subtract(_rangeDuration(_range));
    final points = history.points
        .where((point) => point.timestamp.isAfter(cutoff))
        .toList();
    final next = TelemetryPoint(
      timestamp: live.fechaMedicion,
      value: numeric.toDouble(),
    );
    final window = _bucketDuration(_range);
    if (points.isNotEmpty &&
        next.timestamp.difference(points.last.timestamp).abs() <= window) {
      points[points.length - 1] = next;
    } else {
      points.add(next);
    }
    setState(() {
      _history = TelemetryHistory(
        variable: history.variable,
        unit: history.unit,
        range: history.range,
        points: points,
      );
    });
  }

  @override
  Widget build(BuildContext context) {
    final config = Map<String, Object?>.from(
      widget.definition['configuracion'] as Map? ?? const {},
    );
    return Card(
      clipBehavior: Clip.antiAlias,
      child: Padding(
        padding: const EdgeInsets.fromLTRB(16, 12, 8, 12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        '${widget.definition['titulo']}',
                        style: Theme.of(context).textTheme.titleMedium,
                      ),
                      Text(
                        _history?.unit == null
                            ? _variableTitle(_variable)
                            : '${_variableTitle(_variable)} · ${_history!.unit}',
                        style: Theme.of(context).textTheme.bodySmall,
                      ),
                    ],
                  ),
                ),
                DropdownButtonHideUnderline(
                  child: DropdownButton<String>(
                    value: _range,
                    items: _historyRanges
                        .map(
                          (item) => DropdownMenuItem(
                            value: item.$1,
                            child: Text(item.$2),
                          ),
                        )
                        .toList(growable: false),
                    onChanged: (value) {
                      if (value == null || value == _range) return;
                      setState(() => _range = value);
                      _load();
                    },
                  ),
                ),
                PopupMenuButton<String>(
                  tooltip: 'Chart options',
                  onSelected: (_) => widget.onDelete(),
                  itemBuilder: (_) => const [
                    PopupMenuItem(value: 'delete', child: Text('Delete')),
                  ],
                ),
              ],
            ),
            const SizedBox(height: 8),
            Expanded(child: _chartBody('${config['chart_type']}')),
          ],
        ),
      ),
    );
  }

  Widget _chartBody(String chartType) {
    if (_loading) return const Center(child: CircularProgressIndicator());
    if (_error != null) {
      return Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(Icons.error_outline),
            const SizedBox(height: 8),
            const Text('Unable to load historical data.'),
            TextButton(onPressed: _load, child: const Text('Retry')),
          ],
        ),
      );
    }
    final points = _history?.points ?? const <TelemetryPoint>[];
    if (points.isEmpty) {
      return const Center(child: Text('No data available for this range.'));
    }
    return LayoutBuilder(
      builder: (context, constraints) => _TelemetryLineChart(
        points: points,
        range: _range,
        unit: _history?.unit,
        chartType: chartType,
        width: constraints.maxWidth,
      ),
    );
  }
}

class _TelemetryLineChart extends StatelessWidget {
  const _TelemetryLineChart({
    required this.points,
    required this.range,
    required this.chartType,
    required this.width,
    this.unit,
  });

  final List<TelemetryPoint> points;
  final String range;
  final String chartType;
  final String? unit;
  final double width;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final minValue =
        points.map((point) => point.value).reduce((a, b) => a < b ? a : b);
    final maxValue =
        points.map((point) => point.value).reduce((a, b) => a > b ? a : b);
    final rawSpan = maxValue - minValue;
    final margin = rawSpan == 0
        ? (maxValue.abs() * .05).clamp(.1, double.infinity)
        : rawSpan * .08;
    final minY = minValue - margin;
    final maxY = maxValue + margin;
    final yInterval = ((maxY - minY) / 5).clamp(.000001, double.infinity);
    final precision = _axisPrecision(maxY - minY);
    final start = points.first.timestamp.millisecondsSinceEpoch.toDouble();
    final end = points.last.timestamp.millisecondsSinceEpoch.toDouble();
    final labelCount = width < 420
        ? 3
        : width < 700
            ? 5
            : 7;
    final xInterval =
        ((end - start) / labelCount).clamp(1, double.infinity).toDouble();
    final spots = points
        .map((point) => FlSpot(
              point.timestamp.millisecondsSinceEpoch.toDouble(),
              point.value,
            ))
        .toList(growable: false);

    return Padding(
      padding: const EdgeInsets.only(top: 8, right: 12),
      child: LineChart(
        LineChartData(
          minX: start,
          maxX: end == start ? start + 1 : end,
          minY: minY,
          maxY: maxY,
          gridData: FlGridData(
            drawVerticalLine: false,
            horizontalInterval: yInterval,
          ),
          borderData: FlBorderData(show: false),
          titlesData: FlTitlesData(
            topTitles: const AxisTitles(
              sideTitles: SideTitles(showTitles: false),
            ),
            rightTitles: const AxisTitles(
              sideTitles: SideTitles(showTitles: false),
            ),
            leftTitles: AxisTitles(
              axisNameWidget: unit == null ? null : Text(unit!),
              axisNameSize: unit == null ? 0 : 20,
              sideTitles: SideTitles(
                showTitles: true,
                reservedSize: 46,
                interval: yInterval,
                getTitlesWidget: (value, meta) => Text(
                  value.toStringAsFixed(precision),
                  style: Theme.of(context).textTheme.labelSmall,
                ),
              ),
            ),
            bottomTitles: AxisTitles(
              sideTitles: SideTitles(
                showTitles: true,
                reservedSize: range == '24h' ? 38 : 30,
                interval: xInterval,
                getTitlesWidget: (value, meta) => SideTitleWidget(
                  meta: meta,
                  child: Text(
                    _formatAxisDate(
                      DateTime.fromMillisecondsSinceEpoch(value.round()),
                      range,
                    ),
                    textAlign: TextAlign.center,
                    style: Theme.of(context).textTheme.labelSmall,
                  ),
                ),
              ),
            ),
          ),
          lineTouchData: LineTouchData(
            touchTooltipData: LineTouchTooltipData(
              getTooltipItems: (touched) => touched
                  .map(
                    (spot) => LineTooltipItem(
                      '${spot.y.toStringAsFixed(precision)}${unit == null ? '' : ' $unit'}\n'
                      '${_formatTooltipDate(DateTime.fromMillisecondsSinceEpoch(spot.x.round()))}',
                      TextStyle(color: scheme.onInverseSurface),
                    ),
                  )
                  .toList(growable: false),
            ),
          ),
          lineBarsData: [
            LineChartBarData(
              spots: spots,
              isCurved: chartType != 'BAR',
              curveSmoothness: .2,
              color: scheme.primary,
              barWidth: chartType == 'BAR' ? 4 : 2.5,
              isStrokeCapRound: true,
              dotData: const FlDotData(show: false),
              belowBarData: BarAreaData(
                show: chartType == 'AREA',
                color: scheme.primaryContainer.withValues(alpha: .55),
              ),
            ),
          ],
        ),
        duration: const Duration(milliseconds: 250),
      ),
    );
  }
}

const _historyRanges = <(String, String)>[
  ('1m', '1 min'),
  ('5m', '5 min'),
  ('15m', '15 min'),
  ('30m', '30 min'),
  ('1h', '1 h'),
  ('3h', '3 h'),
  ('6h', '6 h'),
  ('12h', '12 h'),
  ('24h', '24 h'),
  ('7d', '7 days'),
  ('30d', '30 days'),
];

Duration _rangeDuration(String range) => switch (range) {
      '1m' => const Duration(minutes: 1),
      '5m' => const Duration(minutes: 5),
      '15m' => const Duration(minutes: 15),
      '30m' => const Duration(minutes: 30),
      '1h' => const Duration(hours: 1),
      '3h' => const Duration(hours: 3),
      '6h' => const Duration(hours: 6),
      '12h' => const Duration(hours: 12),
      '24h' => const Duration(hours: 24),
      '7d' => const Duration(days: 7),
      _ => const Duration(days: 30),
    };

Duration _bucketDuration(String range) => switch (range) {
      '1m' => const Duration(milliseconds: 100),
      '5m' => const Duration(milliseconds: 500),
      '15m' => const Duration(seconds: 1),
      '30m' => const Duration(seconds: 2),
      '1h' => const Duration(seconds: 5),
      '3h' => const Duration(seconds: 15),
      '6h' => const Duration(seconds: 30),
      '12h' => const Duration(minutes: 1),
      '24h' => const Duration(minutes: 2),
      '7d' => const Duration(minutes: 15),
      _ => const Duration(hours: 1),
    };

int _axisPrecision(double span) => span >= 100
    ? 0
    : span >= 10
        ? 1
        : 2;

String _formatAxisDate(DateTime date, String range) {
  final local = date.toLocal();
  final hour = local.hour.toString().padLeft(2, '0');
  final minute = local.minute.toString().padLeft(2, '0');
  final second = local.second.toString().padLeft(2, '0');
  if (range == '1m' || range == '5m' || range == '15m' || range == '30m') {
    return range == '1m' ? '$hour:$minute:$second' : '$hour:$minute';
  }
  if (range == '24h') {
    return local.hour == 0
        ? '${local.day} ${_month(local.month)}\n$hour:$minute'
        : '$hour:$minute';
  }
  if (range == '7d' || range == '30d') {
    return '${local.day.toString().padLeft(2, '0')} ${_month(local.month)}';
  }
  return '$hour:$minute';
}

String _formatTooltipDate(DateTime date) {
  final local = date.toLocal();
  final day = local.day.toString().padLeft(2, '0');
  final hour = local.hour.toString().padLeft(2, '0');
  final minute = local.minute.toString().padLeft(2, '0');
  final second = local.second.toString().padLeft(2, '0');
  return '$day ${_month(local.month)} ${local.year}, $hour:$minute:$second';
}

String _month(int month) => const [
      'Jan',
      'Feb',
      'Mar',
      'Apr',
      'May',
      'Jun',
      'Jul',
      'Aug',
      'Sep',
      'Oct',
      'Nov',
      'Dec',
    ][month - 1];

class _AddChartDialog extends StatefulWidget {
  const _AddChartDialog({required this.variables});

  final List<TelemetryVariable> variables;

  @override
  State<_AddChartDialog> createState() => _AddChartDialogState();
}

class _AddChartDialogState extends State<_AddChartDialog> {
  final _formKey = GlobalKey<FormState>();
  final _titleController = TextEditingController();
  String? _selectionKey;
  String _chartType = 'LINE';
  int _width = 2;
  int _height = 2;

  @override
  void dispose() {
    _titleController.dispose();
    super.dispose();
  }

  void _save() {
    if (!_formKey.currentState!.validate()) return;
    final selected = widget.variables.firstWhere(
      (item) => item.selectionKey == _selectionKey,
    );
    Navigator.pop(context, <String, Object?>{
      'id_dispositivo': selected.idDispositivo,
      'titulo': _titleController.text.trim(),
      'variable': selected.variable,
      'configuracion': <String, Object?>{
        'tipo_datos': selected.tipoDatos,
        'chart_type': _chartType,
      },
      'ancho': _width,
      'alto': _height,
    });
  }

  @override
  Widget build(BuildContext context) => AlertDialog(
        title: const Text('Add chart'),
        content: SizedBox(
          width: 460,
          child: Form(
            key: _formKey,
            child: SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  TextFormField(
                    controller: _titleController,
                    decoration: const InputDecoration(labelText: 'Title'),
                    maxLength: 100,
                    validator: (value) => value == null || value.trim().isEmpty
                        ? 'Enter a chart title.'
                        : null,
                  ),
                  DropdownButtonFormField<String>(
                    initialValue: _selectionKey,
                    decoration: const InputDecoration(labelText: 'Sensor'),
                    items: widget.variables
                        .map(
                          (item) => DropdownMenuItem(
                            value: item.selectionKey,
                            child: Text(_variableTitle(item.variable)),
                          ),
                        )
                        .toList(growable: false),
                    onChanged: (value) => setState(() => _selectionKey = value),
                    validator: (value) =>
                        value == null ? 'Select a sensor.' : null,
                  ),
                  const SizedBox(height: 12),
                  DropdownButtonFormField<String>(
                    initialValue: _chartType,
                    decoration: const InputDecoration(labelText: 'Chart type'),
                    items: const [
                      DropdownMenuItem(value: 'LINE', child: Text('Line')),
                      DropdownMenuItem(value: 'AREA', child: Text('Area')),
                      DropdownMenuItem(value: 'BAR', child: Text('Bar')),
                    ],
                    onChanged: (value) => setState(() => _chartType = value!),
                  ),
                  const SizedBox(height: 12),
                  Row(
                    children: [
                      Expanded(
                        child: DropdownButtonFormField<int>(
                          initialValue: _width,
                          decoration: const InputDecoration(labelText: 'Width'),
                          items: _sizeItems,
                          onChanged: (value) => setState(() => _width = value!),
                        ),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: DropdownButtonFormField<int>(
                          initialValue: _height,
                          decoration:
                              const InputDecoration(labelText: 'Height'),
                          items: _sizeItems,
                          onChanged: (value) =>
                              setState(() => _height = value!),
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Cancel'),
          ),
          FilledButton(onPressed: _save, child: const Text('Add')),
        ],
      );

  static const _sizeItems = [
    DropdownMenuItem(value: 1, child: Text('Small')),
    DropdownMenuItem(value: 2, child: Text('Medium')),
    DropdownMenuItem(value: 3, child: Text('Large')),
    DropdownMenuItem(value: 4, child: Text('Extra large')),
  ];
}

String _variableTitle(String value) => value
    .split('_')
    .where((part) => part.isNotEmpty)
    .map((part) => '${part[0].toUpperCase()}${part.substring(1)}')
    .join(' ');

String _formatMeasurementDate(DateTime value) {
  const months = [
    'Jan',
    'Feb',
    'Mar',
    'Apr',
    'May',
    'Jun',
    'Jul',
    'Aug',
    'Sep',
    'Oct',
    'Nov',
    'Dec',
  ];
  final local = value.toLocal();
  final hour = local.hour % 12 == 0 ? 12 : local.hour % 12;
  final minute = local.minute.toString().padLeft(2, '0');
  final period = local.hour >= 12 ? 'PM' : 'AM';
  return '${months[local.month - 1]} ${local.day}, ${local.year} at $hour:$minute $period';
}

class _ConfigurationPlaceholder extends StatelessWidget {
  const _ConfigurationPlaceholder({
    required this.icon,
    required this.title,
    required this.count,
    required this.message,
  });

  final IconData icon;
  final String title;
  final int count;
  final String message;

  @override
  Widget build(BuildContext context) => Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, size: 56),
            const SizedBox(height: 12),
            Text(title, style: Theme.of(context).textTheme.titleMedium),
            const SizedBox(height: 6),
            Text(count == 0
                ? message
                : '$count configured item${count == 1 ? '' : 's'}'),
          ],
        ),
      );
}
