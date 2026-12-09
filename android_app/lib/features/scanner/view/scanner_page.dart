import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';
import 'package:mobile_scanner/mobile_scanner.dart';

import '../../../app/router.dart';
import '../../../app/widgets.dart';
import '../../../data/api.dart';
import '../../../data/format.dart' as f;
import '../../products/bloc/selection_cubit.dart';
import '../bloc/scanner_cubit.dart';
import 'product_sheet.dart';

class ScannerPage extends StatelessWidget {
  const ScannerPage({super.key});

  @override
  Widget build(BuildContext context) => BlocProvider(
    create: (c) => ScannerCubit(c.read<Api>()),
    child: const ScannerView(),
  );
}

class ScannerView extends StatefulWidget {
  const ScannerView({super.key});

  @override
  State<ScannerView> createState() => _ScannerViewState();
}

class _ScannerViewState extends State<ScannerView> {
  final _cam = MobileScannerController(
    formats: const [BarcodeFormat.qrCode],
    detectionSpeed: DetectionSpeed.noDuplicates,
  );
  String _last = '';
  DateTime _lastAt = DateTime(0);

  @override
  void initState() {
    super.initState();
    tab.addListener(_onTab);
  }

  @override
  void dispose() {
    tab.removeListener(_onTab);
    _cam.dispose();
    super.dispose();
  }

  // камера работает только на своей вкладке
  void _onTab() => tab.value == Tabs.scan ? _cam.start() : _cam.stop();

  void _onDetect(BarcodeCapture cap) {
    final code = cap.barcodes.firstOrNull?.rawValue;
    final cubit = context.read<ScannerCubit>();
    if (code == null || cubit.busy) return;
    final now = DateTime.now();
    if (code == _last && now.difference(_lastAt).inSeconds < 3) return;
    _last = code;
    _lastAt = now;
    HapticFeedback.mediumImpact();
    cubit.lookup(code);
  }

  Future<void> _onState(BuildContext context, ScanState s) async {
    final cubit = context.read<ScannerCubit>();
    final sel = context.read<SelectionCubit>();
    switch (s.status) {
      case ScanStatus.found:
        final p = s.product!;
        if (p.stale != null) HapticFeedback.heavyImpact();
        final act = await showModalBottomSheet<SheetAction>(
          context: context,
          isScrollControlled: true,
          builder: (_) => ProductSheet(product: p, inBatch: sel.state.length),
        );
        if (!context.mounted) return;
        if (act == SheetAction.print) {
          HapticFeedback.lightImpact();
          // устаревший: перепечатать столько, сколько висит
          if (!sel.has(p.id)) sel.add(p, p.stale?.copies ?? 1);
          context.push('/print');
        } else if (act == SheetAction.more) {
          sel.add(p);
          final n = sel.state.length;
          snack(
            context,
            'Добавлено. В пачке $n ${f.plural(n, 'товар', 'товара', 'товаров')}',
          );
        }
        cubit.reset();
      case ScanStatus.notFound:
        snack(context, 'Товар с этим QR не найден');
        cubit.reset();
      case ScanStatus.error:
        snack(
          context,
          s.error!.message,
          action: 'Повторить',
          onAction: () => cubit.lookup(s.code),
        );
        cubit.reset();
      default:
    }
  }

  Future<void> _manual() async {
    final code = await showModalBottomSheet<String>(
      context: context,
      isScrollControlled: true,
      builder: (_) => const ManualSheet(),
    );
    if (code != null && mounted) context.read<ScannerCubit>().lookup(code);
  }

