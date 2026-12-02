from django.urls import path
from . import views

app_name = 'marketplace'

urlpatterns = [
    path('', views.home_view, name='home'),
    path('dashboard/', views.dashboard_redirect_view, name='dashboard_redirect'),
    path('marketplace/', views.marketplace_list_view, name='marketplace_list'),
    path('marketplace/listing/<int:pk>/', views.listing_detail_view, name='listing_detail'),

    # Farmer
    path('farmer/dashboard/', views.farmer_dashboard_view, name='farmer_dashboard'),
    path('farmer/listings/new/', views.listing_create_view, name='listing_create'),
    path('farmer/listings/<int:pk>/edit/', views.listing_edit_view, name='listing_edit'),
    path('farmer/listings/<int:pk>/delete/', views.listing_delete_view, name='listing_delete'),
    path('farmer/orders/<int:pk>/status/', views.farmer_order_status_update_view, name='farmer_order_status_update'),
    path('farmer/inquiries/<int:pk>/reply/', views.farmer_inquiry_reply_view, name='farmer_inquiry_reply'),

    # Buyer
    path('buyer/dashboard/', views.buyer_dashboard_view, name='buyer_dashboard'),
    path('buyer/orders/place/<int:listing_id>/', views.place_order_view, name='place_order'),
    path('buyer/orders/<int:pk>/cancel/', views.buyer_cancel_order_view, name='buyer_cancel_order'),
    path('buyer/inquiries/send/<int:listing_id>/', views.send_inquiry_view, name='send_inquiry'),

    # Shared
    path('orders/<int:pk>/', views.order_detail_view, name='order_detail'),
    path('complaints/submit/', views.submit_complaint_view, name='submit_complaint'),

    # Admin Command Center
    path('admin-panel/', views.admin_dashboard_view, name='admin_dashboard'),
    path('admin-panel/live-stats/', views.admin_live_stats_api, name='admin_live_stats_api'),
    path('admin-panel/users/', views.admin_users_view, name='admin_users'),
    path('admin-panel/users/<int:pk>/toggle/', views.admin_user_toggle_view, name='admin_user_toggle'),
    path('admin-panel/listings/', views.admin_listings_view, name='admin_listings'),
    path('admin-panel/listings/<int:pk>/action/', views.admin_listing_action_view, name='admin_listing_action'),
    path('admin-panel/categories/', views.admin_categories_view, name='admin_categories'),
    path('admin-panel/categories/<int:pk>/action/', views.admin_category_action_view, name='admin_category_action'),
    path('admin-panel/inquiries/', views.admin_inquiries_view, name='admin_inquiries'),
    path('admin-panel/inquiries/<int:pk>/action/', views.admin_inquiry_action_view, name='admin_inquiry_action'),
    path('admin-panel/complaints/', views.admin_complaints_view, name='admin_complaints'),
    path('admin-panel/complaints/<int:pk>/resolve/', views.admin_complaint_resolve_view, name='admin_complaint_resolve'),
]
