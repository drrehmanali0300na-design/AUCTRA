"""Bidding engine and auction closing. All validation happens server-side."""
from decimal import Decimal, InvalidOperation

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction
from django.utils import timezone

from notifications.models import Notification

from .models import AuctionListing, AuctionResult, Bid


class BidError(Exception):
    pass


def _broadcast(listing_id, payload):
    layer = get_channel_layer()
    if layer is None:
        return
    try:
        async_to_sync(layer.group_send)(f"auction_{listing_id}", {"type": "bid.update", "payload": payload})
    except Exception:
        pass  # realtime is best-effort; the DB is the source of truth


def close_auction(listing):
    """Close an expired auction, calculate winner, notify. Idempotent."""
    with transaction.atomic():
        listing = AuctionListing.objects.select_for_update().get(pk=listing.pk)
        if listing.status != AuctionListing.Status.ACTIVE:
            return getattr(listing, "result", None)
        if timezone.now() < listing.end_at:
            return None
        top = listing.bids.select_related("bidder").order_by("-amount", "created_at").first()
        reserve_met = True
        if top and listing.reserve_price and top.amount < listing.reserve_price:
            reserve_met = False
        winner = top.bidder if (top and reserve_met) else None
        listing.status = AuctionListing.Status.ENDED
        listing.save(update_fields=["status", "updated_at"])
        result, _ = AuctionResult.objects.get_or_create(
            listing=listing,
            defaults={
                "winner": winner,
                "winning_bid": top if winner else None,
                "final_price": top.amount if top else None,
                "reserve_met": reserve_met,
                "closed_at": timezone.now(),
            },
        )
        url = listing.get_absolute_url()
        if winner:
            Notification.objects.create(
                user=winner, kind=Notification.Kind.WON, url=url,
                title="You won an auction",
                message=f"You won '{listing.title}' for Rs {top.amount:,.0f}.")
            Notification.objects.create(
                user=listing.seller, kind=Notification.Kind.SOLD, url=url,
                title="Your auction sold",
                message=f"'{listing.title}' sold to {winner.username} for Rs {top.amount:,.0f}.")
        else:
            msg = ("Reserve price was not met." if top else "No bids were placed.")
            Notification.objects.create(
                user=listing.seller, kind=Notification.Kind.SYSTEM, url=url,
                title="Auction ended without a sale",
                message=f"'{listing.title}' ended. {msg}")
        _broadcast(listing.pk, {"event": "closed", "listing_id": listing.pk,
                                "winner": winner.username if winner else None})
        return result


def close_expired_auctions():
    ids = list(AuctionListing.objects.filter(
        status=AuctionListing.Status.ACTIVE, end_at__lte=timezone.now()).values_list("pk", flat=True))
    for pk in ids:
        close_auction(AuctionListing(pk=pk))
    return len(ids)


def place_bid(user, listing_id, amount):
    """Validate and record a bid with row locking. Returns the Bid."""
    try:
        amount = Decimal(str(amount)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        raise BidError("Please enter a valid bid amount.")
    if not user.is_authenticated:
        raise BidError("You must log in to place a bid.")
    profile = getattr(user, "profile", None)
    if profile and not profile.can_bid:
        raise BidError("Your account is not permitted to bid.")
    # Simple rate limit: max 60 bid attempts per user per minute.
    from django.core.cache import cache
    key = f"bid-rate:{user.pk}"
    attempts = cache.get(key, 0)
    if attempts >= 60:
        raise BidError("Too many bid attempts. Please wait a minute and try again.")
    cache.set(key, attempts + 1, timeout=60)

    with transaction.atomic():
        listing = (AuctionListing.objects.select_for_update()
                   .select_related("seller").get(pk=listing_id))
        now = timezone.now()
        if listing.seller_id == user.pk:
            raise BidError("You cannot bid on your own listing.")
        if listing.status != AuctionListing.Status.ACTIVE:
            raise BidError("This auction is not active.")
        if now < listing.start_at:
            raise BidError("This auction has not started yet.")
        if now >= listing.end_at:
            # Close it properly, then reject.
            transaction.on_commit(lambda: close_auction(listing))
            raise BidError("This auction has already closed.")
        minimum = listing.minimum_next_bid
        if amount < minimum:
            raise BidError(f"Your bid must be at least Rs {minimum:,.0f}.")
        previous_top = listing.bids.select_related("bidder").order_by("-amount", "created_at").first()
        bid = Bid.objects.create(listing=listing, bidder=user, amount=amount)
        listing.current_price = amount
        listing.save(update_fields=["current_price", "updated_at"])
        url = listing.get_absolute_url()
        if previous_top and previous_top.bidder_id != user.pk:
            Notification.objects.create(
                user=previous_top.bidder, kind=Notification.Kind.OUTBID, url=url,
                title="You have been outbid",
                message=f"{user.username} bid Rs {amount:,.0f} on '{listing.title}'.")
        Notification.objects.create(
            user=listing.seller, kind=Notification.Kind.BID, url=url,
            title="New bid on your auction",
            message=f"{user.username} bid Rs {amount:,.0f} on '{listing.title}'.")
        payload = {
            "event": "bid", "listing_id": listing.pk,
            "current_price": str(amount), "bidder": user.username,
            "bid_count": listing.bids.count(),
            "minimum_next_bid": str(amount + listing.min_increment),
        }
        transaction.on_commit(lambda: _broadcast(listing.pk, payload))
        return bid
