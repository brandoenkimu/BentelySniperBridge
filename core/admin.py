from django.contrib import admin

from .models import ContactMessage, ErrorLog, Subscriber


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ("subject", "name", "email", "created_at", "handled")
    list_filter = ("handled",)
    list_editable = ("handled",)
    search_fields = ("subject", "name", "email", "message")


@admin.register(Subscriber)
class SubscriberAdmin(admin.ModelAdmin):
    list_display = ("email", "created_at")
    search_fields = ("email",)


@admin.register(ErrorLog)
class ErrorLogAdmin(admin.ModelAdmin):
    list_display = ("last_seen", "source", "exception_type", "message", "count", "resolved")
    list_filter = ("source", "resolved")
    search_fields = ("message", "exception_type", "path")
