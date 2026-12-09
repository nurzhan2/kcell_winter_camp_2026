from django.contrib import admin

from ops.models import TemplateVersion


@admin.register(TemplateVersion)
class TemplateVersionAdmin(admin.ModelAdmin):
    list_display = ["template", "n", "created_at"]
    list_filter = ["template"]
    list_select_related = ["template"]
