from datetime import timedelta
from decimal import Decimal
import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, F, Q, Sum
from django.db.models.functions import TruncDate
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import role_required
from accounts.models import User
from .forms import (
    CategoryForm,
    ComplaintCreateForm,
    ComplaintResolutionForm,
    InquiryCreateForm,
    InquiryReplyForm,
    OrderCreateForm,
    ProduceListingForm,
)
from .models import (
    ActivityLog,
    Category,
    Complaint,
    Inquiry,
    Order,
    OrderStatusHistory,
    ProduceListing,
)


def home_view(request):
    categories = Category.objects.filter(is_active=True).annotate(
        listing_count=Count(
            'listings',
            filter=Q(listings__status=ProduceListing.Status.ACTIVE, listings__is_approved=True),
        )
    )[:8]
    featured_listings = (
        ProduceListing.objects.select_related('farmer', 'category')
        .filter(
            status=ProduceListing.Status.ACTIVE,
            is_approved=True,
            category__is_active=True,
            available_quantity__gt=0,
        )[:6]
    )
    stats = {
        'farmers': User.objects.filter(role=User.Role.FARMER, is_active=True).count(),
        'buyers': User.objects.filter(role=User.Role.BUYER, is_active=True).count(),
        'listings': ProduceListing.objects.filter(
            status=ProduceListing.Status.ACTIVE, is_approved=True
        ).count(),
        'orders': Order.objects.count(),
    }
    return render(
        request,
        'home.html',
        {
            'categories': categories,
            'featured_listings': featured_listings,
            'stats': stats,
        },
    )


@login_required
def dashboard_redirect_view(request):
    user = request.user
    if user.is_platform_admin:
        return redirect('marketplace:admin_dashboard')
    if user.is_farmer:
        return redirect('marketplace:farmer_dashboard')
    return redirect('marketplace:buyer_dashboard')


def marketplace_list_view(request):
    listings = ProduceListing.objects.select_related('farmer', 'category').filter(
        status=ProduceListing.Status.ACTIVE,
        is_approved=True,
        category__is_active=True,
        available_quantity__gt=0,
    )

    query = request.GET.get('q', '').strip()
    category_slug = request.GET.get('category', '').strip()
    grade = request.GET.get('grade', '').strip()
    max_price = request.GET.get('max_price', '').strip()
    sort = request.GET.get('sort', 'newest')

    if query:
        listings = listings.filter(
            Q(title__icontains=query)
            | Q(description__icontains=query)
            | Q(location__icontains=query)
            | Q(farmer__organization_name__icontains=query)
            | Q(farmer__first_name__icontains=query)
        )
    if category_slug:
        listings = listings.filter(category__slug=category_slug)
    if grade:
        listings = listings.filter(quality_grade=grade)
    if max_price:
        try:
            listings = listings.filter(price_per_unit__lte=Decimal(max_price))
        except Exception:
            pass

    if sort == 'price_asc':
        listings = listings.order_by('price_per_unit', '-created_at')
    elif sort == 'price_desc':
        listings = listings.order_by('-price_per_unit', '-created_at')
    else:
        listings = listings.order_by('-created_at')

    categories = Category.objects.filter(is_active=True)
    return render(
        request,
        'marketplace/marketplace.html',
        {
            'listings': listings,
            'categories': categories,
            'grades': ProduceListing.Grade.choices,
            'filters': {
                'q': query,
                'category': category_slug,
                'grade': grade,
                'max_price': max_price,
                'sort': sort,
            },
        },
    )


def listing_detail_view(request, pk):
    listing = get_object_or_404(
        ProduceListing.objects.select_related('farmer', 'category'),
        pk=pk,
    )
    if not listing.is_approved and (
        not request.user.is_authenticated
        or (request.user != listing.farmer and not request.user.is_platform_admin)
    ):
        messages.error(request, 'This listing is currently unavailable.')
        return redirect('marketplace:marketplace_list')

    initial_order = {}
    if request.user.is_authenticated:
        addr_parts = [p for p in [request.user.organization_name, request.user.location, request.user.state] if p]
        initial_order['delivery_address'] = ', '.join(addr_parts)
        initial_order['quantity'] = listing.min_order_quantity

    order_form = OrderCreateForm(listing=listing, initial=initial_order)
    inquiry_form = InquiryCreateForm()
    related_listings = (
        ProduceListing.objects.select_related('farmer', 'category')
        .filter(
            category=listing.category,
            status=ProduceListing.Status.ACTIVE,
            is_approved=True,
            available_quantity__gt=0,
        )
        .exclude(pk=listing.pk)[:3]
    )

    return render(
        request,
        'marketplace/listing_detail.html',
        {
            'listing': listing,
            'order_form': order_form,
            'inquiry_form': inquiry_form,
            'related_listings': related_listings,
        },
    )


