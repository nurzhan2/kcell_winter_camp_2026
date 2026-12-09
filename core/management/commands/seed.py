import json

from django.conf import settings
from django.core.management.base import BaseCommand

from core.models import Product, Template


class Command(BaseCommand):
    help = "Товары из samples/products.json и шаблоны из templates_library/*.json"

    def handle(self, *args, **opts):
        base = settings.BASE_DIR
        products = json.loads((base / "samples" / "products.json").read_text(encoding="utf-8"))
        for p in products:
            Product.from_dict(p)
        self.stdout.write(f"products: {len(products)}")

        lib = base / "templates_library"
        files = sorted(lib.glob("*.json")) if lib.is_dir() else []
        for f in files:
            data = json.loads(f.read_text(encoding="utf-8"))
            slug = data.get("slug") or f.stem
            # повторный seed не сбивает версию, если шаблон не менялся
            t = Template.objects.filter(slug=slug).first()
            if t is None:
                Template.objects.create(slug=slug, name=data.get("name", slug), version=data.get("version", 1), data=data)
            elif t.data != data:
                t.data, t.name, t.version = data, data.get("name", slug), t.version + 1
                t.save()
        self.stdout.write(f"templates: {len(files)}")
