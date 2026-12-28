from django.contrib import admin

from .models import UserProfile


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ["user", "role", "location", "is_suspended", "created_at"]
    list_filter = ["role", "is_suspended"]
    search_fields = ["user__username", "user__email", "display_name"]
