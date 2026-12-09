from django.db import migrations


def forwards(apps, schema_editor):
    # шаблоны, созданные до ops, получают снапшот текущей версии
    Template = apps.get_model("core", "Template")
    TemplateVersion = apps.get_model("ops", "TemplateVersion")
    TemplateVersion.objects.bulk_create([
        TemplateVersion(template=t, n=t.version, data={**t.data, "slug": t.slug, "name": t.name, "version": t.version})
        for t in Template.objects.all()
    ], ignore_conflicts=True)


class Migration(migrations.Migration):
    dependencies = [("ops", "0001_initial")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
