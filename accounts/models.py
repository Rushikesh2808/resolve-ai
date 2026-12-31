from django.db import models
from django.contrib.auth.models import AbstractUser


class User(AbstractUser):

    ROLE_CHOICES = [
        ('customer', 'Customer'),
        ('agent', 'Support Agent'),
        ('admin', 'Admin'),
    ]

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default='customer'
    )

    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role = 'admin'

        super().save(*args, **kwargs)

    def __str__(self):
        return self.username