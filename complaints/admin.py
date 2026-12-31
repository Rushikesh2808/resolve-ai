# Import Django admin module
from django.contrib import admin

# Import all three complaint-related models
from .models import Complaint, Message, Feedback


# Register models to make them accessible in admin panel
admin.site.register(Message)
admin.site.register(Feedback)

@admin.register(Complaint)
class ComplaintAdmin(admin.ModelAdmin):
    list_display = (
        "complaint_number",
        "customer",
        "order_number",
        "product_name",
        "category",
        "priority",
        "agent",
        "status",
        "created_at"
    )

    list_filter = ("status", "priority", "category", "agent")

    search_fields = (
        "customer__username",
        "order__product__name",
        "description"
    )

    list_select_related = ("customer", "agent", "order", "order__product")
    ordering = ("-created_at",)

    # Display complaint ID
    @admin.display(description="Complaint ID")
    def complaint_number(self, obj):
        return f"CMP{obj.id}"

    # Display order ID
    @admin.display(description="Order ID")
    def order_number(self, obj):
        return f"ORD{obj.order_id}" if obj.order_id else "N/A"

    # Display product name
    @admin.display(description="Product")
    def product_name(self, obj):
        if obj.order and obj.order.product:
            return obj.order.product.name
        return "N/A"