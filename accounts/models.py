from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):

    class Role(models.TextChoices):
        CUSTOMER = "CUSTOMER", "Customer"
        WAITER = "WAITER", "Waiter"
        CHEF = "CHEF", "Chef"
        ADMIN = "ADMIN", "Admin"

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.CUSTOMER,
    )

    avatar = models.ImageField(
        upload_to="users/avatars/",
        blank=True,
    )