# ---------------------------
# Farmer Views
# ---------------------------

@role_required('farmer')
def farmer_dashboard_view(request):
    farmer = request.user
    listings = ProduceListing.objects.select_related('category').filter(farmer=farmer)
    orders = Order.objects.select_related('buyer', 'listing').filter(farmer=farmer)
    inquiries = Inquiry.objects.select_related('buyer', 'listing').filter(farmer=farmer)
    complaints = Complaint.objects.select_related('related_order').filter(submitted_by=farmer)

    status_filter = request.GET.get('order_status', '').strip()
    if status_filter:
        filtered_orders = orders.filter(status=status_filter)
    else:
        filtered_orders = orders

    revenue = (
        orders.exclude(status=Order.Status.CANCELLED).aggregate(total=Sum('total_amount'))['total']
        or Decimal('0.00')
    )
    stats = {
        'total_listings': listings.count(),
        'active_listings': listings.filter(status=ProduceListing.Status.ACTIVE, is_approved=True).count(),
        'pending_orders': orders.filter(status=Order.Status.PENDING).count(),
        'active_pipeline': orders.filter(
            status__in=[
                Order.Status.PENDING,
                Order.Status.ACCEPTED,
                Order.Status.CONFIRMED,
                Order.Status.PROCESSING,
            ]
        ).count(),
        'revenue': revenue,
        'open_inquiries': inquiries.filter(status=Inquiry.Status.OPEN).count(),
    }

    complaint_form = ComplaintCreateForm(user=farmer)
    reply_form = InquiryReplyForm()

    return render(
        request,
        'marketplace/farmer_dashboard.html',
        {
            'listings': listings,
            'orders': filtered_orders,
            'all_orders_count': orders.count(),
            'status_filter': status_filter,
            'status_choices': Order.Status.choices,
            'inquiries': inquiries,
            'complaints': complaints,
            'complaint_form': complaint_form,
            'reply_form': reply_form,
            'stats': stats,
        },
    )


@role_required('farmer')
def listing_create_view(request):
    if request.method == 'POST':
        form = ProduceListingForm(request.POST, request.FILES)
        if form.is_valid():
            listing = form.save(commit=False)
            listing.farmer = request.user
            listing.is_approved = False
            listing.save()
            ActivityLog.record(
                action_type=ActivityLog.ActionType.LISTING,
                actor=request.user,
                title=f'New produce submitted for approval: {listing.title}',
                detail=f'₹{listing.price_per_unit}/{listing.unit} • {listing.available_quantity} {listing.unit} available',
            )
            messages.success(
                request,
                f'Listing "{listing.title}" submitted! It will appear in the Marketplace once Admin approves it.',
            )
            return redirect('marketplace:farmer_dashboard')
    else:
        loc_parts = [p for p in [request.user.location, request.user.state] if p]
        form = ProduceListingForm(initial={'location': ', '.join(loc_parts)})

    return render(
        request,
        'marketplace/listing_form.html',
        {'form': form, 'mode': 'create'},
    )


@role_required('farmer')
def listing_edit_view(request, pk):
    listing = get_object_or_404(ProduceListing, pk=pk, farmer=request.user)
    if request.method == 'POST':
        form = ProduceListingForm(request.POST, request.FILES, instance=listing)
        if form.is_valid():
            updated = form.save()
            ActivityLog.record(
                action_type=ActivityLog.ActionType.LISTING,
                actor=request.user,
                title=f'Listing updated: {updated.title}',
                detail=f'Status: {updated.get_status_display()} • Qty: {updated.available_quantity} {updated.unit}',
            )
            messages.success(request, f'Listing "{updated.title}" updated.')
            return redirect('marketplace:farmer_dashboard')
    else:
        form = ProduceListingForm(instance=listing)

    return render(
        request,
        'marketplace/listing_form.html',
        {'form': form, 'mode': 'edit', 'listing': listing},
    )


