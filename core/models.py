from django.core.validators import RegexValidator
from django.db import models


class Subscriber(models.Model):
    phone = models.CharField(max_length=20, unique=True, validators=[RegexValidator(r"^\+?7\d{10}$")])
    name = models.CharField(max_length=100)
    balance = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.phone


class Ticket(models.Model):
    class Status(models.TextChoices):
        OPEN = "open"
        IN_PROGRESS = "in_progress"
        CLOSED = "closed"

    subscriber = models.ForeignKey(Subscriber, on_delete=models.CASCADE, related_name="tickets")
    title = models.CharField(max_length=200)
    status = models.CharField(max_length=20, choices=Status, default=Status.OPEN, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
