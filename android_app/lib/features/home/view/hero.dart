import 'dart:async';
import 'dart:math' as math;
import 'dart:ui' show lerpDouble;

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:sensors_plus/sensors_plus.dart';

import '../../../app/theme.dart';

class HeroSlide {
  const HeroSlide({
    required this.title,
    required this.subtitle,
    required this.action,
    required this.onTap,
  });

  final String title;
  final String subtitle;
  final String action;
  final VoidCallback onTap;
}

/// Hero главной: световые ленты, парящий 3D-ценник, карусель из слайдов.
class HeroStage extends StatefulWidget {
  const HeroStage({super.key, required this.slides, this.tilt});

  final List<HeroSlide> slides;

  /// Акселерометр; в тестах подменяется пустым потоком.
  final Stream<AccelerometerEvent>? tilt;

  @override
  State<HeroStage> createState() => _HeroStageState();
}

class _HeroStageState extends State<HeroStage> with TickerProviderStateMixin {
  late final _drift = AnimationController(
    vsync: this,
    duration: const Duration(seconds: 12),
  );
  late final _float = AnimationController(
    vsync: this,
    duration: const Duration(seconds: 2),
  );
  final _pages = PageController();
  StreamSubscription<AccelerometerEvent>? _sub;
  double _page = 0;
  // наклон: цель от акселерометра и сглаженное значение
  double _tx = 0, _ty = 0, _ax = 0, _ay = 0;
  bool _still = false;

  @override
  void initState() {
    super.initState();
    _pages.addListener(() => setState(() => _page = _pages.page ?? 0));
    _drift.addListener(_smooth);
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final still = MediaQuery.disableAnimationsOf(context);
    if (still == _still && (_drift.isAnimating || still)) return;
    _still = still;
    if (still) {
      _drift.stop();
      _float.stop();
      _sub?.cancel();
      _sub = null;
    } else {
      _drift.repeat();
      _float.repeat(reverse: true); // 2s туда + 2s обратно = период 4s
      _sub ??= (widget.tilt ?? accelerometerEventStream()).listen(
        (e) {
          const k = .18;
          _ty = (-e.x / 9.8 * .35).clamp(-k, k);
          _tx = ((e.z - 4) / 9.8 * .35).clamp(-k, k);
        },
        onError: (_) {}, // нет датчика: остаётся только покачивание
      );
    }
  }

  void _smooth() {
    _ax = lerpDouble(_ax, _tx, .08)!;
    _ay = lerpDouble(_ay, _ty, .08)!;
  }

  @override
  void dispose() {
    _sub?.cancel();
    _drift.dispose();
    _float.dispose();
    _pages.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final kc = context.kc;
    // ClipRect: размытая полоса не должна вылезать на блоки ниже hero
    return ClipRect(
      child: ColoredBox(
        color: kc.heroBg,
        child: Stack(
          fit: StackFit.expand,
          children: [
            RepaintBoundary(child: CustomPaint(painter: _Ribbons(_drift))),
            // низ hero уходит в чёрный
            const DecoratedBox(
              decoration: BoxDecoration(
                gradient: LinearGradient(
                  begin: Alignment.topCenter,
                  end: Alignment.bottomCenter,
                  stops: [.55, 1],
                  colors: [Colors.transparent, Colors.black],
                ),
              ),
            ),
            PageView.builder(
              controller: _pages,
              itemCount: widget.slides.length,
              onPageChanged: (_) => HapticFeedback.selectionClick(),
              itemBuilder: (_, i) => _Slide(
                slide: widget.slides[i],
                offset: i - _page,
                icon: AnimatedBuilder(
                  animation: Listenable.merge([_float, _drift]),
                  builder: (_, _) => _Tag(
                    lift: Curves.easeInOut.transform(_float.value),
                    phase: _drift.value * 2 * math.pi,
                    ax: _ax,
                    ay: _ay,
                  ),
                ),
              ),
            ),
            if (widget.slides.length > 1)
              Positioned(
                left: 0,
                right: 0,
                bottom: 16,
                child: _Dots(count: widget.slides.length, page: _page),
              ),
          ],
        ),
      ),
    );
  }
}

class _Slide extends StatelessWidget {
  const _Slide({required this.slide, required this.offset, required this.icon});

  final HeroSlide slide;
  final double offset; // -1..1 относительно центра, для параллакса
  final Widget icon;

  @override
  Widget build(BuildContext context) {
    final kc = context.kc;
    return LayoutBuilder(
      builder: (_, c) {
        return Padding(
          padding: const EdgeInsets.fromLTRB(24, 8, 24, 36),
          child: Column(
            children: [
              // иконка занимает всё, что осталось от текста, но не больше 220dp;
              // уезжает медленнее текста: параллакс
              Expanded(
                child: LayoutBuilder(
                  builder: (_, ic) => Center(
                    child: Transform.translate(
                      offset: Offset(offset * c.maxWidth * .35, 0),
                      child: SizedBox.square(
                        dimension: math.min(220.0, ic.maxHeight),
                        child: icon,
                      ),
                    ),
                  ),
                ),
              ),
              const SizedBox(height: 8),
              Text(
                'KCELL · ЦЕННИКИ',
                style: TextStyle(
                  color: kc.kicker,
                  fontSize: 13,
                  fontWeight: FontWeight.w700,
                  letterSpacing: 1.2,
                ),
              ),
              const SizedBox(height: 8),
              Text(
                slide.title,
                textAlign: TextAlign.center,
                style: const TextStyle(
                  color: Colors.white,
                  fontSize: 28,
                  fontWeight: FontWeight.w800,
                  height: 1.15,
                ),
              ),
              const SizedBox(height: 8),
              Text(
                slide.subtitle,
                textAlign: TextAlign.center,
                style: TextStyle(
                  color: Colors.white.withValues(alpha: .7),
                  fontSize: 16,
                ),
              ),
              const SizedBox(height: 16),
              FractionallySizedBox(
                widthFactor: .6,
                child: PillButton(label: slide.action, onTap: slide.onTap),
              ),
            ],
          ),
        );
      },
    );
  }
}