@role_required('farmer')
@require_POST
def listing_delete_view(request, pk):
    listing = get_object_or_404(ProduceListing, pk=pk, farmer=request.user)
    if listing.orders.exists():
        listing.status = ProduceListing.Status.PAUSED
        listing.save()
        messages.info(
            request,
            f'"{listing.title}" has existing orders, so it was paused instead of permanently deleted.',
        )
    else:
        title = listing.title
        listing.delete()
        messages.success(request, f'Listing "{title}" deleted.')
    return redirect('marketplace:farmer_dashboard')


@role_required('farmer')
@require_POST
def farmer_order_status_update_view(request, pk):
    new_status = request.POST.get('status', '').strip()
    note = request.POST.get('note', '').strip()

    with transaction.atomic():
        order = get_object_or_404(Order, pk=pk, farmer=request.user)
        if new_status not in order.allowed_next_statuses:
            messages.error(
                request,
                f'Cannot move order {order.order_number} from {order.get_status_display()} to "{new_status}".',
            )
            return redirect('marketplace:farmer_dashboard')

        updated = Order.objects.filter(
            pk=order.pk,
            farmer=request.user,
            status=order.status,
        ).update(status=new_status, updated_at=timezone.now())
        if not updated:
            messages.error(request, f'Order {order.order_number} changed before your update could be saved.')
            return redirect('marketplace:farmer_dashboard')

        if new_status == Order.Status.CANCELLED:
            listing = ProduceListing.objects.get(pk=order.listing_id)
            ProduceListing.objects.filter(pk=listing.pk).update(
                available_quantity=F('available_quantity') + order.quantity,
                updated_at=timezone.now(),
            )
            listing.refresh_from_db()
            listing.save()

        order.refresh_from_db()
        OrderStatusHistory.objects.create(
            order=order,
            status=new_status,
            note=note or f'Updated to {order.get_status_display()} by Farmer',
            changed_by=request.user,
        )
        ActivityLog.record(
            action_type=ActivityLog.ActionType.ORDER_STATUS,
            actor=request.user,
            title=f'Order {order.order_number} → {order.get_status_display()}',
            detail=f'{order.listing.title} for {order.buyer.display_name}',
        )

    messages.success(request, f'Order {order.order_number} moved to {order.get_status_display()}.')
    next_url = request.POST.get('next')
    if next_url:
        return redirect(next_url)
    return redirect('marketplace:farmer_dashboard')


@role_required('farmer')
@require_POST
def farmer_inquiry_reply_view(request, pk):
    inquiry = get_object_or_404(Inquiry, pk=pk, farmer=request.user)
    form = InquiryReplyForm(request.POST, instance=inquiry)
    if form.is_valid():
        obj = form.save(commit=False)
        obj.status = Inquiry.Status.REPLIED
        obj.replied_at = timezone.now()
        obj.save()
        ActivityLog.record(
            action_type=ActivityLog.ActionType.INQUIRY,
            actor=request.user,
            title=f'Farmer replied to inquiry: {obj.subject}',
            detail=f'To buyer @{obj.buyer.username}',
        )
        messages.success(request, 'Reply sent to buyer!')
    else:
        messages.error(request, 'Please enter a valid reply message.')
    return redirect('marketplace:farmer_dashboard')


# ---------------------------
# Buyer Views
# ---------------------------

