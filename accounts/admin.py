from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User
from django.urls import reverse_lazy


@admin.register(User) #	Registers our model in the admin panel
class CustomUserAdmin(UserAdmin):

    list_display = ('id', 'username', 'email', 'role', 'is_active')

    list_filter = ('role', 'is_active')

    search_fields = ('username', 'email')

    fieldsets = UserAdmin.fieldsets + (
        ('Role Information', {'fields': ('role',)}),
    )

    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Role Information', {'fields': ('role',)}),
    )
    
# Set Django administration headings
admin.site.site_header = "ResolveAI Administration"

admin.site.site_title = "ResolveAI Admin"

admin.site.index_title = "System Administration"


# Redirect View Site to our dashboard
admin.site.site_url = reverse_lazy("dashboard")