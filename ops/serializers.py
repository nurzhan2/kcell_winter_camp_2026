from rest_framework import serializers

from ops.models import TemplateVersion


class VersionSerializer(serializers.ModelSerializer):
    elements = serializers.SerializerMethodField()

    class Meta:
        model = TemplateVersion
        fields = ["n", "created_at", "elements", "data"]

    def get_elements(self, v) -> int:
        return len(v.data.get("elements") or [])
