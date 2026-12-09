import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:webview_flutter/webview_flutter.dart';

import '../../../app/widgets.dart';
import '../../../data/api.dart';
import '../../../data/models.dart';

final _cache = <String, String>{};

/// Серверное превью одного ценника, ужатое до размера карточки.
class TagPreview extends StatefulWidget {
  const TagPreview({
    super.key,
    required this.template,
    required this.product,
    required this.size,
  });

  final TagTemplate template;
  final String product;
  final Size size;

  @override
  State<TagPreview> createState() => _TagPreviewState();
}

class _TagPreviewState extends State<TagPreview> {
  WebViewController? _web;
  bool _ready = false;
  bool _failed = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void didUpdateWidget(TagPreview old) {
    super.didUpdateWidget(old);
    if (old.product != widget.product || old.template != widget.template) {
      _load();
    }
  }

  Future<void> _load() async {
    final api = context.read<Api>();
    final t = widget.template;
    final key = '${t.slug}:${t.version}:${widget.product}';
    setState(() {
      _ready = false;
      _failed = false;
    });
    try {
      final html = _cache[key] ??= await api.preview(t.slug, widget.product);
      if (!mounted) return;
      final web = _web ??= WebViewController()
        ..setJavaScriptMode(JavaScriptMode.disabled)
        ..setBackgroundColor(Colors.white)
        ..setNavigationDelegate(
          NavigationDelegate(
            onPageFinished: (_) =>
                mounted ? setState(() => _ready = true) : null,
          ),
        );
      await web.loadHtmlString(_fit(html), baseUrl: api.base);
    } catch (_) {
      if (mounted) setState(() => _failed = true);
    }
  }

  // мм -> css px; превью сервер отдаёт на листе A4, убираем лист и масштабируем ценник
  String _fit(String html) {
    const px = 96 / 25.4;
    final t = widget.template;
    final zoom = [
      widget.size.width / (t.width * px),
      widget.size.height / (t.height * px),
    ].reduce((a, b) => a < b ? a : b);
    final css =
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<style>html,body{background:#fff!important;overflow:hidden}'
        'body{display:flex;align-items:center;justify-content:center;height:100vh}'
        '.sheet{margin:0!important;box-shadow:none!important;width:auto!important;height:auto!important}'
        '.slot{position:static!important}.tag{zoom:${zoom.toStringAsFixed(4)}}</style>';
    return html.contains('</head>')
        ? html.replaceFirst('</head>', '$css</head>')
        : css + html;
  }

  @override
  Widget build(BuildContext context) {
    return SizedBox.fromSize(
      size: widget.size,
      child: Stack(
        fit: StackFit.expand,
        children: [
          if (_web != null && !_failed)
            IgnorePointer(child: WebViewWidget(controller: _web!)),
          if (!_ready && !_failed)
            const ColoredBox(
              color: Colors.white,
              child: Center(child: Bone(width: 64, height: 48)),
            ),
          if (_failed)
            Center(
              child: Icon(
                Icons.image_not_supported_outlined,
                color: Theme.of(context).colorScheme.onSurfaceVariant,
              ),
            ),
        ],
      ),
    );
  }
}
