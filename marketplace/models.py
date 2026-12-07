from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils.text import slugify


class Category(models.Model):
    """Crop / produce categories managed by Admin."""

    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=100, unique=True, blank=True)
    icon = models.CharField(max_length=12, default='🌾', help_text='Emoji or short symbol')
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = 'Categories'
        ordering = ['name']

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name) or 'category'
            slug = base_slug
            counter = 1
            while Category.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f'{base_slug}-{counter}'
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.icon} {self.name}'


class ProduceListing(models.Model):
    """Agricultural produce listing created by a Farmer."""

    class Unit(models.TextChoices):
        KG = 'kg', 'Per Kg'
        QUINTAL = 'quintal', 'Per Quintal (100 Kg)'
        TON = 'ton', 'Per Ton'
        CRATE = 'crate', 'Per Crate'
        DOZEN = 'dozen', 'Per Dozen'
        LITRE = 'litre', 'Per Litre'

    class Grade(models.TextChoices):
        PREMIUM = 'A+ Premium', 'A+ Premium'
        GRADE_A = 'Grade A', 'Grade A'
        ORGANIC = 'Organic Certified', 'Organic Certified'
        STANDARD = 'Standard', 'Standard'

    class Status(models.TextChoices):
        ACTIVE = 'active', 'Active'
        OUT_OF_STOCK = 'out_of_stock', 'Out of Stock'
        PAUSED = 'paused', 'Paused'
        FLAGGED = 'flagged', 'Flagged by Admin'

    farmer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='listings',
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='listings',
    )
    title = models.CharField(max_length=140)
    description = models.TextField()
    price_per_unit = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    unit = models.CharField(max_length=20, choices=Unit.choices, default=Unit.KG)
    available_quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    min_order_quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('1.00'),
        validators=[MinValueValidator(Decimal('0.10'))],
    )
    quality_grade = models.CharField(max_length=30, choices=Grade.choices, default=Grade.GRADE_A)
    harvest_date = models.DateField(null=True, blank=True)
    location = models.CharField(max_length=140, blank=True)
    image = models.ImageField(upload_to='produce_images/', blank=True, null=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    is_approved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.location and self.farmer_id:
            loc_parts = [p for p in [self.farmer.location, self.farmer.state] if p]
            self.location = ', '.join(loc_parts)
        if self.available_quantity <= 0 and self.status == self.Status.ACTIVE:
            self.status = self.Status.OUT_OF_STOCK
        elif self.available_quantity > 0 and self.status == self.Status.OUT_OF_STOCK:
            self.status = self.Status.ACTIVE
        super().save(*args, **kwargs)

    @property
    def is_orderable(self) -> bool:
        return (
            self.is_approved
            and self.status == self.Status.ACTIVE
            and self.available_quantity > 0
            and (self.category_id is None or self.category.is_active)
        )

    def __str__(self) -> str:
        return f'{self.title} - ₹{self.price_per_unit}/{self.unit}'


class Order(models.Model):
    """Order placed by a Buyer for a Farmer's ProduceListing."""

    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        ACCEPTED = 'accepted', 'Accepted'
        CONFIRMED = 'confirmed', 'Confirmed'
        PROCESSING = 'processing', 'Processing'
        COMPLETED = 'completed', 'Completed'
        CANCELLED = 'cancelled', 'Cancelled'

    FLOW_STEPS = [
        Status.PENDING,
        Status.ACCEPTED,
        Status.CONFIRMED,
        Status.PROCESSING,
    ]

    TRANSITIONS = {
        Status.PENDING: [Status.ACCEPTED, Status.CANCELLED],
        Status.ACCEPTED: [Status.CONFIRMED, Status.CANCELLED],
        Status.CONFIRMED: [Status.PROCESSING, Status.CANCELLED],
        Status.PROCESSING: [Status.COMPLETED],
        Status.COMPLETED: [],
        Status.CANCELLED: [],
    }

    order_number = models.CharField(max_length=36, unique=True, editable=False)
    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='buyer_orders',
    )
    farmer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='farmer_orders',
    )
    listing = models.ForeignKey(
        ProduceListing,
        on_delete=models.PROTECT,
        related_name='orders',
    )
    quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.10'))],
    )
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    delivery_address = models.CharField(max_length=255)
    notes = models.TextField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if self.unit_price is not None and self.quantity is not None:
            self.total_amount = (Decimal(self.unit_price) * Decimal(self.quantity)).quantize(Decimal('0.01'))
        super().save(*args, **kwargs)
        if not self.order_number:
            self.order_number = f'KC-26132-{str(self.pk).upper()}'
            super().save(update_fields=['order_number'])

    @property
    def allowed_next_statuses(self):
        return self.TRANSITIONS.get(self.status, [])

    @property
    def step_index(self) -> int:
        if self.status == self.Status.COMPLETED:
            return 4
        if self.status in self.FLOW_STEPS:
            return self.FLOW_STEPS.index(self.status)
        return -1

    def __str__(self) -> str:
        return f'{self.order_number} ({self.get_status_display()})'


