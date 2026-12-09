import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Создаёт или обновляет демо-пользователя из env DEMO_USER / DEMO_PASSWORD"

    def handle(self, *args, **opts):
        name, password = os.getenv("DEMO_USER"), os.getenv("DEMO_PASSWORD")
        if not name or not password:
            raise CommandError("задайте DEMO_USER и DEMO_PASSWORD")
        user, created = get_user_model().objects.get_or_create(username=name)
        user.set_password(password)
        user.save()
        self.stdout.write(f"{'создан' if created else 'обновлён'}: {name}")
