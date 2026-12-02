from marketplace.models import Complaint, Inquiry, Order, ProduceListing


def global_counts(request):
    """Provide role-relevant badge counts to the navbar across all pages."""
    if not request.user.is_authenticated:
        return {}

    user = request.user
    context = {}
    if user.is_platform_admin:
        context['nav_open_complaints'] = Complaint.objects.filter(
            status__in=[Complaint.Status.OPEN, Complaint.Status.IN_PROGRESS]
        ).count()
        context['nav_pending_orders'] = Order.objects.filter(status=Order.Status.PENDING).count()
        context['nav_open_inquiries'] = Inquiry.objects.filter(status=Inquiry.Status.OPEN).count()
        context['nav_pending_listings'] = ProduceListing.objects.filter(
            is_approved=False
        ).exclude(status=ProduceListing.Status.FLAGGED).count()
    elif user.is_farmer:
        context['nav_pending_orders'] = Order.objects.filter(
            farmer=user,
            status__in=[Order.Status.PENDING, Order.Status.ACCEPTED, Order.Status.CONFIRMED],
        ).count()
        context['nav_open_inquiries'] = Inquiry.objects.filter(
            farmer=user,
            status=Inquiry.Status.OPEN,
        ).count()
    elif user.is_buyer:
        context['nav_active_orders'] = Order.objects.filter(
            buyer=user,
            status__in=[
                Order.Status.PENDING,
                Order.Status.ACCEPTED,
                Order.Status.CONFIRMED,
                Order.Status.PROCESSING,
            ],
        ).count()
    return context
