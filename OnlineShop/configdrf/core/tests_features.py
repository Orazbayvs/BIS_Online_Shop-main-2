"""Tests for review moderation, accounting, backups, catalogue search, and login fixes."""

import gzip
from datetime import timedelta
import json
import shutil
import tempfile
from decimal import Decimal
from io import StringIO
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from .models import (
    Category,
    CustomerNotification,
    Order,
    OrderItem,
    Payment,
    Product,
    ProductReview,
    SecurityAuditLog,
)
from .review_moderation import assess_review

User = get_user_model()


def make_user(email, role, **extra):
    return User.objects.create_user(
        email=email, password='Strong-pass-2026', role=role,
        first_name=email.split('@')[0], last_name='Test', address='1 Test Street', **extra,
    )


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class FeatureTestBase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.buyer = make_user('buyer@example.com', 'buyer')
        self.other_buyer = make_user('other@example.com', 'buyer')
        self.manager = make_user('manager@example.com', 'manager')
        self.head = make_user('head@example.com', 'head_manager')
        self.security = make_user('security@example.com', 'security_manager')
        self.accountant = make_user('accountant@example.com', 'accountant')
        self.warehouse = make_user('warehouse@example.com', 'warehouse')
        self.admin = make_user('dba@example.com', 'admin')
        self.audio = Category.objects.create(name='Audio')
        self.home = Category.objects.create(name='Home appliances')
        self.headphones = Product.objects.create(
            name='Wireless Headphones', sku='HP-1', price='100.00', description='Noise cancelling',
            stock_qty=5, category=self.audio,
        )
        self.speaker = Product.objects.create(
            name='Bluetooth Speaker', sku='SP-1', price='250.00', description='Portable sound',
            stock_qty=0, category=self.audio,
        )
        self.kettle = Product.objects.create(
            name='Electric Kettle', sku='KT-1', price='40.00', description='Fast boil',
            stock_qty=12, category=self.home,
        )

    def make_order(self, user, product, quantity, status, payment_status, method='card'):
        order = Order.objects.create(
            user=user, status=status, delivery_address='Street 1',
            total_amount=Decimal(product.price) * quantity,
        )
        OrderItem.objects.create(order=order, product=product, quantity=quantity, unit_price=product.price)
        Payment.objects.create(
            order=order, amount=order.total_amount, method=method, status=payment_status,
            paid_at=timezone.now() if payment_status == 'Paid' else None,
        )
        return order


