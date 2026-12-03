import sqlite3
from datetime import date, datetime, timezone as datetime_timezone
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import User
from marketplace.models import (
    ActivityLog,
    Category,
    Complaint,
    Inquiry,
    Order,
    OrderStatusHistory,
    ProduceListing,
)


MODEL_TABLES = {
    'accounts_user': User,
    'marketplace_category': Category,
    'marketplace_producelisting': ProduceListing,
    'marketplace_order': Order,
    'marketplace_orderstatushistory': OrderStatusHistory,
    'marketplace_inquiry': Inquiry,
    'marketplace_complaint': Complaint,
    'marketplace_activitylog': ActivityLog,
}

UNSUPPORTED_TABLES = (
    'accounts_user_groups',
    'accounts_user_user_permissions',
    'auth_group',
    'auth_group_permissions',
    'django_admin_log',
)


def _datetime(value):
    if value is None or isinstance(value, datetime):
        return value
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=datetime_timezone.utc)
    return parsed


def _date(value):
    if value is None or isinstance(value, date):
        return value
    return date.fromisoformat(value)


def _decimal(value):
    if value is None:
        return None
    return Decimal(str(value))


def _rows(connection, table):
    return connection.execute(f'SELECT * FROM "{table}" ORDER BY id')


def _restore_timestamps(model, instance, row, field_names):
    timestamps = {
        field: _datetime(row[field])
        for field in field_names
        if row.get(field) is not None
    }
    if timestamps:
        model.objects.filter(pk=instance.pk).update(**timestamps)


