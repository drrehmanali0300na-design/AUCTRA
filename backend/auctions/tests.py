from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from notifications.models import Notification

from .models import AuctionListing, AuctionResult, Bid, Category, Watchlist
from .services import BidError, close_auction, place_bid


class AuctraBase(TestCase):
    def setUp(self):
        self.seller = User.objects.create_user("seller1", "s@test.com", "pass12345x")
        self.buyer = User.objects.create_user("buyer1", "b@test.com", "pass12345x")
        self.buyer2 = User.objects.create_user("buyer2", "b2@test.com", "pass12345x")
        self.category = Category.objects.create(name="Watches", icon="⌚")
        now = timezone.now()
        self.listing = AuctionListing.objects.create(
            seller=self.seller, category=self.category, title="Test Watch",
            description="A fine watch", starting_price=Decimal("100"),
            current_price=Decimal("100"), min_increment=Decimal("10"),
            start_at=now - timedelta(hours=1), end_at=now + timedelta(hours=5),
            status=AuctionListing.Status.ACTIVE)


class BiddingRulesTests(AuctraBase):
    def test_first_bid_at_starting_price_accepted(self):
        bid = place_bid(self.buyer, self.listing.pk, "100")
        self.assertEqual(bid.amount, Decimal("100.00"))
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.current_price, Decimal("100.00"))

    def test_bid_below_minimum_rejected(self):
        place_bid(self.buyer, self.listing.pk, "150")
        with self.assertRaises(BidError):
            place_bid(self.buyer2, self.listing.pk, "155")  # needs >= 160
        self.assertEqual(Bid.objects.count(), 1)

    def test_seller_cannot_bid_on_own_listing(self):
        with self.assertRaises(BidError):
            place_bid(self.seller, self.listing.pk, "200")

    def test_anonymous_cannot_bid(self):
        from django.contrib.auth.models import AnonymousUser
        with self.assertRaises(BidError):
            place_bid(AnonymousUser(), self.listing.pk, "200")

    def test_bid_after_close_rejected(self):
        self.listing.end_at = timezone.now() - timedelta(minutes=1)
        self.listing.save()
        with self.assertRaises(BidError):
            place_bid(self.buyer, self.listing.pk, "200")

    def test_bid_before_start_rejected(self):
        self.listing.start_at = timezone.now() + timedelta(hours=1)
        self.listing.end_at = timezone.now() + timedelta(hours=3)
        self.listing.save()
        with self.assertRaises(BidError):
            place_bid(self.buyer, self.listing.pk, "200")

    def test_outbid_notification_sent(self):
        place_bid(self.buyer, self.listing.pk, "150")
        place_bid(self.buyer2, self.listing.pk, "200")
        self.assertTrue(Notification.objects.filter(
            user=self.buyer, kind=Notification.Kind.OUTBID).exists())

    def test_invalid_amount_rejected(self):
        with self.assertRaises(BidError):
            place_bid(self.buyer, self.listing.pk, "not-a-number")


class ClosingTests(AuctraBase):
    def expire(self):
        self.listing.end_at = timezone.now() - timedelta(minutes=1)
        self.listing.save()

    def test_winner_calculated(self):
        place_bid(self.buyer, self.listing.pk, "150")
        place_bid(self.buyer2, self.listing.pk, "200")
        self.expire()
        result = close_auction(self.listing)
        self.assertEqual(result.winner, self.buyer2)
        self.assertEqual(result.final_price, Decimal("200.00"))
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.status, AuctionListing.Status.ENDED)
        self.assertTrue(Notification.objects.filter(user=self.buyer2, kind="won").exists())

    def test_no_bid_auction_closes_without_winner(self):
        self.expire()
        result = close_auction(self.listing)
        self.assertIsNone(result.winner)
        self.assertIsNone(result.final_price)

    def test_reserve_not_met_no_winner(self):
        self.listing.reserve_price = Decimal("500")
        self.listing.save()
        place_bid(self.buyer, self.listing.pk, "150")
        self.expire()
        result = close_auction(self.listing)
        self.assertIsNone(result.winner)
        self.assertFalse(result.reserve_met)

    def test_close_is_idempotent(self):
        place_bid(self.buyer, self.listing.pk, "150")
        self.expire()
        close_auction(self.listing)
        close_auction(self.listing)
        self.assertEqual(AuctionResult.objects.count(), 1)


class PermissionAndPageTests(AuctraBase):
    def test_public_pages_load(self):
        for name in ["home", "about", "auction_list", "category_list", "how_it_works",
                     "contact", "faq", "privacy", "terms", "login", "register", "password_reset"]:
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 200, name)

    def test_detail_page_loads(self):
        response = self.client.get(self.listing.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Test Watch")

    def test_dashboard_requires_login(self):
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 302)

    def test_admin_pages_require_staff(self):
        self.client.force_login(self.buyer)
        response = self.client.get(reverse("admin_dashboard"))
        self.assertIn(response.status_code, (302, 403))

    def test_seller_cannot_edit_others_listing(self):
        self.client.force_login(self.buyer)
        response = self.client.get(reverse("edit_auction", kwargs={"slug": self.listing.slug}))
        self.assertEqual(response.status_code, 404)

    def test_watchlist_toggle(self):
        self.client.force_login(self.buyer)
        self.client.post(reverse("toggle_watchlist", kwargs={"slug": self.listing.slug}))
        self.assertTrue(Watchlist.objects.filter(user=self.buyer, listing=self.listing).exists())
        self.client.post(reverse("toggle_watchlist", kwargs={"slug": self.listing.slug}))
        self.assertFalse(Watchlist.objects.filter(user=self.buyer, listing=self.listing).exists())

    def test_bid_via_post(self):
        self.client.force_login(self.buyer)
        response = self.client.post(reverse("place_bid", kwargs={"slug": self.listing.slug}),
                                    {"amount": "120"})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Bid.objects.filter(bidder=self.buyer, amount=Decimal("120")).exists())

    def test_register_creates_account_and_profile(self):
        response = self.client.post(reverse("register"), {
            "username": "newuser", "email": "new@test.com", "display_name": "New User",
            "role": "both", "location": "Karachi",
            "password1": "Str0ngPass!234", "password2": "Str0ngPass!234"})
        self.assertEqual(response.status_code, 302)
        user = User.objects.get(username="newuser")
        self.assertEqual(user.profile.display_name, "New User")

    def test_contact_form_saves(self):
        from core.models import ContactMessage
        response = self.client.post(reverse("contact"), {
            "name": "Ali", "email": "ali@test.com", "subject": "Hi", "message": "Hello AUCTRA"})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(ContactMessage.objects.filter(email="ali@test.com").exists())

    def test_api_auctions_and_bid(self):
        response = self.client.get("/api/auctions/")
        self.assertEqual(response.status_code, 200)
        self.client.force_login(self.buyer)
        response = self.client.post(f"/api/auctions/{self.listing.slug}/bid/",
                                    {"amount": "130"}, content_type="application/json")
        self.assertEqual(response.status_code, 201)
        response = self.client.post(f"/api/auctions/{self.listing.slug}/bid/",
                                    {"amount": "131"}, content_type="application/json")
        self.assertEqual(response.status_code, 400)