class ReviewModerationTests(FeatureTestBase):
    def post_review(self, user=None, rating=4, comment='Good product'):
        self.client.force_authenticate(user or self.buyer)
        return self.client.post(
            f'/api/products/{self.headphones.id}/reviews/',
            {'rating': rating, 'comment': comment}, format='json',
        )

    def test_routine_review_is_automatically_published(self):
        created = self.post_review(comment='Comfortable and works well.')
        self.client.force_authenticate(self.other_buyer)
        public_view = self.client.get(f'/api/products/{self.headphones.id}/reviews/')
        product = self.client.get(f'/api/products/{self.headphones.id}/')

        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.data['status'], 'approved')
        self.assertEqual(len(public_view.data), 1)
        self.assertEqual(product.data['rating_count'], 1)

    def test_risky_review_stays_pending_and_hidden_from_public(self):
        created = self.post_review(comment='Contact me at buyer@example.com')
        own_view = self.client.get(f'/api/products/{self.headphones.id}/reviews/')
        self.client.force_authenticate(self.other_buyer)
        public_view = self.client.get(f'/api/products/{self.headphones.id}/reviews/')
        product = self.client.get(f'/api/products/{self.headphones.id}/')

        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.data['status'], 'pending')
        self.assertIn('email address', created.data['moderation_note'])
        self.assertEqual(len(own_view.data), 1)
        self.assertEqual(public_view.data, [])
        self.assertEqual(product.data['rating_count'], 0)

    def test_automatic_review_checks_flag_links_contact_card_data_and_profanity(self):
        comments = (
            'Visit https://example.com',
            'Write to buyer@example.com',
            'Call +1 (202) 555-0182',
            'Card number 4111 1111 1111 1111',
            'This product is shit.',
        )
        for comment in comments:
            with self.subTest(comment=comment):
                status, flags = assess_review(comment)
                self.assertEqual(status, ProductReview.STATUS_PENDING)
                self.assertTrue(flags)

    def test_manager_approves_review_customer_is_notified_and_rating_counts(self):
        review_id = self.post_review(rating=5, comment='Contact me at buyer@example.com').data['id']
        self.client.force_authenticate(self.manager)
        queue = self.client.get('/api/reviews/moderation/')
        approved = self.client.patch(f'/api/reviews/{review_id}/moderate/', {'status': 'approved'}, format='json')
        self.client.force_authenticate(None)
        public_view = self.client.get(f'/api/products/{self.headphones.id}/reviews/')
        product = self.client.get(f'/api/products/{self.headphones.id}/')

        self.assertEqual(queue.status_code, 200)
        self.assertEqual(queue.data['counts']['pending'], 1)
        self.assertEqual([row['id'] for row in queue.data['results']], [review_id])
        self.assertNotIn('email', queue.data['results'][0]['user'])
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(len(public_view.data), 1)
        self.assertEqual(product.data['average_rating'], 5.0)
        self.assertTrue(CustomerNotification.objects.filter(
            user=self.buyer, notification_type='review_moderated',
        ).exists())
        self.assertTrue(SecurityAuditLog.objects.filter(event_type='product_review_moderated').exists())

    def test_rejection_requires_reason_and_author_sees_it(self):
        review_id = self.post_review(comment='Call me at +1 (202) 555-0182').data['id']
        self.client.force_authenticate(self.manager)
        missing_reason = self.client.patch(f'/api/reviews/{review_id}/moderate/', {'status': 'rejected'}, format='json')
        rejected = self.client.patch(
            f'/api/reviews/{review_id}/moderate/', {'status': 'rejected', 'note': 'Contains a phone number'},
            format='json',
        )
        self.client.force_authenticate(self.buyer)
        own_view = self.client.get(f'/api/products/{self.headphones.id}/reviews/')

        self.assertEqual(missing_reason.status_code, 400)
        self.assertEqual(rejected.status_code, 200)
        self.assertEqual(own_view.data[0]['status'], 'rejected')
        self.assertEqual(own_view.data[0]['moderation_note'], 'Contains a phone number')

    def test_editing_approved_review_runs_automatic_checks_again(self):
        review = ProductReview.objects.create(product=self.headphones, user=self.buyer, rating=5)
        self.client.force_authenticate(self.buyer)
        edited = self.client.patch(
            f'/api/products/{self.headphones.id}/reviews/{review.id}/', {'rating': 2, 'comment': ''}, format='json',
        )
        review.refresh_from_db()

        self.assertEqual(edited.status_code, 200)
        self.assertEqual(review.status, 'approved')
        self.assertEqual(review.comment, '')
        self.assertEqual(self.client.get(f'/api/products/{self.headphones.id}/').data['rating_count'], 1)

    def test_editing_review_with_risk_signal_sends_it_to_moderation(self):
        review = ProductReview.objects.create(product=self.headphones, user=self.buyer, rating=5)
        self.client.force_authenticate(self.buyer)
        edited = self.client.patch(
            f'/api/products/{self.headphones.id}/reviews/{review.id}/',
            {'comment': 'Visit https://example.com'},
            format='json',
        )
        review.refresh_from_db()

        self.assertEqual(edited.status_code, 200)
        self.assertEqual(review.status, ProductReview.STATUS_PENDING)
        self.assertEqual(self.client.get(f'/api/products/{self.headphones.id}/').data['rating_count'], 0)

    def test_only_sales_or_head_managers_can_moderate(self):
        review_id = self.post_review().data['id']
        for user in (self.buyer, self.warehouse, self.accountant, self.security):
            self.client.force_authenticate(user)
            self.assertEqual(self.client.get('/api/reviews/moderation/').status_code, 403)
            self.assertEqual(self.client.patch(
                f'/api/reviews/{review_id}/moderate/', {'status': 'approved'}, format='json',
            ).status_code, 403)
        self.client.force_authenticate(self.head)
        self.assertEqual(self.client.patch(
            f'/api/reviews/{review_id}/moderate/', {'status': 'approved'}, format='json',
        ).status_code, 200)

    def test_dashboard_reports_pending_reviews(self):
        self.post_review(comment='Visit https://example.com')
        self.client.force_authenticate(self.head)
        self.assertEqual(self.client.get('/api/dashboard/overview/').data['pending_reviews'], 1)