class Command(BaseCommand):
    help = 'Copy existing SQLite application records into an empty MongoDB database.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--source',
            default=str(settings.BASE_DIR / 'db.sqlite3'),
            help='Path to the existing SQLite database (read-only).',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Validate the source and show record counts without writing to MongoDB.',
        )

    def handle(self, *args, **options):
        source_path = Path(options['source']).resolve()
        if not source_path.is_file():
            raise CommandError(f'SQLite source database not found: {source_path}')

        connection = sqlite3.connect(f'{source_path.as_uri()}?mode=ro', uri=True)
        connection.row_factory = sqlite3.Row
        try:
            self._copy(connection, options['dry_run'])
        finally:
            connection.close()

    def _copy(self, connection, dry_run):
        tables = {
            row['name']
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        missing_tables = set(MODEL_TABLES) - tables
        if missing_tables:
            raise CommandError(
                'The SQLite file is missing required project tables: '
                + ', '.join(sorted(missing_tables))
            )

        populated_unsupported = []
        for table in UNSUPPORTED_TABLES:
            if table in tables:
                count = connection.execute(
                    f'SELECT COUNT(*) FROM "{table}"'
                ).fetchone()[0]
                if count:
                    populated_unsupported.append(f'{table} ({count})')
        if populated_unsupported:
            raise CommandError(
                'Migration stopped before writing because these Django admin/group '
                'records need a separate migration: '
                + ', '.join(populated_unsupported)
            )

        counts = {
            table: connection.execute(
                f'SELECT COUNT(*) FROM "{table}"'
            ).fetchone()[0]
            for table in MODEL_TABLES
        }
        existing = [
            model._meta.label
            for model in MODEL_TABLES.values()
            if model.objects.exists()
        ]
        if existing:
            raise CommandError(
                'Refusing to add or overwrite data: MongoDB already contains records '
                'for ' + ', '.join(existing) + '. Use a new, empty database.'
            )

        self.stdout.write(f'SQLite source: {sum(counts.values())} project records')
        for table, count in counts.items():
            self.stdout.write(f'  {table}: {count}')
        if dry_run:
            self.stdout.write(self.style.SUCCESS('Dry run complete; no records were written.'))
            return

        user_ids = {}
        category_ids = {}
        listing_ids = {}
        order_ids = {}

        with transaction.atomic():
            for row in _rows(connection, 'accounts_user'):
                data = dict(row)
                user = User.objects.create(
                    username=data['username'],
                    password=data['password'],
                    last_login=_datetime(data['last_login']),
                    is_superuser=bool(data['is_superuser']),
                    first_name=data['first_name'],
                    last_name=data['last_name'],
                    email=data['email'],
                    is_staff=bool(data['is_staff']),
                    is_active=bool(data['is_active']),
                    date_joined=_datetime(data['date_joined']),
                    role=data['role'],
                    phone=data['phone'],
                    location=data['location'],
                    state=data['state'],
                    organization_name=data['organization_name'],
                    is_verified=bool(data['is_verified']),
                    bio=data['bio'],
                )
                user_ids[data['id']] = user
                _restore_timestamps(User, user, data, ('created_at',))

            for row in _rows(connection, 'marketplace_category'):
                data = dict(row)
                category = Category.objects.create(
                    name=data['name'],
                    slug=data['slug'],
                    icon=data['icon'],
                    description=data['description'],
                    is_active=bool(data['is_active']),
                )
                category_ids[data['id']] = category
                _restore_timestamps(Category, category, data, ('created_at',))

            for row in _rows(connection, 'marketplace_producelisting'):
                data = dict(row)
                listing = ProduceListing.objects.create(
                    farmer=user_ids[data['farmer_id']],
                    category=category_ids[data['category_id']],
                    title=data['title'],
                    description=data['description'],
                    price_per_unit=_decimal(data['price_per_unit']),
                    unit=data['unit'],
                    available_quantity=_decimal(data['available_quantity']),
                    min_order_quantity=_decimal(data['min_order_quantity']),
                    quality_grade=data['quality_grade'],
                    harvest_date=_date(data['harvest_date']),
                    location=data['location'],
                    image=data['image'],
                    status=data['status'],
                    is_approved=bool(data['is_approved']),
                )
                listing_ids[data['id']] = listing
                _restore_timestamps(
                    ProduceListing,
                    listing,
                    data,
                    ('created_at', 'updated_at'),
                )

            for row in _rows(connection, 'marketplace_order'):
                data = dict(row)
                order = Order.objects.create(
                    order_number=data['order_number'],
                    buyer=user_ids[data['buyer_id']],
                    farmer=user_ids[data['farmer_id']],
                    listing=listing_ids[data['listing_id']],
                    quantity=_decimal(data['quantity']),
                    unit_price=_decimal(data['unit_price']),
                    total_amount=_decimal(data['total_amount']),
                    delivery_address=data['delivery_address'],
                    notes=data['notes'],
                    status=data['status'],
                )
                order_ids[data['id']] = order
                _restore_timestamps(Order, order, data, ('created_at', 'updated_at'))

            for row in _rows(connection, 'marketplace_orderstatushistory'):
                data = dict(row)
                history = OrderStatusHistory.objects.create(
                    order=order_ids[data['order_id']],
                    status=data['status'],
                    note=data['note'],
                    changed_by=user_ids.get(data['changed_by_id']),
                )
                _restore_timestamps(
                    OrderStatusHistory,
                    history,
                    data,
                    ('created_at',),
                )

            for row in _rows(connection, 'marketplace_inquiry'):
                data = dict(row)
                inquiry = Inquiry.objects.create(
                    buyer=user_ids[data['buyer_id']],
                    farmer=user_ids[data['farmer_id']],
                    listing=listing_ids.get(data['listing_id']),
                    subject=data['subject'],
                    message=data['message'],
                    farmer_reply=data['farmer_reply'],
                    status=data['status'],
                    replied_at=_datetime(data['replied_at']),
                )
                _restore_timestamps(Inquiry, inquiry, data, ('created_at',))

            for row in _rows(connection, 'marketplace_complaint'):
                data = dict(row)
                complaint = Complaint.objects.create(
                    submitted_by=user_ids[data['submitted_by_id']],
                    related_order=order_ids.get(data['related_order_id']),
                    category=data['category'],
                    subject=data['subject'],
                    description=data['description'],
                    priority=data['priority'],
                    status=data['status'],
                    admin_notes=data['admin_notes'],
                    resolved_by=user_ids.get(data['resolved_by_id']),
                )
                _restore_timestamps(
                    Complaint,
                    complaint,
                    data,
                    ('created_at', 'updated_at'),
                )

            for row in _rows(connection, 'marketplace_activitylog'):
                data = dict(row)
                activity = ActivityLog.objects.create(
                    actor=user_ids.get(data['actor_id']),
                    action_type=data['action_type'],
                    title=data['title'],
                    detail=data['detail'],
                )
                _restore_timestamps(ActivityLog, activity, data, ('created_at',))

        self.stdout.write(
            self.style.SUCCESS(
                'SQLite project records copied to MongoDB. The SQLite file was not modified.'
            )
        )
