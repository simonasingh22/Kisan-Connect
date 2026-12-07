from decimal import Decimal

from django.core.management import call_command, CommandError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from accounts.models import User
from marketplace.models import ActivityLog, Category, Complaint, Inquiry, Order, ProduceListing


class LocalMediaMigrationTests(SimpleTestCase):
    def test_media_migration_requires_cloudinary_storage(self):
        with self.assertRaisesMessage(CommandError, 'Cloudinary storage is not active'):
            call_command('migrate_local_media')


class HealthEndpointTests(SimpleTestCase):
    def test_health_endpoint_returns_ok_without_database_access(self):
        response = self.client.get(reverse('health'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b'ok')
        self.assertEqual(response['Content-Type'], 'text/plain')


class KisanConnectFlowTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username='admin_user',
            email='admin@test.com',
            password='password123',
            role=User.Role.ADMIN,
            is_staff=True,
            is_superuser=True,
        )
        self.farmer = User.objects.create_user(
            username='farmer_one',
            email='farmer@test.com',
            password='password123',
            role=User.Role.FARMER,
            location='Nashik',
            state='Maharashtra',
        )
        self.category = Category.objects.create(name='Grains', icon='🌾', is_active=True)
        self.listing = ProduceListing.objects.create(
            farmer=self.farmer,
            category=self.category,
            title='Organic Wheat',
            description='Fresh harvest',
            price_per_unit=Decimal('40.00'),
            unit=ProduceListing.Unit.KG,
            available_quantity=Decimal('200.00'),
            min_order_quantity=Decimal('10.00'),
            is_approved=True,
        )

    def test_buyer_register_order_flow_reflects_in_admin_and_farmer(self):
        # 1. Buyer registers -> auto-logs in -> goes to buyer dashboard
        reg_res = self.client.post(
            reverse('accounts:register'),
            {
                'role': 'buyer',
                'first_name': 'Sita',
                'last_name': 'Rao',
                'username': 'buyer_sita',
                'email': 'sita@test.com',
                'phone': '9876543210',
                'location': 'Pune',
                'state': 'Maharashtra',
                'organization_name': 'Sita Mart',
                'password1': 'StrongPass123!',
                'password2': 'StrongPass123!',
            },
            follow=True,
        )
        self.assertEqual(reg_res.status_code, 200)
        buyer = User.objects.get(username='buyer_sita')
        self.assertTrue(ActivityLog.objects.filter(actor=buyer, action_type=ActivityLog.ActionType.REGISTER).exists())

        # Authorization check: buyer cannot access admin panel or farmer dashboard
        self.assertEqual(self.client.get(reverse('marketplace:admin_dashboard')).status_code, 403)
        self.assertEqual(self.client.get(reverse('marketplace:farmer_dashboard')).status_code, 403)

        # 2. Buyer places order (Pending) and sends inquiry
        order_res = self.client.post(
            reverse('marketplace:place_order', args=[self.listing.pk]),
            {
                'quantity': '25',
                'delivery_address': 'Pune Market Yard',
                'notes': 'Deliver morning',
            },
            follow=True,
        )
        self.assertEqual(order_res.status_code, 200)
        order = Order.objects.get(buyer=buyer)
        self.assertEqual(order.status, Order.Status.PENDING)
        self.assertEqual(order.total_amount, Decimal('1000.00'))
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.available_quantity, Decimal('175.00'))

        self.client.post(
            reverse('marketplace:send_inquiry', args=[self.listing.pk]),
            {'subject': 'Bulk rate', 'message': 'Any discount for 500kg?'},
        )
        inquiry = Inquiry.objects.get(buyer=buyer)
        self.assertEqual(inquiry.status, Inquiry.Status.OPEN)

        # Buyer submits a complaint
        self.client.post(
            reverse('marketplace:submit_complaint'),
            {
                'related_order': order.pk,
                'category': Complaint.CategoryChoice.DELIVERY,
                'priority': Complaint.Priority.HIGH,
                'subject': 'Need dispatch confirmation',
                'description': 'Please share dispatch slot.',
            },
        )
        complaint = Complaint.objects.get(submitted_by=buyer)

        # 3. Farmer logs in and advances order: Pending -> Accepted -> Confirmed -> Processing
        self.client.logout()
        self.client.login(username='farmer_one', password='password123')
        for next_status in ['accepted', 'confirmed', 'processing']:
            self.client.post(
                reverse('marketplace:farmer_order_status_update', args=[order.pk]),
                {'status': next_status},
            )
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PROCESSING)
        self.assertEqual(order.history.count(), 4)

        # Farmer replies to inquiry
        self.client.post(
            reverse('marketplace:farmer_inquiry_reply', args=[inquiry.pk]),
            {'farmer_reply': 'Yes, 5% discount on 500kg.'},
        )
        inquiry.refresh_from_db()
        self.assertEqual(inquiry.status, Inquiry.Status.REPLIED)

        # 4. Admin logs in and sees Buyer, Order, Inquiry, Complaint & Live Stats reflected
        self.client.logout()
        self.client.login(username='admin_user', password='password123')
        admin_res = self.client.get(reverse('marketplace:admin_dashboard'))
        self.assertEqual(admin_res.status_code, 200)
        self.assertContains(admin_res, 'buyer_sita')
        self.assertContains(admin_res, order.order_number)

        live_res = self.client.get(reverse('marketplace:admin_live_stats_api'))
        self.assertEqual(live_res.status_code, 200)
        data = live_res.json()
        self.assertEqual(data['summary']['buyers_count'], 1)
        self.assertEqual(data['summary']['status_counts']['processing'], 1)

        # Admin resolves complaint
        self.client.post(
            reverse('marketplace:admin_complaint_resolve', args=[complaint.pk]),
            {'status': Complaint.Status.RESOLVED, 'admin_notes': 'Dispatch slot shared'},
        )
        complaint.refresh_from_db()
        self.assertEqual(complaint.status, Complaint.Status.RESOLVED)

    def test_forgot_password_local_demo_flow(self):
        res = self.client.post(
            reverse('accounts:password_reset'),
            {'identifier': 'farmer_one'},
            follow=True,
        )
        self.assertEqual(res.status_code, 200)
        reset_link = self.client.session.get('demo_reset_link')
        self.assertIsNotNone(reset_link)

        confirm_res = self.client.post(
            reset_link,
            {'new_password1': 'NewFarmerPass123!', 'new_password2': 'NewFarmerPass123!'},
            follow=True,
        )
        self.assertEqual(confirm_res.status_code, 200)
        self.assertTrue(self.client.login(username='farmer_one', password='NewFarmerPass123!'))

    def test_all_pages_render_for_respective_roles(self):
        # Public pages
        for url in [
            reverse('marketplace:home'),
            reverse('marketplace:marketplace_list'),
            reverse('marketplace:listing_detail', args=[self.listing.pk]),
            reverse('accounts:login'),
            reverse('accounts:register'),
            reverse('accounts:password_reset'),
        ]:
            self.assertEqual(self.client.get(url).status_code, 200)

        # Farmer pages
        self.client.login(username='farmer_one', password='password123')
        for url in [
            reverse('marketplace:farmer_dashboard'),
            reverse('marketplace:listing_create'),
            reverse('marketplace:listing_edit', args=[self.listing.pk]),
            reverse('accounts:profile'),
        ]:
            self.assertEqual(self.client.get(url).status_code, 200)
        self.client.logout()

        # Admin pages
        self.client.login(username='admin_user', password='password123')
        for url in [
            reverse('marketplace:admin_dashboard'),
            reverse('marketplace:admin_users'),
            reverse('marketplace:admin_listings'),
            reverse('marketplace:admin_inquiries'),
            reverse('marketplace:admin_complaints'),
        ]:
            self.assertEqual(self.client.get(url).status_code, 200)

    def test_legacy_category_urls_redirect_without_changing_category_data(self):
        category_count = Category.objects.count()
        self.client.force_login(self.admin)

        for url in [
            reverse('marketplace:admin_categories'),
            reverse('marketplace:admin_category_action', args=[str(self.category.pk)]),
        ]:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertRedirects(response, reverse('marketplace:admin_dashboard'))

        response = self.client.post(
            reverse('marketplace:admin_categories'),
            {'name': 'New category'},
        )
        self.assertRedirects(response, reverse('marketplace:admin_dashboard'))
        self.assertEqual(Category.objects.count(), category_count)

    def test_new_listing_form_saves_without_category(self):
        self.client.force_login(self.farmer)

        form_response = self.client.get(reverse('marketplace:listing_create'))
        self.assertEqual(form_response.status_code, 200)
        self.assertNotIn('category', form_response.context['form'].fields)
        self.assertNotContains(form_response, 'Category *')

        listing_data = {
            'title': 'Uncategorized listing',
            'description': 'A listing without a category.',
            'price_per_unit': '25.00',
            'unit': ProduceListing.Unit.KG,
            'available_quantity': '100.00',
            'min_order_quantity': '10.00',
            'quality_grade': ProduceListing.Grade.GRADE_A,
            'location': 'Ludhiana, Punjab',
            'status': ProduceListing.Status.ACTIVE,
        }
        response = self.client.post(reverse('marketplace:listing_create'), listing_data)
        self.assertRedirects(response, reverse('marketplace:farmer_dashboard'))
        listing = ProduceListing.objects.get(title='Uncategorized listing')
        self.assertIsNone(listing.category_id)
        self.assertFalse(listing.is_approved)

    def test_editing_legacy_listing_does_not_require_or_remove_category(self):
        self.client.force_login(self.farmer)

        response = self.client.get(
            reverse('marketplace:listing_edit', args=[self.listing.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn('category', response.context['form'].fields)
        self.assertNotContains(response, 'Category *')
        self.assertEqual(self.listing.category, self.category)
        edit_response = self.client.post(
            reverse('marketplace:listing_edit', args=[self.listing.pk]),
            {
                'title': self.listing.title,
                'description': self.listing.description,
                'price_per_unit': str(self.listing.price_per_unit),
                'unit': self.listing.unit,
                'available_quantity': str(self.listing.available_quantity),
                'min_order_quantity': str(self.listing.min_order_quantity),
                'quality_grade': self.listing.quality_grade,
                'harvest_date': '',
                'location': self.listing.location,
                'status': self.listing.status,
            },
        )

        self.assertEqual(edit_response.status_code, 302)
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.category, self.category)
        self.assertEqual(self.listing.title, 'Organic Wheat')
        self.assertTrue(self.listing.is_approved)

    def test_null_category_listing_browses_and_can_be_ordered(self):
        listing = ProduceListing.objects.create(
            farmer=self.farmer,
            category=None,
            title='Fresh Rice',
            description='New rice listing.',
            price_per_unit=Decimal('30.00'),
            available_quantity=Decimal('50.00'),
            min_order_quantity=Decimal('5.00'),
            is_approved=True,
        )

        marketplace_response = self.client.get(
            reverse('marketplace:marketplace_list') + '?category=legacy-category'
        )
        self.assertEqual(marketplace_response.status_code, 200)
        self.assertContains(marketplace_response, listing.title)
        self.assertContains(marketplace_response, self.listing.title)
        self.assertNotContains(marketplace_response, 'Category')

        detail_response = self.client.get(
            reverse('marketplace:listing_detail', args=[listing.pk])
        )
        self.assertEqual(detail_response.status_code, 200)
        self.assertContains(detail_response, listing.title)
        self.assertTrue(listing.is_orderable)

        buyer = User.objects.create_user(
            username='buyer_without_category',
            email='buyer_without_category@test.com',
            password='password123',
            role=User.Role.BUYER,
        )
        self.client.force_login(buyer)
        order_response = self.client.post(
            reverse('marketplace:place_order', args=[listing.pk]),
            {'quantity': '5', 'delivery_address': 'Market Road'},
        )
        self.assertRedirects(
            order_response,
            reverse('marketplace:order_detail', args=[Order.objects.get(buyer=buyer).pk]),
        )
        self.assertEqual(Order.objects.get(buyer=buyer).listing, listing)

    def test_django_admin_changelists_render_for_object_id_models(self):
        self.client.force_login(self.admin)

        for url in [
            reverse('admin:accounts_user_changelist'),
            reverse('admin:marketplace_producelisting_changelist'),
            reverse('admin:marketplace_order_changelist'),
        ]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_register_as_admin_and_listing_approval_flow(self):
        # Register a new admin directly
        reg_admin = self.client.post(
            reverse('accounts:register'),
            {
                'role': 'admin',
                'first_name': 'Meera',
                'last_name': 'Admin',
                'username': 'admin_meera',
                'email': 'meera@test.com',
                'phone': '9876500000',
                'location': 'Delhi',
                'state': 'Delhi',
                'organization_name': 'Central Desk',
                'password1': 'StrongPass123!',
                'password2': 'StrongPass123!',
            },
            follow=True,
        )
        self.assertEqual(reg_admin.status_code, 200)
        meera = User.objects.get(username='admin_meera')
        self.assertEqual(meera.role, User.Role.ADMIN)
        self.assertTrue(meera.is_platform_admin)

        # Create unapproved farmer listing and verify Admin approve toggles state & button
        pending_item = ProduceListing.objects.create(
            farmer=self.farmer,
            category=self.category,
            title='Pending Basmati Rice',
            description='Needs approval',
            price_per_unit=Decimal('90.00'),
            unit=ProduceListing.Unit.KG,
            available_quantity=Decimal('100.00'),
            min_order_quantity=Decimal('5.00'),
            is_approved=False,
        )
        list_page = self.client.get(reverse('marketplace:admin_listings'))
        self.assertContains(list_page, 'Pending Approval')
        self.assertContains(list_page, '✓ Approve')

        approve_res = self.client.post(
            reverse('marketplace:admin_listing_action', args=[pending_item.pk]),
            {'action': 'approve'},
            follow=True,
        )
        self.assertEqual(approve_res.status_code, 200)
        pending_item.refresh_from_db()
        self.assertTrue(pending_item.is_approved)
        self.assertContains(approve_res, 'is now APPROVED')
        self.assertNotContains(approve_res, '>✓ Approve</button>')


