from django.contrib import admin
from .models import (
    ActivityLog,
    Category,
    Complaint,
    Inquiry,
    Order,
    OrderStatusHistory,
    ProduceListing,
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'icon', 'is_active', 'created_at')
    list_filter = ('is_active',)
    search_fields = ('name',)
    prepopulated_fields = {'slug': ('name',)}


@admin.register(ProduceListing)
class ProduceListingAdmin(admin.ModelAdmin):
    list_display = ('title', 'farmer', 'category', 'price_per_unit', 'unit', 'available_quantity', 'status', 'is_approved')
    list_filter = ('status', 'is_approved', 'category', 'quality_grade')
    search_fields = ('title', 'farmer__username', 'location')


class OrderStatusHistoryInline(admin.TabularInline):
    model = OrderStatusHistory
    extra = 0
    readonly_fields = ('status', 'note', 'changed_by', 'created_at')


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('order_number', 'buyer', 'farmer', 'listing', 'quantity', 'total_amount', 'status', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('order_number', 'buyer__username', 'farmer__username', 'listing__title')
    inlines = [OrderStatusHistoryInline]


@admin.register(Inquiry)
class InquiryAdmin(admin.ModelAdmin):
    list_display = ('subject', 'buyer', 'farmer', 'listing', 'status', 'created_at')
    list_filter = ('status',)
    search_fields = ('subject', 'buyer__username', 'farmer__username')


@admin.register(Complaint)
class ComplaintAdmin(admin.ModelAdmin):
    list_display = ('id', 'subject', 'submitted_by', 'category', 'priority', 'status', 'created_at')
    list_filter = ('status', 'priority', 'category')
    search_fields = ('subject', 'submitted_by__username')


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ('action_type', 'title', 'actor', 'created_at')
    list_filter = ('action_type',)
