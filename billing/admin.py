from django.contrib import admin, messages

from .models import Payment, Plan, Subscription, grant_subscription


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "role", "price_kes", "duration_days", "is_active", "sort")
    list_editable = ("price_kes", "is_active", "sort")


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("created_at", "user", "plan", "amount", "phone", "status", "mpesa_receipt")
    list_filter = ("status", "plan")
    search_fields = ("user__username", "phone", "mpesa_receipt", "checkout_request_id")
    readonly_fields = [f.name for f in Payment._meta.fields]

    def has_add_permission(self, request):
        return False


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ("user", "plan", "starts_at", "expires_at", "source")
    list_filter = ("plan", "source")
    search_fields = ("user__username",)
    actions = ["extend_30_days"]

    @admin.action(description="Extend by another period (grant the same plan again)")
    def extend_30_days(self, request, queryset):
        for sub in queryset:
            grant_subscription(sub.user, sub.plan, source="admin")
        self.message_user(request, f"Extended {queryset.count()} subscription(s).", messages.SUCCESS)