@role_required('buyer')
def buyer_dashboard_view(request):
    buyer = request.user
    orders = Order.objects.select_related('farmer', 'listing', 'listing__category').filter(buyer=buyer)
    inquiries = Inquiry.objects.select_related('farmer', 'listing').filter(buyer=buyer)
    complaints = Complaint.objects.select_related('related_order').filter(submitted_by=buyer)

    status_filter = request.GET.get('status', '').strip()
    filtered_orders = orders.filter(status=status_filter) if status_filter else orders

    total_spent = (
        orders.exclude(status=Order.Status.CANCELLED).aggregate(total=Sum('total_amount'))['total']
        or Decimal('0.00')
    )
    stats = {
        'total_orders': orders.count(),
        'pending_count': orders.filter(status=Order.Status.PENDING).count(),
        'in_pipeline': orders.filter(
            status__in=[
                Order.Status.PENDING,
                Order.Status.ACCEPTED,
                Order.Status.CONFIRMED,
                Order.Status.PROCESSING,
            ]
        ).count(),
        'total_spent': total_spent,
        'inquiries_count': inquiries.count(),
    }

    quick_listings = ProduceListing.objects.select_related('farmer', 'category').filter(
        status=ProduceListing.Status.ACTIVE,
        is_approved=True,
        category__is_active=True,
        available_quantity__gt=0,
    )[:4]
    complaint_form = ComplaintCreateForm(user=buyer)

    return render(
        request,
        'marketplace/buyer_dashboard.html',
        {
            'orders': filtered_orders,
            'status_filter': status_filter,
            'status_choices': Order.Status.choices,
            'inquiries': inquiries,
            'complaints': complaints,
            'complaint_form': complaint_form,
            'quick_listings': quick_listings,
            'stats': stats,
        },
    )


@role_required('buyer')
@require_POST
def place_order_view(request, listing_id):
    with transaction.atomic():
        listing = get_object_or_404(
            ProduceListing.objects,
            pk=listing_id,
        )
        if not listing.is_orderable:
            messages.error(request, 'This listing is currently not available for ordering.')
            return redirect('marketplace:listing_detail', pk=listing_id)

        form = OrderCreateForm(request.POST, listing=listing)
        if not form.is_valid():
            for err_list in form.errors.values():
                for err in err_list:
                    messages.error(request, err)
            return redirect('marketplace:listing_detail', pk=listing_id)

        order = form.save(commit=False)
        reserved = ProduceListing.objects.filter(
            pk=listing.pk,
            status=ProduceListing.Status.ACTIVE,
            is_approved=True,
            available_quantity__gte=order.quantity,
        ).update(
            available_quantity=F('available_quantity') - order.quantity,
            updated_at=timezone.now(),
        )
        if not reserved:
            messages.error(request, 'The available quantity changed. Please review the listing and try again.')
            return redirect('marketplace:listing_detail', pk=listing_id)

        listing.refresh_from_db()
        listing.save()

        order.buyer = request.user
        order.farmer = listing.farmer
        order.listing = listing
        order.unit_price = listing.price_per_unit
        order.status = Order.Status.PENDING
        order.save()

        OrderStatusHistory.objects.create(
            order=order,
            status=Order.Status.PENDING,
            note='Order placed by Buyer — awaiting Farmer acceptance',
            changed_by=request.user,
        )
        ActivityLog.record(
            action_type=ActivityLog.ActionType.ORDER,
            actor=request.user,
            title=f'New order {order.order_number}: {listing.title}',
            detail=f'Qty {order.quantity} {listing.unit} (₹{order.total_amount}) • Pending',
        )

    messages.success(
        request,
        f'Order {order.order_number} placed! Current status: Pending. Track progress in your dashboard.',
    )
    return redirect('marketplace:order_detail', pk=order.pk)


@role_required('buyer')
@require_POST
def buyer_cancel_order_view(request, pk):
    with transaction.atomic():
        order = get_object_or_404(Order, pk=pk, buyer=request.user)
        if order.status != Order.Status.PENDING:
            messages.error(request, 'Only Pending orders can be cancelled by the buyer.')
            return redirect('marketplace:buyer_dashboard')

        updated = Order.objects.filter(
            pk=order.pk,
            buyer=request.user,
            status=Order.Status.PENDING,
        ).update(status=Order.Status.CANCELLED, updated_at=timezone.now())
        if not updated:
            messages.error(request, 'This order changed before cancellation could be saved.')
            return redirect('marketplace:buyer_dashboard')

        listing = ProduceListing.objects.get(pk=order.listing_id)
        ProduceListing.objects.filter(pk=listing.pk).update(
            available_quantity=F('available_quantity') + order.quantity,
            updated_at=timezone.now(),
        )
        listing.refresh_from_db()
        listing.save()
        order.refresh_from_db()

        OrderStatusHistory.objects.create(
            order=order,
            status=Order.Status.CANCELLED,
            note='Cancelled by Buyer while Pending',
            changed_by=request.user,
        )
        ActivityLog.record(
            action_type=ActivityLog.ActionType.ORDER_STATUS,
            actor=request.user,
            title=f'Order {order.order_number} cancelled by Buyer',
            detail=f'{listing.title}',
        )

    messages.info(request, f'Order {order.order_number} cancelled and stock restored.')
    return redirect('marketplace:buyer_dashboard')


