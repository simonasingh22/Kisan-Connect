from datetime import timedelta
from decimal import Decimal
from io import BytesIO

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.utils import timezone
from PIL import Image, ImageDraw, ImageFont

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


def _generate_produce_image(title: str, subtitle: str, bg_top: tuple, bg_bottom: tuple) -> ContentFile:
    """Create a crisp 640x400 gradient card image using Pillow so seeded listings have real local images."""
    width, height = 640, 400
    img = Image.new('RGB', (width, height))
    draw = ImageDraw.Draw(img)

    for y in range(height):
        ratio = y / height
        r = int(bg_top[0] * (1 - ratio) + bg_bottom[0] * ratio)
        g = int(bg_top[1] * (1 - ratio) + bg_bottom[1] * ratio)
        b = int(bg_top[2] * (1 - ratio) + bg_bottom[2] * ratio)
        draw.line([(0, y), (width, y)], fill=(r, g, b))

    # Decorative soft circles
    draw.ellipse([430, -40, 680, 210], fill=(255, 255, 255, 40), outline=(255, 255, 255))
    draw.ellipse([-60, 240, 180, 460], outline=(255, 255, 255))

    font_lg = ImageFont.load_default(size=30)
    font_sm = ImageFont.load_default(size=18)

    draw.rounded_rectangle([36, 36, 250, 74], radius=18, fill=(15, 23, 42))
    draw.text((52, 45), 'KISAN CONNECT', fill=(255, 255, 255), font=font_sm)

    draw.text((38, 175), title[:28], fill=(255, 255, 255), font=font_lg)
    draw.text((38, 222), subtitle[:42], fill=(241, 245, 249), font=font_sm)

    buffer = BytesIO()
    img.save(buffer, format='PNG')
    filename = title.lower().replace(' ', '_')[:24] + '.png'
    return ContentFile(buffer.getvalue(), name=filename)