/// Ценник: парение, покачивание, наклон от гироскопа, тень снизу.
class _Tag extends StatelessWidget {
  const _Tag({
    required this.lift,
    required this.phase,
    required this.ax,
    required this.ay,
  });

  final double lift; // 0..1
  final double phase;
  final double ax, ay;

  @override
  Widget build(BuildContext context) {
    final dy = (lift * 2 - 1) * 8; // ±8dp
    final rx = math.sin(phase) * .06 + ax;
    final ry = math.cos(phase) * .06 + ay;
    return Stack(
      alignment: Alignment.center,
      children: [
        Align(
          alignment: const Alignment(0, .95),
          child: FractionallySizedBox(
            widthFactor: .55 - lift * .12,
            child: Container(
              height: 18,
              decoration: BoxDecoration(
                borderRadius: const BorderRadius.all(Radius.elliptical(100, 9)),
                boxShadow: [
                  BoxShadow(
                    color: Colors.black.withValues(alpha: .55 - lift * .2),
                    blurRadius: 18,
                    spreadRadius: 2,
                  ),
                ],
              ),
            ),
          ),
        ),
        Transform.translate(
          offset: Offset(0, -dy),
          child: Transform(
            alignment: Alignment.center,
            transform: Matrix4.identity()
              ..setEntry(3, 2, .0012)
              ..rotateX(rx)
              ..rotateY(ry),
            child: Image.asset(
              'assets/images/hero_tag.png',
              semanticLabel: 'Ценник Kcell',
              filterQuality: FilterQuality.medium,
            ),
          ),
        ),
      ],
    );
  }
}

/// Световые ленты: 4 кривые и размытая малиновая полоса, медленно дрейфуют.
class _Ribbons extends CustomPainter {
  _Ribbons(this.t) : super(repaint: t);

  final Animation<double> t;

  @override
  void paint(Canvas canvas, Size s) {
    final p = t.value * 2 * math.pi;
    canvas.drawPath(
      Path()
        ..moveTo(s.width * .45, s.height * 1.05)
        ..cubicTo(
          s.width * .7,
          s.height * .8,
          s.width * .9,
          s.height * .9,
          s.width * 1.1,
          s.height * (.6 + math.sin(p) * .03),
        ),
      Paint()
        ..color = Brand.crimson.withValues(alpha: .45)
        ..style = PaintingStyle.stroke
        ..strokeWidth = 70
        ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 40),
    );
    for (var i = 0; i < 4; i++) {
      final k = i / 3;
      final ph = p + i * 1.3;
      final y = s.height * (.2 + k * .22);
      canvas.drawPath(
        Path()
          ..moveTo(-20, y + math.sin(ph) * 24)
          ..cubicTo(
            s.width * .3,
            y - 90 + math.cos(ph) * 30,
            s.width * .65,
            y + 110 + math.sin(ph * .8) * 30,
            s.width + 20,
            y + math.cos(ph) * 24,
          ),
        Paint()
          ..color = Color.lerp(
            Brand.purple,
            Brand.crimson,
            k,
          )!.withValues(alpha: .35)
          ..style = PaintingStyle.stroke
          ..strokeWidth = 1 + k,
      );
    }
  }

  @override
  bool shouldRepaint(_Ribbons old) => false;
}

class _Dots extends StatelessWidget {
  const _Dots({required this.count, required this.page});

  final int count;
  final double page;

  @override
  Widget build(BuildContext context) => Row(
    mainAxisAlignment: MainAxisAlignment.center,
    children: [
      for (var i = 0; i < count; i++)
        AnimatedContainer(
          duration: const Duration(milliseconds: 200),
          margin: const EdgeInsets.symmetric(horizontal: 3),
          width: page.round() == i ? 20 : 6,
          height: 6,
          decoration: BoxDecoration(
            color: Colors.white.withValues(alpha: page.round() == i ? .9 : .35),
            borderRadius: BorderRadius.circular(3),
          ),
        ),
    ],
  );
}

/// Стеклянная кнопка-пилюля: при нажатии сжимается и даёт haptic.
class PillButton extends StatefulWidget {
  const PillButton({super.key, required this.label, required this.onTap});

  final String label;
  final VoidCallback onTap;

  @override
  State<PillButton> createState() => _PillButtonState();
}

class _PillButtonState extends State<PillButton> {
  bool _down = false;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      button: true,
      label: widget.label,
      child: GestureDetector(
        onTapDown: (_) => setState(() => _down = true),
        onTapCancel: () => setState(() => _down = false),
        onTapUp: (_) => setState(() => _down = false),
        onTap: () {
          HapticFeedback.lightImpact();
          widget.onTap();
        },
        child: AnimatedScale(
          scale: _down ? .96 : 1,
          duration: const Duration(milliseconds: 120),
          child: Container(
            height: 56,
            alignment: Alignment.center,
            decoration: BoxDecoration(
              color: Colors.white.withValues(alpha: .14),
              borderRadius: BorderRadius.circular(28),
              border: Border.all(color: Colors.white.withValues(alpha: .18)),
            ),
            child: ExcludeSemantics(
              child: Text(
                widget.label,
                style: const TextStyle(
                  color: Colors.white,
                  fontSize: 16,
                  fontWeight: FontWeight.w600,
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