@role_required('buyer')
@require_POST
def send_inquiry_view(request, listing_id):
    listing = get_object_or_404(ProduceListing, pk=listing_id)
    form = InquiryCreateForm(request.POST)
    if form.is_valid():
        inquiry = form.save(commit=False)
        inquiry.buyer = request.user
        inquiry.farmer = listing.farmer
        inquiry.listing = listing
        inquiry.save()
        ActivityLog.record(
            action_type=ActivityLog.ActionType.INQUIRY,
            actor=request.user,
            title=f'New inquiry on {listing.title}',
            detail=f'From @{request.user.username} to @{listing.farmer.username}',
        )
        messages.success(request, f'Inquiry sent to {listing.farmer.display_name}!')
    else:
        messages.error(request, 'Please fill in both subject and message for your inquiry.')
    return redirect('marketplace:listing_detail', pk=listing.pk)


# ---------------------------
# Shared Order & Complaint Views
# ---------------------------

@login_required
def order_detail_view(request, pk):
    order = get_object_or_404(
        Order.objects.select_related('buyer', 'farmer', 'listing', 'listing__category'),
        pk=pk,
    )
    if not (
        request.user == order.buyer
        or request.user == order.farmer
        or request.user.is_platform_admin
    ):
        return render(request, '403.html', status=403)

    history = order.history.select_related('changed_by').all()
    return render(
        request,
        'marketplace/order_detail.html',
        {
            'order': order,
            'history': history,
            'flow_steps': [
                ('pending', 'Pending', 'Order placed by Buyer'),
                ('accepted', 'Accepted', 'Accepted by Farmer'),
                ('confirmed', 'Confirmed', 'Dispatch confirmed'),
                ('processing', 'Processing', 'Packing & transit'),
            ],
        },
    )


@role_required('farmer', 'buyer')
@require_POST
def submit_complaint_view(request):
    form = ComplaintCreateForm(request.POST, user=request.user)
    if form.is_valid():
        complaint = form.save(commit=False)
        complaint.submitted_by = request.user
        complaint.save()
        ActivityLog.record(
            action_type=ActivityLog.ActionType.COMPLAINT,
            actor=request.user,
            title=f'New complaint #{complaint.id}: {complaint.subject}',
            detail=f'{complaint.category} • Priority: {complaint.get_priority_display()}',
        )
        messages.success(request, 'Complaint submitted to the Admin resolution desk.')
    else:
        messages.error(request, 'Could not submit complaint. Please check the fields.')
    return redirect('marketplace:dashboard_redirect')


# ---------------------------
# Admin Command Center Views
# ---------------------------