class Command(BaseCommand):
    help = 'Seed Kisan Connect (SIH 26132) with sample Admin, Farmers, Buyers, Categories, Listings, Orders, Inquiries & Complaints.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--reset',
            action='store_true',
            help='Clear existing marketplace & non-superuser accounts before seeding.',
        )

    def handle(self, *args, **options):
        if options['reset']:
            ActivityLog.objects.all().delete()
            Complaint.objects.all().delete()
            Inquiry.objects.all().delete()
            OrderStatusHistory.objects.all().delete()
            Order.objects.all().delete()
            ProduceListing.objects.all().delete()
            Category.objects.all().delete()
            User.objects.filter(is_superuser=False).delete()
            self.stdout.write(self.style.WARNING('Cleared existing non-superuser data.'))

        # 1. Users
        admin_user, created = User.objects.get_or_create(
            username='admin',
            defaults={
                'email': 'admin@kisanconnect.in',
                'first_name': 'Kisan',
                'last_name': 'Admin',
                'role': User.Role.ADMIN,
                'phone': '+91 98000 00001',
                'location': 'New Delhi',
                'state': 'Delhi',
                'organization_name': 'SIH 26132 Central Desk',
                'is_staff': True,
                'is_superuser': True,
                'is_verified': True,
            },
        )
        if created:
            admin_user.set_password('admin123')
            admin_user.save()

        farmer1, created = User.objects.get_or_create(
            username='farmer_rajesh',
            defaults={
                'email': 'rajesh@kisanconnect.in',
                'first_name': 'Rajesh',
                'last_name': 'Patel',
                'role': User.Role.FARMER,
                'phone': '+91 98220 11223',
                'location': 'Nashik',
                'state': 'Maharashtra',
                'organization_name': 'Sahyadri Organic Farms',
                'is_verified': True,
                'bio': 'Third-generation farmer supplying fresh Nashik onions, tomatoes, and pomegranates.',
            },
        )
        if created:
            farmer1.set_password('kisan123')
            farmer1.save()

        farmer2, created = User.objects.get_or_create(
            username='farmer_anita',
            defaults={
                'email': 'anita@kisanconnect.in',
                'first_name': 'Anita',
                'last_name': 'Verma',
                'role': User.Role.FARMER,
                'phone': '+91 97550 33445',
                'location': 'Sehore',
                'state': 'Madhya Pradesh',
                'organization_name': 'Narmada Grain Collective',
                'is_verified': True,
                'bio': 'Specializing in GI-tagged Sharbati wheat, chickpeas, and organic spices.',
            },
        )
        if created:
            farmer2.set_password('kisan123')
            farmer2.save()

        buyer1, created = User.objects.get_or_create(
            username='buyer_freshmart',
            defaults={
                'email': 'procurement@freshmart.in',
                'first_name': 'Priya',
                'last_name': 'Sharma',
                'role': User.Role.BUYER,
                'phone': '+91 99110 77889',
                'location': 'Pune',
                'state': 'Maharashtra',
                'organization_name': 'FreshMart Retail & Mandis',
                'is_verified': True,
                'bio': 'Regional retail procurement partner buying directly from FPOs and farmers.',
            },
        )
        if created:
            buyer1.set_password('buyer123')
            buyer1.save()

        buyer2, created = User.objects.get_or_create(
            username='buyer_arjun',
            defaults={
                'email': 'arjun@annapurnafoods.in',
                'first_name': 'Arjun',
                'last_name': 'Mehta',
                'role': User.Role.BUYER,
                'phone': '+91 98980 55667',
                'location': 'Ahmedabad',
                'state': 'Gujarat',
                'organization_name': 'Annapurna Agro Traders',
                'is_verified': True,
            },
        )
        if created:
            buyer2.set_password('buyer123')
            buyer2.save()

        # 2. Categories
        cat_specs = [
            ('Grains & Cereals', '🌾', 'Wheat, paddy rice, millets, maize, and heritage grains'),
            ('Fresh Vegetables', '🥬', 'Farm-fresh seasonal vegetables directly from harvest'),
            ('Fruits & Orchards', '🍎', 'Tree-ripened fruits, mangoes, pomegranates, and citrus'),
            ('Pulses & Lentils', '🫘', 'Toor, moong, chana, and protein-rich farm pulses'),
            ('Spices & Herbs', '🌶️', 'Sun-dried turmeric, red chillies, cumin, and coriander'),
            ('Dairy & Honey', '🥛', 'Pure A2 ghee, raw forest honey, and farm dairy'),
        ]
        categories = {}
        for name, icon, desc in cat_specs:
            cat, _ = Category.objects.get_or_create(
                name=name,
                defaults={'icon': icon, 'description': desc, 'is_active': True},
            )
            categories[name] = cat

        # 3. Produce Listings
        if not ProduceListing.objects.exists():
            today = timezone.localdate()
            listing_specs = [
                {
                    'farmer': farmer2,
                    'category': categories['Grains & Cereals'],
                    'title': 'MP Sharbati Wheat (Golden Harvest)',
                    'description': 'Sun-cured Sehore Sharbati wheat, naturally sweet, zero chemical polish, packed in 50kg breathable jute bags.',
                    'price': Decimal('34.50'),
                    'unit': ProduceListing.Unit.KG,
                    'qty': Decimal('2500.00'),
                    'min_qty': Decimal('25.00'),
                    'grade': ProduceListing.Grade.PREMIUM,
                    'harvest_date': today - timedelta(days=5),
                    'colors': ((180, 120, 20), (120, 72, 10)),
                },
                {
                    'farmer': farmer1,
                    'category': categories['Fresh Vegetables'],
                    'title': 'Nashik Red Onions (Export Grade)',
                    'description': 'Cured red onions with tight skin and high shelf life. Ideal for wholesale markets and retail chains.',
                    'price': Decimal('28.00'),
                    'unit': ProduceListing.Unit.KG,
                    'qty': Decimal('1800.00'),
                    'min_qty': Decimal('20.00'),
                    'grade': ProduceListing.Grade.GRADE_A,
                    'harvest_date': today - timedelta(days=2),
                    'colors': ((153, 27, 68), (88, 28, 135)),
                },
                {
                    'farmer': farmer1,
                    'category': categories['Fruits & Orchards'],
                    'title': 'Bhagwa Pomegranates (Sweet Ruby)',
                    'description': 'Deep red arils, high Brix sweetness, sorted and graded in ventilated 10kg crates.',
                    'price': Decimal('115.00'),
                    'unit': ProduceListing.Unit.KG,
                    'qty': Decimal('600.00'),
                    'min_qty': Decimal('10.00'),
                    'grade': ProduceListing.Grade.ORGANIC,
                    'harvest_date': today - timedelta(days=1),
                    'colors': ((190, 18, 60), (127, 29, 29)),
                },
                {
                    'farmer': farmer2,
                    'category': categories['Pulses & Lentils'],
                    'title': 'Unpolished Desi Chana Dal',
                    'description': 'Farm-milled Bengal gram split lentils without oil or water polish. Rich aroma and quick cooking.',
                    'price': Decimal('88.00'),
                    'unit': ProduceListing.Unit.KG,
                    'qty': Decimal('950.00'),
                    'min_qty': Decimal('15.00'),
                    'grade': ProduceListing.Grade.GRADE_A,
                    'harvest_date': today - timedelta(days=8),
                    'colors': ((202, 138, 4), (113, 63, 18)),
                },
                {
                    'farmer': farmer2,
                    'category': categories['Spices & Herbs'],
                    'title': 'High-Curcumin Salem Turmeric Fingers',
                    'description': 'Single-origin sun-dried turmeric with >4.5% curcumin content. Ready for grinding or wholesale.',
                    'price': Decimal('165.00'),
                    'unit': ProduceListing.Unit.KG,
                    'qty': Decimal('420.00'),
                    'min_qty': Decimal('5.00'),
                    'grade': ProduceListing.Grade.ORGANIC,
                    'harvest_date': today - timedelta(days=12),
                    'colors': ((217, 119, 6), (146, 64, 14)),
                },
                {
                    'farmer': farmer1,
                    'category': categories['Fresh Vegetables'],
                    'title': 'Vine-Ripened Desi Tomatoes',
                    'description': 'Fresh morning-picked firm red tomatoes packed in 20kg plastic crates for immediate dispatch.',
                    'price': Decimal('420.00'),
                    'unit': ProduceListing.Unit.CRATE,
                    'qty': Decimal('140.00'),
                    'min_qty': Decimal('2.00'),
                    'grade': ProduceListing.Grade.GRADE_A,
                    'harvest_date': today,
                    'colors': ((220, 38, 38), (153, 27, 27)),
                },
                {
                    'farmer': farmer2,
                    'category': categories['Dairy & Honey'],
                    'title': 'Raw Multiflora Forest Honey',
                    'description': 'Unheated, unfiltered raw forest honey harvested sustainably by tribal apiary partners.',
                    'price': Decimal('480.00'),
                    'unit': ProduceListing.Unit.KG,
                    'qty': Decimal('180.00'),
                    'min_qty': Decimal('2.00'),
                    'grade': ProduceListing.Grade.ORGANIC,
                    'harvest_date': today - timedelta(days=4),
                    'colors': ((217, 119, 6), (120, 53, 15)),
                },
                {
                    'farmer': farmer1,
                    'category': categories['Grains & Cereals'],
                    'title': 'Indrayani Aromatic Rice (Aged 1 Year)',
                    'description': 'Fragrant Indrayani rice from Western Ghats foothills, ideal for retail and hospitality buyers.',
                    'price': Decimal('64.00'),
                    'unit': ProduceListing.Unit.KG,
                    'qty': Decimal('1100.00'),
                    'min_qty': Decimal('25.00'),
                    'grade': ProduceListing.Grade.PREMIUM,
                    'harvest_date': today - timedelta(days=14),
                    'colors': ((21, 128, 61), (20, 83, 45)),
                },
            ]

            created_listings = []
            for idx, spec in enumerate(listing_specs):
                img_file = _generate_produce_image(
                    spec['title'],
                    f"{spec['category'].name} • ₹{spec['price']}/{spec['unit']}",
                    spec['colors'][0],
                    spec['colors'][1],
                )
                listing = ProduceListing(
                    farmer=spec['farmer'],
                    category=spec['category'],
                    title=spec['title'],
                    description=spec['description'],
                    price_per_unit=spec['price'],
                    unit=spec['unit'],
                    available_quantity=spec['qty'],
                    min_order_quantity=spec['min_qty'],
                    quality_grade=spec['grade'],
                    harvest_date=spec['harvest_date'],
                    is_approved=(idx < 7),
                )
                listing.image.save(img_file.name, img_file, save=False)
                listing.save()
                created_listings.append(listing)

            # 4. Orders across Pending -> Accepted -> Confirmed -> Processing -> Completed
            order_specs = [
                (buyer1, created_listings[0], Decimal('100.00'), Order.Status.PENDING, 'Pune Wholesale Hub, Plot 14'),
                (buyer2, created_listings[1], Decimal('150.00'), Order.Status.ACCEPTED, 'APMC Yard, Ahmedabad'),
                (buyer1, created_listings[2], Decimal('40.00'), Order.Status.CONFIRMED, 'FreshMart Cold Storage, Pune'),
                (buyer2, created_listings[4], Decimal('30.00'), Order.Status.PROCESSING, 'Naroda Agro Park, Ahmedabad'),
                (buyer1, created_listings[7], Decimal('80.00'), Order.Status.COMPLETED, 'FreshMart Central Warehouse, Pune'),
            ]

            flow_chain = [
                Order.Status.PENDING,
                Order.Status.ACCEPTED,
                Order.Status.CONFIRMED,
                Order.Status.PROCESSING,
                Order.Status.COMPLETED,
            ]

            for idx, (buyer, listing, qty, target_status, addr) in enumerate(order_specs):
                order = Order.objects.create(
                    buyer=buyer,
                    farmer=listing.farmer,
                    listing=listing,
                    quantity=qty,
                    unit_price=listing.price_per_unit,
                    total_amount=qty * listing.price_per_unit,
                    delivery_address=addr,
                    notes='Please include quality test slip & harvest batch code.',
                    status=target_status,
                )
                # Backdate slightly for nice 7-day analytics chart
                Order.objects.filter(pk=order.pk).update(
                    created_at=timezone.now() - timedelta(days=max(0, 4 - idx))
                )
                target_idx = flow_chain.index(target_status)
                for step_i in range(target_idx + 1):
                    step_status = flow_chain[step_i]
                    OrderStatusHistory.objects.create(
                        order=order,
                        status=step_status,
                        note=f'Order marked as {dict(Order.Status.choices)[step_status]}',
                        changed_by=buyer if step_status == Order.Status.PENDING else listing.farmer,
                    )

            # 5. Inquiries
            Inquiry.objects.create(
                buyer=buyer1,
                farmer=farmer2,
                listing=created_listings[0],
                subject='Monthly contract pricing for Sharbati Wheat?',
                message='We need 2 tons every month for our Pune stores. Can you offer a recurring farm-gate rate?',
                status=Inquiry.Status.OPEN,
            )
            Inquiry.objects.create(
                buyer=buyer2,
                farmer=farmer1,
                listing=created_listings[1],
                subject='Moisture & curing details for Nashik Onions',
                message='Are these cured for 15+ days so they store well in transit to Gujarat?',
                farmer_reply='Yes! Fully cured for 18 days under shade nets. Moisture is optimal for long transit.',
                status=Inquiry.Status.REPLIED,
                replied_at=timezone.now() - timedelta(hours=3),
            )

            # 6. Complaints
            first_order = Order.objects.first()
            Complaint.objects.create(
                submitted_by=buyer1,
                related_order=first_order,
                category=Complaint.CategoryChoice.DELIVERY,
                priority=Complaint.Priority.MEDIUM,
                subject='Need transport permit tracking for highway checkpoint',
                description='Our logistics partner requested the mandi e-pass reference number along with dispatch.',
                status=Complaint.Status.IN_PROGRESS,
                admin_notes='Coordinating with farmer to upload e-pass PDF reference.',
                resolved_by=admin_user,
            )
            Complaint.objects.create(
                submitted_by=farmer1,
                category=Complaint.CategoryChoice.SUPPORT,
                priority=Complaint.Priority.LOW,
                subject='Request to add Cold-Storage Pomegranate sub-grade',
                description='Would love an extra quality tag for export-chilled produce.',
                status=Complaint.Status.OPEN,
            )

            # 7. Activity Log
            ActivityLog.record(ActivityLog.ActionType.REGISTER, 'Farmer Rajesh Patel joined Kisan Connect', actor=farmer1, detail='Nashik, Maharashtra')
            ActivityLog.record(ActivityLog.ActionType.REGISTER, 'Buyer FreshMart Retail joined Kisan Connect', actor=buyer1, detail='Pune, Maharashtra')
            ActivityLog.record(ActivityLog.ActionType.LISTING, '8 verified produce listings published', actor=farmer2, detail='Across 6 categories')
            ActivityLog.record(ActivityLog.ActionType.ORDER, f'Order {first_order.order_number} placed by {buyer1.display_name}', actor=buyer1, detail='Pending Farmer approval')

        self.stdout.write(self.style.SUCCESS('Kisan Connect (SIH 26132) seed data ready!'))
        self.stdout.write('Demo Credentials:')
        self.stdout.write('  Admin  : admin / admin123')
        self.stdout.write('  Farmer : farmer_rajesh / kisan123  (or farmer_anita / kisan123)')
        self.stdout.write('  Buyer  : buyer_freshmart / buyer123 (or buyer_arjun / buyer123)')