  @override
  Widget build(BuildContext context) {
    final n = context.select((SelectionCubit c) => c.state.length);
    final looking = context.select(
      (ScannerCubit c) => c.state.status == ScanStatus.looking,
    );
    return BlocListener<ScannerCubit, ScanState>(
      listener: _onState,
      child: AnnotatedRegion(
        value: SystemUiOverlayStyle.light,
        child: Scaffold(
          backgroundColor: Colors.black,
          body: Stack(
            fit: StackFit.expand,
            children: [
              MobileScanner(
                controller: _cam,
                onDetect: _onDetect,
                errorBuilder: (_, e) => _CameraError(e, onManual: _manual),
              ),
              IgnorePointer(
                child: CustomPaint(painter: _Frame(busy: looking)),
              ),
              SafeArea(
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(16, 8, 8, 16),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          const Expanded(
                            child: Text(
                              'Сканер',
                              style: TextStyle(
                                color: Colors.white,
                                fontSize: 22,
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                          ),
                          ValueListenableBuilder(
                            valueListenable: _cam,
                            builder: (_, st, _) => IconButton(
                              tooltip: 'Фонарик',
                              color: Colors.white,
                              isSelected: st.torchState == TorchState.on,
                              icon: const Icon(Icons.flashlight_off_rounded),
                              selectedIcon: const Icon(
                                Icons.flashlight_on_rounded,
                              ),
                              onPressed: st.torchState == TorchState.unavailable
                                  ? null
                                  : _cam.toggleTorch,
                            ),
                          ),
                        ],
                      ),
                      const Spacer(),
                      Text(
                        looking
                            ? 'Ищем товар…'
                            : 'Наведите камеру на QR ценника',
                        style: const TextStyle(
                          color: Colors.white,
                          fontSize: 16,
                        ),
                      ),
                      const SizedBox(height: 16),
                      Row(
                        children: [
                          Expanded(
                            child: OutlinedButton.icon(
                              style: OutlinedButton.styleFrom(
                                foregroundColor: Colors.white,
                                side: const BorderSide(color: Colors.white54),
                              ),
                              onPressed: _manual,
                              icon: const Icon(Icons.keyboard_rounded),
                              label: const Text('Ввести ссылку'),
                            ),
                          ),
                          if (n > 0) ...[
                            const SizedBox(width: 12),
                            Expanded(
                              child: FilledButton.icon(
                                onPressed: () => context.push('/print'),
                                icon: const Icon(Icons.print_rounded),
                                label: Text('Печать · $n'),
                              ),
                            ),
                          ],
                          const SizedBox(width: 8),
                        ],
                      ),
                    ],
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// Затемнение вокруг квадрата и уголки рамки.
class _Frame extends CustomPainter {
  _Frame({required this.busy});

  final bool busy;

  @override
  void paint(Canvas canvas, Size size) {
    final side = size.shortestSide * .68;
    final r = Rect.fromCenter(
      center: Offset(size.width / 2, size.height * .44),
      width: side,
      height: side,
    );
    final hole = RRect.fromRectAndRadius(r, const Radius.circular(16));
    canvas.drawPath(
      Path.combine(
        PathOperation.difference,
        Path()..addRect(Offset.zero & size),
        Path()..addRRect(hole),
      ),
      Paint()..color = Colors.black54,
    );
    final p = Paint()
      ..color = busy ? const Color(0xFFB8DC4A) : Colors.white
      ..style = PaintingStyle.stroke
      ..strokeWidth = 4
      ..strokeCap = StrokeCap.round;
    const k = 28.0;
    for (final (c, dx, dy) in [
      (r.topLeft, 1.0, 1.0),
      (r.topRight, -1.0, 1.0),
      (r.bottomLeft, 1.0, -1.0),
      (r.bottomRight, -1.0, -1.0),
    ]) {
      canvas.drawPath(
        Path()
          ..moveTo(c.dx, c.dy + dy * k)
          ..lineTo(c.dx, c.dy + dy * 16)
          ..arcToPoint(
            Offset(c.dx + dx * 16, c.dy),
            radius: const Radius.circular(16),
            clockwise: dx * dy > 0,
          )
          ..lineTo(c.dx + dx * k, c.dy),
        p,
      );
    }
  }

  @override
  bool shouldRepaint(_Frame old) => old.busy != busy;
}

class _CameraError extends StatelessWidget {
  const _CameraError(this.e, {required this.onManual});

  final MobileScannerException e;
  final VoidCallback onManual;

  @override
  Widget build(BuildContext context) {
    final denied = e.errorCode == MobileScannerErrorCode.permissionDenied;
    return ColoredBox(
      color: Colors.black,
      child: Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Text(
            denied
                ? 'Нет доступа к камере. Разрешите его в настройках Android или введите ссылку вручную.'
                : 'Камера недоступна. Введите ссылку с ценника вручную.',
            style: const TextStyle(color: Colors.white70, fontSize: 14),
          ),
        ),
      ),
    );
  }
}

class ManualSheet extends StatefulWidget {
  const ManualSheet({super.key});

  @override
  State<ManualSheet> createState() => _ManualSheetState();
}

class _ManualSheetState extends State<ManualSheet> {
  final _c = TextEditingController();

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  void _submit() {
    if (_c.text.trim().isNotEmpty) Navigator.pop(context, _c.text.trim());
  }

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: EdgeInsets.fromLTRB(
        16,
        0,
        16,
        16 + MediaQuery.viewInsetsOf(context).bottom,
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text('Ссылка из QR', style: Theme.of(context).textTheme.titleMedium),
          const SizedBox(height: 12),
          TextField(
            controller: _c,
            autofocus: true,
            keyboardType: TextInputType.url,
            textInputAction: TextInputAction.search,
            onSubmitted: (_) => _submit(),
            decoration: const InputDecoration(
              hintText: 'https://activ.kz/shop/shorturl/…',
              prefixIcon: Icon(Icons.link_rounded),
            ),
          ),
          const SizedBox(height: 12),
          SizedBox(
            width: double.infinity,
            child: FilledButton(
              onPressed: _submit,
              child: const Text('Найти товар'),
            ),
          ),
        ],
      ),
    );
  }
}
