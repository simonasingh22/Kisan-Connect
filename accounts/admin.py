from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ('username', 'email', 'role', 'location', 'state', 'is_verified', 'is_active', 'date_joined')
    list_filter = ('role', 'is_verified', 'is_active', 'state')
    search_fields = ('username', 'email', 'first_name', 'last_name', 'organization_name', 'phone')
    fieldsets = BaseUserAdmin.fieldsets + (
        (
            'KrishiConnect Profile',
            {
                'fields': ('role', 'phone', 'location', 'state', 'organization_name', 'is_verified', 'bio'),
            },
        ),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        (
            'KrishiConnect Role',
            {
                'fields': ('role', 'email', 'phone', 'location', 'state', 'organization_name'),
            },
        ),
    )