def _build_admin_analytics():
    total_users = User.objects.count()
    farmers_count = User.objects.filter(role=User.Role.FARMER).count()
    buyers_count = User.objects.filter(role=User.Role.BUYER).count()
    admins_count = User.objects.filter(Q(role=User.Role.ADMIN) | Q(is_superuser=True)).distinct().count()

    listings_qs = ProduceListing.objects.all()
    orders_qs = Order.objects.all()
    inquiries_qs = Inquiry.objects.all()
    complaints_qs = Complaint.objects.all()

    gmv = (
        orders_qs.exclude(status=Order.Status.CANCELLED).aggregate(total=Sum('total_amount'))['total']
        or Decimal('0.00')
    )

    status_counts = {
        status_key: orders_qs.filter(status=status_key).count()
        for status_key, _ in Order.Status.choices
    }

    category_stats = list(
        Category.objects.annotate(
            listing_total=Count('listings', distinct=True),
            order_total=Count('listings__orders', distinct=True),
        )
        .values('name', 'icon', 'listing_total', 'order_total')
        .order_by('-listing_total', 'name')
    )

    today = timezone.localdate()
    start_date = today - timedelta(days=6)
    date_labels = [(start_date + timedelta(days=i)) for i in range(7)]

    orders_by_day = dict(
        orders_qs.filter(created_at__date__gte=start_date)
        .annotate(day=TruncDate('created_at'))
        .values('day')
        .annotate(c=Count('id'))
        .values_list('day', 'c')
    )
    users_by_day = dict(
        User.objects.filter(date_joined__date__gte=start_date)
        .annotate(day=TruncDate('date_joined'))
        .values('day')
        .annotate(c=Count('id'))
        .values_list('day', 'c')
    )

    chart_payload = {
        'statusLabels': [label for _, label in Order.Status.choices],
        'statusValues': [status_counts[key] for key, _ in Order.Status.choices],
        'categoryLabels': [c['name'] for c in category_stats],
        'categoryListings': [c['listing_total'] for c in category_stats],
        'categoryOrders': [c['order_total'] for c in category_stats],
        'trendLabels': [d.strftime('%b %d') for d in date_labels],
        'trendOrders': [orders_by_day.get(d, 0) for d in date_labels],
        'trendUsers': [users_by_day.get(d, 0) for d in date_labels],
    }

    summary = {
        'total_users': total_users,
        'farmers_count': farmers_count,
        'buyers_count': buyers_count,
        'admins_count': admins_count,
        'total_listings': listings_qs.count(),
        'active_listings': listings_qs.filter(status=ProduceListing.Status.ACTIVE, is_approved=True).count(),
        'total_categories': Category.objects.count(),
        'total_orders': orders_qs.count(),
        'gmv': float(gmv),
        'status_counts': status_counts,
        'open_inquiries': inquiries_qs.filter(status=Inquiry.Status.OPEN).count(),
        'total_inquiries': inquiries_qs.count(),
        'open_complaints': complaints_qs.filter(
            status__in=[Complaint.Status.OPEN, Complaint.Status.IN_PROGRESS]
        ).count(),
        'total_complaints': complaints_qs.count(),
    }
    return summary, chart_payload, category_stats


@role_required('admin')
def admin_dashboard_view(request):
    summary, chart_payload, category_stats = _build_admin_analytics()
    recent_activities = ActivityLog.objects.select_related('actor')[:15]
    recent_orders = Order.objects.select_related('buyer', 'farmer', 'listing')[:8]
    recent_users = User.objects.order_by('-date_joined')[:6]

    return render(
        request,
        'marketplace/admin_dashboard.html',
        {
            'summary': summary,
            'chart_json': json.dumps(chart_payload),
            'category_stats': category_stats,
            'recent_activities': recent_activities,
            'recent_orders': recent_orders,
            'recent_users': recent_users,
        },
    )


@role_required('admin')
def admin_live_stats_api(request):
    summary, _, _ = _build_admin_analytics()
    activities = [
        {
            'title': a.title,
            'detail': a.detail,
            'action_type': a.get_action_type_display(),
            'created_at': timezone.localtime(a.created_at).strftime('%d %b, %I:%M %p'),
        }
        for a in ActivityLog.objects.all()[:10]
    ]
    return JsonResponse({'summary': summary, 'activities': activities})


@role_required('admin')
def admin_users_view(request):
    role_filter = request.GET.get('role', '').strip()
    search = request.GET.get('q', '').strip()

    users = User.objects.annotate(
        listings_count=Count('listings', distinct=True),
        buyer_orders_count=Count('buyer_orders', distinct=True),
        farmer_orders_count=Count('farmer_orders', distinct=True),
    )
    if role_filter:
        users = users.filter(role=role_filter)
    if search:
        users = users.filter(
            Q(username__icontains=search)
            | Q(email__icontains=search)
            | Q(first_name__icontains=search)
            | Q(last_name__icontains=search)
            | Q(organization_name__icontains=search)
            | Q(location__icontains=search)
        )

    role_counts = {
        'total': User.objects.count(),
        'admins': User.objects.filter(Q(role=User.Role.ADMIN) | Q(is_superuser=True)).distinct().count(),
        'farmers': User.objects.filter(role=User.Role.FARMER).count(),
        'buyers': User.objects.filter(role=User.Role.BUYER).count(),
    }

    return render(
        request,
        'marketplace/admin_users.html',
        {
            'users': users.order_by('-date_joined'),
            'role_filter': role_filter,
            'search': search,
            'role_choices': User.Role.choices,
            'role_counts': role_counts,
        },
    )


