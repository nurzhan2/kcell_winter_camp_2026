import 'package:flutter/material.dart';

import '../data/format.dart' as f;
import 'theme.dart';

/// Плашка рассрочки как на ценнике: фиолетовая, белый жирный текст.
class InstallmentChip extends StatelessWidget {
  const InstallmentChip({
    super.key,
    required this.monthly,
    required this.months,
    this.big = false,
  });

  final num monthly;
  final int months;
  final bool big;

  @override
  Widget build(BuildContext context) {
    final style = TextStyle(
      color: Colors.white,
      fontSize: big ? 22 : 12,
      fontWeight: FontWeight.w700,
      fontFeatures: tabular,
    );
    return Container(
      padding: EdgeInsets.symmetric(
        horizontal: big ? 12 : 6,
        vertical: big ? 6 : 2,
      ),
      decoration: BoxDecoration(
        color: Brand.purple,
        borderRadius: BorderRadius.circular(big ? 8 : 4),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.baseline,
        textBaseline: TextBaseline.alphabetic,
        children: [
          Text(f.installment(monthly, months), style: style),
          if (big) ...[
            const SizedBox(width: 6),
            Text(
              'ай/мес',
              style: style.copyWith(fontSize: 12, fontWeight: FontWeight.w500),
            ),
          ],
        ],
      ),
    );
  }
}

class StatusBadge extends StatelessWidget {
  const StatusBadge(
    this.text, {
    super.key,
    required this.color,
    this.onColor = Brand.text,
  });

  final String text;
  final Color color;
  final Color onColor;

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
    decoration: BoxDecoration(
      color: color,
      borderRadius: BorderRadius.circular(4),
    ),
    child: Text(
      text,
      style: TextStyle(
        fontSize: 12,
        fontWeight: FontWeight.w600,
        color: onColor,
      ),
    ),
  );
}

class MessageView extends StatelessWidget {
  const MessageView({
    super.key,
    required this.icon,
    required this.title,
    this.text,
    this.action,
    this.onAction,
  });

  factory MessageView.error(
    String message, {
    bool offline = false,
    VoidCallback? onRetry,
  }) => MessageView(
    icon: offline ? Icons.cloud_off_rounded : Icons.error_outline_rounded,
    title: offline ? 'Нет связи с сервером' : 'Не получилось загрузить',
    text: offline ? 'Проверьте Wi-Fi и адрес сервера в настройках' : message,
    action: 'Повторить',
    onAction: onRetry,
  );

  final IconData icon;
  final String title;
  final String? text;
  final String? action;
  final VoidCallback? onAction;

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.all(24),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, size: 32, color: t.colorScheme.onSurfaceVariant),
          const SizedBox(height: 12),
          Text(title, style: t.textTheme.titleMedium),
          if (text != null) ...[
            const SizedBox(height: 4),
            Text(
              text!,
              style: t.textTheme.bodyMedium?.copyWith(
                color: t.colorScheme.onSurfaceVariant,
              ),
            ),
          ],
          if (action != null && onAction != null) ...[
            const SizedBox(height: 16),
            OutlinedButton.icon(
              onPressed: onAction,
              icon: const Icon(Icons.refresh_rounded),
              label: Text(action!),
            ),
          ],
        ],
      ),
    );
  }
}

/// Серый блок для skeleton-состояний; мягко пульсирует.
class Bone extends StatefulWidget {
  const Bone({super.key, this.width, this.height = 14, this.radius = 4});

  final double? width;
  final double height;
  final double radius;

  @override
  State<Bone> createState() => _BoneState();
}

class _BoneState extends State<Bone> with SingleTickerProviderStateMixin {
  late final c = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 900),
  )..repeat(reverse: true);

  @override
  void dispose() {
    c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final base = Theme.of(context).colorScheme.outlineVariant;
    return FadeTransition(
      opacity: Tween(begin: .5, end: 1.0).animate(c),
      child: Container(
        width: widget.width,
        height: widget.height,
        decoration: BoxDecoration(
          color: base,
          borderRadius: BorderRadius.circular(widget.radius),
        ),
      ),
    );
  }
}

/// Skeleton строки списка той же высоты, что и настоящая строка.
class BoneRow extends StatelessWidget {
  const BoneRow({super.key, this.wide = true});

  final bool wide;

  @override
  Widget build(BuildContext context) => SizedBox(
    height: 72,
    child: Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16),
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Bone(width: wide ? 240 : 180, height: 16),
          const SizedBox(height: 8),
          const Bone(width: 150, height: 12),
        ],
      ),
    ),
  );
}

void snack(
  BuildContext context,
  String text, {
  String? action,
  VoidCallback? onAction,
}) {
  ScaffoldMessenger.of(context)
    ..hideCurrentSnackBar()
    ..showSnackBar(
      SnackBar(
        content: Text(text),
        action: action == null
            ? null
            : SnackBarAction(label: action, onPressed: onAction ?? () {}),
      ),
    );
}

/// Появление элемента списка: сдвиг + прозрачность, с задержкой по индексу.
/// При отключённых анимациях показывается сразу.
class Appear extends StatelessWidget {
  const Appear({
    super.key,
    required this.index,
    required this.child,
    this.axis = Axis.vertical,
  });

  final int index;
  final Widget child;
  final Axis axis;

  @override
  Widget build(BuildContext context) {
    if (MediaQuery.disableAnimationsOf(context)) return child;
    final ms = 220 + (index.clamp(0, 8) * 40);
    return TweenAnimationBuilder<double>(
      tween: Tween(begin: 0, end: 1),
      duration: Duration(milliseconds: ms),
      curve: Curves.easeOutCubic,
      child: child,
      builder: (_, v, c) => Opacity(
        opacity: v,
        child: Transform.translate(
          offset: axis == Axis.vertical
              ? Offset(0, (1 - v) * 16)
              : Offset((1 - v) * 24, 0),
          child: c,
        ),
      ),
    );
  }
}
