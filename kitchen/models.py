from django.core.validators import MinValueValidator
from django.db import models


class KitchenStation(models.Model):

    name = models.CharField(
        max_length=100,
        unique=True,
    )

    backlog_limit_minutes = models.PositiveIntegerField(
        default=45,
        validators=[MinValueValidator(1)],
    )

    def __str__(self):
        return self.name