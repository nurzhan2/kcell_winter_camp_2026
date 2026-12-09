from django.contrib import admin

from core.models import PrintJob, Product, Template


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "currency", "qr_data"]
    search_fields = ["id", "name", "qr_data"]


@admin.register(Template)
class TemplateAdmin(admin.ModelAdmin):
    list_display = ["slug", "name", "version", "updated_at"]
    search_fields = ["slug", "name"]


@admin.register(PrintJob)
class PrintJobAdmin(admin.ModelAdmin):
    list_display = ["id", "template", "template_version", "status", "tags", "pages", "duration_ms", "created_at"]
    list_filter = ["status"]
    list_select_related = ["template"]