@role_required('admin')
@require_POST
def admin_user_toggle_view(request, pk):
    target = get_object_or_404(User, pk=pk)
    action = request.POST.get('action')
    if target == request.user and action == 'toggle_active':
        messages.error(request, 'You cannot deactivate your own admin account.')
        return redirect('marketplace:admin_users')

    if action == 'toggle_active':
        target.is_active = not target.is_active
        target.save()
        state = 'activated' if target.is_active else 'suspended'
        ActivityLog.record(
            action_type=ActivityLog.ActionType.ADMIN,
            actor=request.user,
            title=f'Admin {state} user @{target.username}',
        )
        messages.success(request, f'User @{target.username} {state}.')
    elif action == 'toggle_verify':
        target.is_verified = not target.is_verified
        target.save()
        state = 'verified' if target.is_verified else 'unverified'
        ActivityLog.record(
            action_type=ActivityLog.ActionType.ADMIN,
            actor=request.user,
            title=f'Admin marked @{target.username} as {state}',
        )
        messages.success(request, f'User @{target.username} marked as {state}.')
    elif action == 'set_password':
        new_password = request.POST.get('new_password', '').strip()
        if len(new_password) < 6:
            messages.error(request, 'Password must be at least 6 characters long.')
        else:
            target.set_password(new_password)
            target.save()
            ActivityLog.record(
                action_type=ActivityLog.ActionType.ADMIN,
                actor=request.user,
                title=f'Admin reset password for @{target.username}',
            )
            messages.success(request, f'Password updated for @{target.username}.')

    return redirect('marketplace:admin_users')


@role_required('admin')
def admin_listings_view(request):
    status_filter = request.GET.get('status', '').strip()
    approval_filter = request.GET.get('approval', '').strip()
    category_id = request.GET.get('category', '').strip()
    search = request.GET.get('q', '').strip()

    listings = ProduceListing.objects.select_related('farmer', 'category').annotate(
        orders_count=Count('orders', distinct=True)
    )
    if status_filter:
        listings = listings.filter(status=status_filter)
    if approval_filter == 'pending':
        listings = listings.filter(is_approved=False).exclude(status=ProduceListing.Status.FLAGGED)
    elif approval_filter == 'approved':
        listings = listings.filter(is_approved=True).exclude(status=ProduceListing.Status.FLAGGED)
    elif approval_filter == 'flagged':
        listings = listings.filter(status=ProduceListing.Status.FLAGGED)
    if category_id:
        listings = listings.filter(category_id=category_id)
    if search:
        listings = listings.filter(
            Q(title__icontains=search)
            | Q(farmer__username__icontains=search)
            | Q(location__icontains=search)
        )

    pending_approval_count = ProduceListing.objects.filter(
        is_approved=False
    ).exclude(status=ProduceListing.Status.FLAGGED).count()

    return render(
        request,
        'marketplace/admin_listings.html',
        {
            'listings': listings.order_by('is_approved', '-created_at'),
            'categories': Category.objects.all(),
            'status_choices': ProduceListing.Status.choices,
            'status_filter': status_filter,
            'approval_filter': approval_filter,
            'category_id': category_id,
            'search': search,
            'pending_approval_count': pending_approval_count,
        },
    )


@role_required('admin')
@require_POST
def admin_listing_action_view(request, pk):
    listing = get_object_or_404(ProduceListing, pk=pk)
    action = request.POST.get('action')
    if action == 'approve':
        listing.is_approved = True
        if listing.status == ProduceListing.Status.FLAGGED:
            listing.status = ProduceListing.Status.ACTIVE if listing.available_quantity > 0 else ProduceListing.Status.OUT_OF_STOCK
        listing.save()
        messages.success(request, f'Listing "{listing.title}" is now APPROVED and live in the Marketplace!')
    elif action == 'flag':
        listing.is_approved = False
        listing.status = ProduceListing.Status.FLAGGED
        listing.save()
        messages.warning(request, f'Listing "{listing.title}" flagged.')
    elif action == 'delete':
        if listing.orders.exists():
            listing.is_approved = False
            listing.status = ProduceListing.Status.FLAGGED
            listing.save()
            messages.info(request, f'"{listing.title}" has linked orders, so it was flagged/hidden.')
        else:
            title = listing.title
            listing.delete()
            messages.success(request, f'Listing "{title}" permanently deleted.')
            return redirect('marketplace:admin_listings')

    ActivityLog.record(
        action_type=ActivityLog.ActionType.ADMIN,
        actor=request.user,
        title=f'Admin action ({action}) on listing "{listing.title}"',
    )
    return redirect('marketplace:admin_listings')


