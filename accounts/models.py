from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Custom user supporting Farmer, Buyer, and Admin roles for Kisan Connect."""

    class Role(models.TextChoices):
        FARMER = 'farmer', 'Farmer'
        BUYER = 'buyer', 'Buyer'
        ADMIN = 'admin', 'Admin'

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.BUYER,
        db_index=True,
    )
    phone = models.CharField(max_length=20, blank=True)
    location = models.CharField(max_length=120, blank=True, help_text='City / District / Village')
    state = models.CharField(max_length=80, blank=True)
    organization_name = models.CharField(
        max_length=140,
        blank=True,
        help_text='Farm Name (for Farmers) or Business / Store Name (for Buyers)',
    )
    is_verified = models.BooleanField(default=True)
    bio = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date_joined']

    def save(self, *args, **kwargs):
        if self.is_superuser and self.role != self.Role.ADMIN:
            self.role = self.Role.ADMIN
        super().save(*args, **kwargs)

    @property
    def is_farmer(self) -> bool:
        return self.role == self.Role.FARMER

    @property
    def is_buyer(self) -> bool:
        return self.role == self.Role.BUYER

    @property
    def is_platform_admin(self) -> bool:
        return self.role == self.Role.ADMIN or self.is_superuser

    @property
    def display_name(self) -> str:
        full = self.get_full_name().strip()
        return full or self.username

    def __str__(self) -> str:
        return f'{self.display_name} ({self.get_role_display()})'