class AccountingTests(FeatureTestBase):
    def setUp(self):
        super().setUp()
        self.make_order(self.buyer, self.headphones, 2, 'Delivered', 'Paid')            # 200 paid
        self.make_order(self.buyer, self.kettle, 1, 'New', 'Pending', 'cash_on_delivery')  # 40 receivable
        self.make_order(self.other_buyer, self.kettle, 3, 'Cancelled', 'Refunded')      # 120 refunded
        self.make_order(self.other_buyer, self.headphones, 1, 'Cancelled', 'Failed')    # 100 failed

    def test_summary_reconciles_payments(self):
        self.client.force_authenticate(self.accountant)
        response = self.client.get('/api/accounting/summary/')
        data = response.data

        self.assertEqual(response.status_code, 200)
        self.assertEqual(data['order_count'], 2)
        self.assertEqual(data['cancelled_order_count'], 2)
        self.assertEqual(data['booked_sales'], Decimal('240.00'))
        self.assertEqual(data['collected'], Decimal('200.00'))
        self.assertEqual(data['refunded'], Decimal('120.00'))
        self.assertEqual(data['gross_receipts'], Decimal('320.00'))
        self.assertEqual(data['receivables'], Decimal('40.00'))
        self.assertEqual(data['vat_included'], Decimal('21.43'))
        self.assertEqual(data['net_revenue_excluding_vat'], Decimal('178.57'))
        self.assertEqual(data['average_order_value'], Decimal('120.00'))
        card = next(row for row in data['by_payment_method'] if row['method'] == 'card')
        self.assertEqual(card['collected'], Decimal('200.00'))
        self.assertEqual(data['by_category'][0]['category'], 'Audio')
        self.assertEqual(len(data['by_month']), 1)

    def test_transactions_filter_and_hide_customer_contact_data(self):
        self.client.force_authenticate(self.head)
        response = self.client.get('/api/accounting/transactions/?status=Paid')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)
        row = response.data['results'][0]
        self.assertEqual(row['amount'], Decimal('200.00'))
        self.assertNotIn('email', row)
        self.assertNotIn('delivery_address', row)

    def test_csv_export_and_audit(self):
        self.client.force_authenticate(self.accountant)
        response = self.client.get('/api/accounting/export/')
        body = response.content.decode('utf-8-sig')

        self.assertEqual(response.status_code, 200)
        self.assertIn('text/csv', response['Content-Type'])
        self.assertIn('Order ID,Order date', body)
        self.assertEqual(len(body.strip().splitlines()), 5)
        self.assertTrue(SecurityAuditLog.objects.filter(event_type='accounting_ledger_exported').exists())

    def test_period_filter_and_validation(self):
        self.client.force_authenticate(self.accountant)
        empty = self.client.get('/api/accounting/summary/?date_from=2000-01-01&date_to=2000-01-31')
        bad = self.client.get('/api/accounting/summary/?date_from=2026-02-10&date_to=2026-01-01')
        malformed = self.client.get('/api/accounting/summary/?date_from=yesterday')

        self.assertEqual(empty.data['collected'], Decimal('0.00'))
        self.assertEqual(empty.data['order_count'], 0)
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(malformed.status_code, 400)

    def test_other_roles_cannot_read_accounting(self):
        for user in (self.buyer, self.manager, self.warehouse, self.security):
            self.client.force_authenticate(user)
            self.assertEqual(self.client.get('/api/accounting/summary/').status_code, 403)
            self.assertEqual(self.client.get('/api/accounting/export/').status_code, 403)

    def test_head_manager_can_create_and_assign_accountant(self):
        self.client.force_authenticate(self.head)
        created = self.client.post('/api/users/', {
            'email': 'books@example.com', 'password': 'Very-strong-pass-2026', 'first_name': 'Book',
            'last_name': 'Keeper', 'role': 'accountant',
        }, format='json')
        reassigned = self.client.patch(f'/api/users/{self.buyer.id}/role/', {'role': 'accountant'}, format='json')

        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.data['role'], 'accountant')
        self.assertEqual(reassigned.status_code, 200)