@role_required('admin')
def admin_categories_view(request):
    edit_id = request.GET.get('edit')
    edit_instance = get_object_or_404(Category, pk=edit_id) if edit_id else None

    if request.method == 'POST':
        target_id = request.POST.get('category_id')
        instance = get_object_or_404(Category, pk=target_id) if target_id else None
        form = CategoryForm(request.POST, instance=instance)
        if form.is_valid():
            cat = form.save()
            ActivityLog.record(
                action_type=ActivityLog.ActionType.ADMIN,
                actor=request.user,
                title=f'Category saved: {cat.name}',
            )
            messages.success(request, f'Category "{cat.name}" saved!')
            return redirect('marketplace:admin_categories')
    else:
        form = CategoryForm(instance=edit_instance)

    categories = Category.objects.annotate(listings_count=Count('listings', distinct=True)).order_by('name')
    return render(
        request,
        'marketplace/admin_categories.html',
        {
            'form': form,
            'edit_instance': edit_instance,
            'categories': categories,
        },
    )


@role_required('admin')
@require_POST
def admin_category_action_view(request, pk):
    cat = get_object_or_404(Category, pk=pk)
    action = request.POST.get('action')
    if action == 'toggle':
        cat.is_active = not cat.is_active
        cat.save()
        messages.success(request, f'Category "{cat.name}" {"enabled" if cat.is_active else "disabled"}.')
    elif action == 'delete':
        if cat.listings.exists():
            messages.error(
                request,
                f'Cannot delete "{cat.name}" because {cat.listings.count()} listings use it. Disable it instead.',
            )
        else:
            name = cat.name
            cat.delete()
            messages.success(request, f'Category "{name}" deleted.')
    return redirect('marketplace:admin_categories')


@role_required('admin')
def admin_inquiries_view(request):
    status_filter = request.GET.get('status', '').strip()
    inquiries = Inquiry.objects.select_related('buyer', 'farmer', 'listing')
    if status_filter:
        inquiries = inquiries.filter(status=status_filter)

    return render(
        request,
        'marketplace/admin_inquiries.html',
        {
            'inquiries': inquiries,
            'status_filter': status_filter,
            'status_choices': Inquiry.Status.choices,
        },
    )


@role_required('admin')
@require_POST
def admin_inquiry_action_view(request, pk):
    inquiry = get_object_or_404(Inquiry, pk=pk)
    new_status = request.POST.get('status')
    if new_status in dict(Inquiry.Status.choices):
        inquiry.status = new_status
        inquiry.save()
        messages.success(request, f'Inquiry #{inquiry.id} marked as {inquiry.get_status_display()}.')
    return redirect('marketplace:admin_inquiries')


@role_required('admin')
def admin_complaints_view(request):
    status_filter = request.GET.get('status', '').strip()
    complaints = Complaint.objects.select_related('submitted_by', 'related_order', 'resolved_by')
    if status_filter:
        complaints = complaints.filter(status=status_filter)

    return render(
        request,
        'marketplace/admin_complaints.html',
        {
            'complaints': complaints,
            'status_filter': status_filter,
            'status_choices': Complaint.Status.choices,
        },
    )


@role_required('admin')
@require_POST
def admin_complaint_resolve_view(request, pk):
    complaint = get_object_or_404(Complaint, pk=pk)
    form = ComplaintResolutionForm(request.POST, instance=complaint)
    if form.is_valid():
        obj = form.save(commit=False)
        obj.resolved_by = request.user
        obj.save()
        ActivityLog.record(
            action_type=ActivityLog.ActionType.COMPLAINT,
            actor=request.user,
            title=f'Complaint #{obj.id} → {obj.get_status_display()}',
            detail=obj.subject,
        )
        messages.success(request, f'Complaint #{obj.id} updated to {obj.get_status_display()}.')
    else:
        messages.error(request, 'Please select a valid complaint status.')
    return redirect('marketplace:admin_complaints')