class OrderStatusHistory(models.Model):
    """Audit trail of status transitions for an Order."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='history')
    status = models.CharField(max_length=20, choices=Order.Status.choices)
    note = models.CharField(max_length=255, blank=True)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self) -> str:
        return f'{self.order.order_number} -> {self.get_status_display()}'


class Inquiry(models.Model):
    """Buyer inquiry to a Farmer about produce or bulk pricing."""

    class Status(models.TextChoices):
        OPEN = 'open', 'Open'
        REPLIED = 'replied', 'Replied'
        CLOSED = 'closed', 'Closed'

    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='sent_inquiries',
    )
    farmer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='received_inquiries',
    )
    listing = models.ForeignKey(
        ProduceListing,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='inquiries',
    )
    subject = models.CharField(max_length=150)
    message = models.TextField()
    farmer_reply = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    replied_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name_plural = 'Inquiries'
        ordering = ['-created_at']

    def __str__(self) -> str:
        return f'{self.subject} ({self.get_status_display()})'


class Complaint(models.Model):
    """Complaint / Support ticket raised by a Farmer or Buyer for Admin resolution."""

    class CategoryChoice(models.TextChoices):
        QUALITY = 'Quality Issue', 'Quality Issue'
        DELIVERY = 'Delivery Delay', 'Delivery Delay'
        PAYMENT = 'Payment Dispute', 'Payment Dispute'
        LISTING = 'Listing Issue', 'Listing Issue'
        SUPPORT = 'Platform Support', 'Platform Support'
        OTHER = 'Other', 'Other'

    class Priority(models.TextChoices):
        LOW = 'low', 'Low'
        MEDIUM = 'medium', 'Medium'
        HIGH = 'high', 'High'

    class Status(models.TextChoices):
        OPEN = 'open', 'Open'
        IN_PROGRESS = 'in_progress', 'In Progress'
        RESOLVED = 'resolved', 'Resolved'
        DISMISSED = 'dismissed', 'Dismissed'

    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='complaints',
    )
    related_order = models.ForeignKey(
        Order,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='complaints',
    )
    category = models.CharField(
        max_length=40,
        choices=CategoryChoice.choices,
        default=CategoryChoice.SUPPORT,
    )
    subject = models.CharField(max_length=160)
    description = models.TextField()
    priority = models.CharField(max_length=15, choices=Priority.choices, default=Priority.MEDIUM)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN, db_index=True)
    admin_notes = models.TextField(blank=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='resolved_complaints',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self) -> str:
        return f'#{self.id} {self.subject} ({self.get_status_display()})'


class ActivityLog(models.Model):
    """Real-time platform event stream visible in Admin Command Center."""

    class ActionType(models.TextChoices):
        REGISTER = 'register', 'User Registered'
        LISTING = 'listing', 'Listing Activity'
        ORDER = 'order', 'Order Placed'
        ORDER_STATUS = 'order_status', 'Order Status Updated'
        INQUIRY = 'inquiry', 'Inquiry Activity'
        COMPLAINT = 'complaint', 'Complaint Activity'
        ADMIN = 'admin', 'Admin Action'

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='activity_logs',
    )
    action_type = models.CharField(max_length=24, choices=ActionType.choices, db_index=True)
    title = models.CharField(max_length=180)
    detail = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    @classmethod
    def record(cls, action_type: str, title: str, actor=None, detail: str = ''):
        return cls.objects.create(
            actor=actor,
            action_type=action_type,
            title=title[:180],
            detail=detail[:255],
        )

    def __str__(self) -> str:
        return f'[{self.get_action_type_display()}] {self.title}'