class BackupTests(FeatureTestBase):
    def setUp(self):
        super().setUp()
        self.tmp = Path(tempfile.mkdtemp())
        self.override = override_settings(BACKUP_DIR=self.tmp)
        self.override.enable()

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_backup_command_writes_portable_fixture_and_rotates(self):
        call_command('backup_db', label='nightly', stdout=StringIO())
        call_command('backup_db', label='nightly', stdout=StringIO())
        call_command('backup_db', label='nightly', keep=1, stdout=StringIO())
        files = sorted(self.tmp.glob('*.json.gz'))

        self.assertEqual(len(files), 1)
        with gzip.open(files[0], 'rt', encoding='utf-8') as handle:
            rows = json.load(handle)
        models = {row['model'] for row in rows}
        self.assertIn('core.product', models)
        self.assertIn('core.user', models)
        self.assertNotIn('contenttypes.contenttype', models)

    def test_restore_requires_confirmation(self):
        call_command('backup_db', stdout=StringIO())
        name = next(self.tmp.glob('*.json.gz')).name
        with self.assertRaises(CommandError):
            call_command('restore_db', name, stdout=StringIO())

    def test_admin_api_creates_lists_and_downloads_backup(self):
        self.client.force_authenticate(self.admin)
        created = self.client.post('/api/backups/', {'label': 'before_demo'}, format='json')
        listed = self.client.get('/api/backups/')
        download = self.client.get(f"/api/backups/{created.data['name']}/download/")

        self.assertEqual(created.status_code, 201)
        self.assertEqual(listed.data['results'][0]['name'], created.data['name'])
        self.assertEqual(download.status_code, 200)
        self.assertGreater(len(b''.join(download.streaming_content)), 100)
        self.assertTrue(SecurityAuditLog.objects.filter(event_type='database_backup_created').exists())

    def test_backup_api_is_admin_only_and_rejects_path_traversal(self):
        for user in (self.head, self.security, self.accountant, self.buyer):
            self.client.force_authenticate(user)
            self.assertEqual(self.client.get('/api/backups/').status_code, 403)
            self.assertEqual(self.client.post('/api/backups/', {}, format='json').status_code, 403)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get('/api/backups/..%2Fsettings.py/download/').status_code, 404)
        self.assertEqual(self.client.post('/api/backups/', {'label': '../x'}, format='json').status_code, 400)


