import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from core.services import ai

PROMPT = "красный ценник распродажи 60x40 мм со старой зачёркнутой ценой, новой ценой и QR, текст на казахском и русском"
SAMPLE = "qr (21).pdf"


class Command(BaseCommand):
    help = "Живой прогон ИИ-генерации: промпт и образец из samples -> templates_library/ai-*.json + лог в agents/NOTES.md"

    def handle(self, *args, **opts):
        if not ai.enabled():
            raise CommandError("нет ANTHROPIC_API_KEY в окружении")
        root = Path(settings.BASE_DIR)
        # PDF уходит в Claude как document: API сам растеризует страницы, без pillow/pdfium
        runs = [("ai-sale-prompt", PROMPT, None),
                ("ai-sample-21", PROMPT, (root / "samples" / SAMPLE).read_bytes())]
        notes = [f"\n## core: живой прогон ИИ-генерации ({ai.MODEL})", f"Промпт: «{PROMPT}»."]
        for slug, prompt, image in runs:
            r = ai.generate_template(prompt, image)
            tpl = {**r["template"], "slug": slug}
            (root / "templates_library" / f"{slug}.json").write_text(
                json.dumps(tpl, ensure_ascii=False, indent=2) + "\n", "utf-8")
            notes.append(f"\n{slug}" + (f" (с образцом samples/{SAMPLE})" if image else "")
                         + f": итераций {r['iterations']}, итог {r['lint']['grade']} {r['lint']['score']}")
            for e in r["steps"]:
                tokens = f", токены {e['tokens']['in']}/{e['tokens']['out']}" if "tokens" in e else ""
                notes.append(f"- {e['iteration']}: {e['grade'] or '—'} {e['score'] or ''} "
                             f"ошибки валидации {len(e['errors'])}, замечания {', '.join(e['issues']) or 'нет'}{tokens}")
            self.stdout.write(f"{slug}: {r['lint']['grade']} {r['lint']['score']}, итераций {r['iterations']}")
        with open(root / "agents" / "NOTES.md", "a", encoding="utf-8") as f:
            f.write("\n".join(notes) + "\n")