class BackupRestoreRoundTripTests(TransactionTestCase):
    """loaddata/flush need real transactions, so this runs outside the default test wrapper."""

    def test_restore_brings_back_deleted_data(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            with override_settings(BACKUP_DIR=tmp):
                category = Category.objects.create(name='Restore me')
                Product.objects.create(
                    name='Kept product', sku='KEEP-1', price='10.00', description='x', category=category,
                )
                call_command('backup_db', label='roundtrip', stdout=StringIO())
                name = next(tmp.glob('*roundtrip*.json.gz')).name
                Product.objects.all().delete()
                call_command('restore_db', name, yes_i_understand=True, stdout=StringIO())
                self.assertTrue(Product.objects.filter(sku='KEEP-1').exists())
                self.assertTrue(any(path.name.startswith('onlineshop-') and 'prerestore' in path.name
                                    for path in tmp.iterdir()))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class CatalogueSearchTests(FeatureTestBase):
    def ids(self, query):
        response = self.client.get(f'/api/products/{query}')
        self.assertEqual(response.status_code, 200, response.data)
        return [row['id'] for row in response.data['results']]

    def test_price_stock_and_rating_filters(self):
        ProductReview.objects.create(product=self.kettle, user=self.buyer, rating=5)
        ProductReview.objects.create(product=self.headphones, user=self.buyer, rating=2)
        ProductReview.objects.create(
            product=self.headphones, user=self.other_buyer, rating=5, status=ProductReview.STATUS_PENDING,
        )

        self.assertEqual(self.ids('?min_price=50&max_price=150'), [self.headphones.id])
        self.assertEqual(set(self.ids('?in_stock=true')), {self.headphones.id, self.kettle.id})
        self.assertEqual(self.ids('?min_rating=4'), [self.kettle.id])
        self.assertEqual(self.ids('?ordering=rating')[0], self.kettle.id)

    def test_search_matches_sku_and_category_name(self):
        self.assertEqual(self.ids('?search=kt-1'), [self.kettle.id])
        self.assertEqual(set(self.ids('?search=appliances')), {self.kettle.id})

    def test_ordering_options_and_page_size(self):
        self.make_order(self.buyer, self.kettle, 4, 'Paid', 'Paid')
        self.assertEqual(self.ids('?ordering=popular')[0], self.kettle.id)
        self.assertEqual(self.ids('?ordering=newest')[0], self.kettle.id)
        self.assertEqual(self.ids('?ordering=-price')[0], self.speaker.id)
        paged = self.client.get('/api/products/?page_size=2')
        self.assertEqual(paged.data['count'], 3)
        self.assertEqual(len(paged.data['results']), 2)
        self.assertIsNotNone(paged.data['next'])

    def test_invalid_filters_are_rejected(self):
        self.assertEqual(self.client.get('/api/products/?min_price=abc').status_code, 400)
        self.assertEqual(self.client.get('/api/products/?min_price=-1').status_code, 400)
        self.assertEqual(self.client.get('/api/products/?min_price=9&max_price=1').status_code, 400)
        self.assertEqual(self.client.get('/api/products/?min_rating=7').status_code, 400)

    def test_suggestions_prefer_prefix_matches_and_skip_inactive(self):
        Product.objects.create(
            name='Hidden Kettle', sku='HD-1', price='9.00', description='x', category=self.home, is_active=False,
        )
        Product.objects.create(name='Tea Kettle', sku='TK-1', price='15.00', description='x', category=self.home)
        response = self.client.get('/api/products/suggest/?q=ket')
        names = [row['name'] for row in response.data]

        self.assertEqual(names, ['Electric Kettle', 'Tea Kettle'])
        self.assertEqual(self.client.get('/api/products/suggest/?q=k').data, [])


class LoginTests(FeatureTestBase):
    def test_login_email_is_case_insensitive(self):
        response = self.client.post(
            '/api/login/', {'email': '  Buyer@Example.COM ', 'password': 'Strong-pass-2026'}, format='json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn('access', response.data)


class RequestFilterTests(FeatureTestBase):
    """Filters and search for orders, support tickets, wishlist and waiting list."""

    def setUp(self):
        super().setUp()
        self.paid = self.make_order(self.buyer, self.headphones, 2, 'Paid', 'Paid')            # 200
        self.new_cod = self.make_order(self.buyer, self.kettle, 1, 'New', 'Pending', 'cash_on_delivery')  # 40
        self.other = self.make_order(self.other_buyer, self.kettle, 5, 'Delivered', 'Paid')   # 200

    def order_ids(self, user, query=''):
        self.client.force_authenticate(user)
        response = self.client.get(f'/api/orders/{query}')
        self.assertEqual(response.status_code, 200, response.data)
        return [row['id'] for row in response.data]

    # Orders --------------------------------------------------------------------------

    def test_customer_order_filters_stay_within_own_orders(self):
        self.assertEqual(self.order_ids(self.buyer), [self.new_cod.id, self.paid.id])
        self.assertEqual(self.order_ids(self.buyer, '?status=Paid'), [self.paid.id])
        self.assertEqual(self.order_ids(self.buyer, '?status=New,Paid&ordering=total'), [self.new_cod.id, self.paid.id])
        self.assertEqual(self.order_ids(self.buyer, '?payment_method=cash_on_delivery'), [self.new_cod.id])
        self.assertEqual(self.order_ids(self.buyer, '?search=kettle'), [self.new_cod.id])
        self.assertEqual(self.order_ids(self.buyer, f'?search=%23{self.paid.id}'), [self.paid.id])
        # Another customer's order number never leaks through search.
        self.assertEqual(self.order_ids(self.buyer, f'?search={self.other.id}'), [])

    def test_manager_order_filters_by_total_customer_payment_and_date(self):
        self.assertEqual(self.order_ids(self.manager, '?min_total=100&ordering=oldest'), [self.paid.id, self.other.id])
        self.assertEqual(self.order_ids(self.manager, f'?customer={self.other_buyer.id}'), [self.other.id])
        self.assertEqual(self.order_ids(self.manager, '?payment_status=Pending'), [self.new_cod.id])
        self.assertEqual(self.order_ids(self.manager, '?date_from=2000-01-01&date_to=2000-01-02'), [])
        self.assertEqual(len(self.order_ids(self.manager, '?search=street')), 3)

    def test_invalid_order_filters_are_rejected(self):
        self.client.force_authenticate(self.manager)
        for query in ('?status=Lost', '?ordering=random', '?min_total=-5', '?min_total=9&max_total=1',
                      '?date_from=yesterday', '?date_from=2026-02-01&date_to=2026-01-01', '?customer=abc'):
            self.assertEqual(self.client.get(f'/api/orders/{query}').status_code, 400, query)

    def test_warehouse_cannot_filter_by_payment_or_customer(self):
        self.client.force_authenticate(self.warehouse)
        self.assertEqual(self.client.get('/api/orders/?status=Paid').status_code, 200)
        self.assertEqual(self.client.get('/api/orders/?payment_status=Paid').status_code, 403)
        self.assertEqual(self.client.get(f'/api/orders/?customer={self.buyer.id}').status_code, 403)

    # Support tickets -------------------------------------------------------------------

    def make_ticket(self, customer, subject, category='general', status='Open', handled_by=None):
        from .models import SupportTicket
        return SupportTicket.objects.create(
            customer=customer, subject=subject, message='Please help with this request.',
            category=category, status=status, handled_by=handled_by,
        )

    def ticket_ids(self, user, query=''):
        self.client.force_authenticate(user)
        response = self.client.get(f'/api/support-tickets/{query}')
        self.assertEqual(response.status_code, 200, response.data)
        return {row['id'] for row in response.data}

    def test_support_ticket_filters(self):
        late = self.make_ticket(self.buyer, 'Late delivery', category='order')
        login = self.make_ticket(self.buyer, 'Cannot sign in', category='account', status='Resolved')
        other = self.make_ticket(self.other_buyer, 'Broken kettle', category='product', handled_by=self.manager)

        self.assertEqual(self.ticket_ids(self.buyer, '?status=Open'), {late.id})
        self.assertEqual(self.ticket_ids(self.buyer, '?category=account'), {login.id})
        self.assertEqual(self.ticket_ids(self.buyer, '?search=delivery'), {late.id})
        self.assertEqual(self.ticket_ids(self.buyer, '?search=kettle'), set())  # not their ticket
        self.assertEqual(self.ticket_ids(self.manager, '?assigned=me'), {other.id})
        self.assertEqual(self.ticket_ids(self.manager, '?assigned=unassigned'), {late.id, login.id})
        self.assertEqual(self.ticket_ids(self.manager, '?status=Open,Resolved&category=order,account'), {late.id, login.id})

    def test_support_ticket_filter_validation(self):
        self.client.force_authenticate(self.buyer)
        self.assertEqual(self.client.get('/api/support-tickets/?assigned=me').status_code, 400)
        self.assertEqual(self.client.get('/api/support-tickets/?status=Waiting').status_code, 400)
        self.client.force_authenticate(self.manager)
        self.assertEqual(self.client.get('/api/support-tickets/?assigned=someone').status_code, 400)

    # Wishlist and waiting list -------------------------------------------------------

    def test_wishlist_filters(self):
        from .models import WishlistItem
        WishlistItem.objects.create(user=self.buyer, product=self.headphones)
        WishlistItem.objects.create(user=self.buyer, product=self.speaker)
        WishlistItem.objects.create(user=self.buyer, product=self.kettle)
        WishlistItem.objects.create(user=self.other_buyer, product=self.kettle)
        self.client.force_authenticate(self.buyer)

        def products(query):
            response = self.client.get(f'/api/wishlist/{query}')
            self.assertEqual(response.status_code, 200, response.data)
            return [row['product'] for row in response.data]

        self.assertEqual(len(products('')), 3)
        self.assertEqual(products('?availability=out_of_stock'), [self.speaker.id])
        self.assertEqual(products(f'?category={self.home.id}'), [self.kettle.id])
        self.assertEqual(products('?search=sound'), [self.speaker.id])
        self.assertEqual(products('?ordering=-price'), [self.speaker.id, self.headphones.id, self.kettle.id])
        self.assertEqual(self.client.get('/api/wishlist/?availability=soon').status_code, 400)

    def test_waitlist_status_filter_hides_entries_the_customer_removed(self):
        from .models import WaitlistItem
        waiting = WaitlistItem.objects.create(user=self.buyer, product=self.speaker)
        notified = WaitlistItem.objects.create(
            user=self.buyer, product=self.headphones, is_active=False, notified_at=timezone.now(),
        )
        WaitlistItem.objects.create(user=self.buyer, product=self.kettle, is_active=False)  # removed by customer
        self.client.force_authenticate(self.buyer)

        def ids(query=''):
            return {row['id'] for row in self.client.get(f'/api/waitlist/{query}').data}

        self.assertEqual(ids(), {waiting.id, notified.id})
        self.assertEqual(ids('?status=active'), {waiting.id})
        self.assertEqual(ids('?status=notified'), {notified.id})
        self.assertEqual(self.client.get('/api/waitlist/?status=old').status_code, 400)


class SupportStatisticsTests(FeatureTestBase):
    """KPIs for the support team: response and resolution times, categories, staff, trend."""

    def ticket(self, subject, *, category='general', status='Open', created_minutes_ago=60,
               first_response_after=None, resolved_after=None, handled_by=None, response=''):
        from .models import SupportTicket
        ticket = SupportTicket.objects.create(
            customer=self.buyer, subject=subject, message='Please help with this request.',
            category=category, status=status, handled_by=handled_by, response=response,
        )
        created = timezone.now() - timedelta(minutes=created_minutes_ago)
        SupportTicket.objects.filter(pk=ticket.pk).update(
            created_at=created,
            first_response_at=created + timedelta(minutes=first_response_after) if first_response_after is not None else None,
            resolved_at=created + timedelta(minutes=resolved_after) if resolved_after is not None else None,
        )
        return ticket

    def setUp(self):
        super().setUp()
        # Answered in 30 min, resolved in 2 h (within target)
        self.ticket('Late parcel', category='order', status='Resolved', created_minutes_ago=600,
                    first_response_after=30, resolved_after=120, handled_by=self.manager, response='Sent.')
        # Answered in 90 min, resolved after 2 days (outside target)
        self.ticket('Broken kettle', category='product', status='Closed', created_minutes_ago=4000,
                    first_response_after=90, resolved_after=2880, handled_by=self.manager, response='Replaced.')
        # Answered after 26 h, still in progress
        self.ticket('Cannot log in', category='account', status='In Progress', created_minutes_ago=2000,
                    first_response_after=1560, handled_by=self.head, response='Checking.')
        # No reply yet
        self.ticket('Where is my order', category='order', created_minutes_ago=30)
        # Outside a 7-day period
        self.ticket('Old question', created_minutes_ago=60 * 24 * 20)

    def stats(self, user=None, days=30):
        self.client.force_authenticate(user or self.manager)
        return self.client.get(f'/api/support-tickets/stats/?days={days}')

    def test_support_kpis(self):
        response = self.stats()
        data = response.data

        self.assertEqual(response.status_code, 200)
        self.assertEqual(data['created'], 5)
        self.assertEqual(data['answered'], 3)
        self.assertEqual(data['resolved'], 2)
        self.assertEqual(data['average_first_response_minutes'], 560.0)   # (30 + 90 + 1560) / 3
        self.assertEqual(data['median_first_response_minutes'], 90.0)
        self.assertEqual(data['average_resolution_minutes'], 1500.0)      # (120 + 2880) / 2
        self.assertEqual(data['first_response_within_target_percent'], 66.7)
        self.assertEqual(data['resolved_within_target_percent'], 50.0)
        self.assertEqual(data['resolution_rate_percent'], 40.0)
        self.assertEqual(data['active_now'], 3)
        self.assertEqual(data['unanswered_now'], 2)

    def test_breakdown_by_category_staff_and_day(self):
        data = self.stats().data
        order = next(row for row in data['by_category'] if row['category'] == 'order')
        self.assertEqual((order['created'], order['active'], order['resolved']), (2, 1, 1))
        self.assertEqual(order['average_first_response_minutes'], 30.0)
        self.assertEqual(data['by_category'][0]['category'], 'order')  # most tickets first
        manager_row = next(row for row in data['by_staff'] if row['handled'] == 2)
        self.assertEqual(manager_row['resolved'], 2)
        self.assertEqual(manager_row['average_first_response_minutes'], 60.0)
        self.assertEqual(len(data['daily']), 14)
        self.assertEqual(sum(day['created'] for day in data['daily']), 4)
        self.assertTrue(all('@' not in row['name'] for row in data['by_staff']))

    def test_period_filter_and_validation(self):
        self.assertEqual(self.stats(days=7).data['created'], 4)
        self.assertEqual(len(self.stats(days=7).data['daily']), 7)
        self.assertEqual(self.stats(days=90).data['created'], 5)
        self.assertEqual(self.stats(days=10).status_code, 400)
        self.assertEqual(self.stats(days='abc').status_code, 400)

    def test_only_support_staff_can_view_statistics(self):
        for user in (self.buyer, self.warehouse, self.accountant):
            self.assertEqual(self.stats(user).status_code, 403)
        for user in (self.manager, self.head, self.security, self.admin):
            self.assertEqual(self.stats(user).status_code, 200)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get('/api/support-tickets/stats/').status_code, 401)
