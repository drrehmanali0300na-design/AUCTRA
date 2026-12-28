from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import AuctionForm, ReportForm, ReviewForm, validate_image_file
from .models import AuctionImage, AuctionListing, Category, Watchlist
from .services import BidError, close_auction, close_expired_auctions, place_bid


def _base_qs():
    return (AuctionListing.objects.select_related("seller", "seller__profile", "category")
            .prefetch_related("images", "bids"))


def auction_list(request):
    close_expired_auctions()
    now = timezone.now()
    qs = _base_qs().exclude(status__in=[AuctionListing.Status.DRAFT, AuctionListing.Status.REJECTED,
                                        AuctionListing.Status.PENDING])
    q = request.GET.get("q", "").strip()
    category = request.GET.get("category", "").strip()
    status = request.GET.get("status", "active").strip()
    sort = request.GET.get("sort", "ending").strip()
    min_price, max_price = request.GET.get("min_price", ""), request.GET.get("max_price", "")
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(description__icontains=q) | Q(seller__username__icontains=q))
    if category:
        qs = qs.filter(category__slug=category)
    if status == "active":
        qs = qs.filter(status=AuctionListing.Status.ACTIVE, start_at__lte=now, end_at__gt=now)
    elif status == "upcoming":
        qs = qs.filter(status=AuctionListing.Status.ACTIVE, start_at__gt=now)
    elif status == "completed":
        qs = qs.filter(status=AuctionListing.Status.ENDED)
    elif status == "featured":
        qs = qs.filter(status=AuctionListing.Status.ACTIVE, is_featured=True, end_at__gt=now)
    for value, lookup in [(min_price, "current_price__gte"), (max_price, "current_price__lte")]:
        if value:
            try:
                qs = qs.filter(**{lookup: Decimal(value)})
            except InvalidOperation:
                messages.error(request, "Price filters must be numbers.")
    qs = qs.annotate(bid_total=Count("bids"))
    sort_map = {"newest": "-created_at", "highest": "-current_price",
                "lowest": "current_price", "ending": "end_at", "popular": "-bid_total"}
    qs = qs.order_by(sort_map.get(sort, "end_at"))
    page = Paginator(qs, 12).get_page(request.GET.get("page"))
    watched_ids = set(request.user.watchlist.values_list("listing_id", flat=True)) if request.user.is_authenticated else set()
    return render(request, "auctions/list.html", {
        "page": page, "categories": Category.objects.filter(is_active=True),
        "q": q, "category": category, "status": status, "sort": sort,
        "min_price": min_price, "max_price": max_price, "watched_ids": watched_ids,
        "result_count": page.paginator.count,
    })


def category_list(request):
    categories = (Category.objects.filter(is_active=True)
                  .annotate(listing_count=Count("listings",
                            filter=Q(listings__status=AuctionListing.Status.ACTIVE,
                                     listings__end_at__gt=timezone.now()))))
    return render(request, "auctions/categories.html", {"categories": categories})


def auction_detail(request, slug):
    listing = get_object_or_404(_base_qs(), slug=slug)
    if listing.status == AuctionListing.Status.ACTIVE and timezone.now() >= listing.end_at:
        close_auction(listing)
        listing.refresh_from_db()
    AuctionListing.objects.filter(pk=listing.pk).update(views=listing.views + 1)
    bids = listing.bids.select_related("bidder").order_by("-amount", "-created_at")[:30]
    related = (_base_qs().filter(category=listing.category, status=AuctionListing.Status.ACTIVE,
                                 end_at__gt=timezone.now()).exclude(pk=listing.pk)[:4])
    is_watching = (request.user.is_authenticated and
                   Watchlist.objects.filter(user=request.user, listing=listing).exists())
    result = getattr(listing, "result", None)
    return render(request, "auctions/detail.html", {
        "listing": listing, "bids": bids, "related": related,
        "is_watching": is_watching, "result": result,
        "report_form": ReportForm(), "review_form": ReviewForm(),
    })


@login_required
@require_POST
def place_bid_view(request, slug):
    listing = get_object_or_404(AuctionListing, slug=slug)
    try:
        bid = place_bid(request.user, listing.pk, request.POST.get("amount", ""))
        messages.success(request, f"Bid placed: Rs {bid.amount:,.0f}. You are currently the highest bidder.")
    except BidError as exc:
        messages.error(request, str(exc))
    return redirect("auction_detail", slug=slug)


@login_required
@require_POST
def toggle_watchlist(request, slug):
    listing = get_object_or_404(AuctionListing, slug=slug)
    entry, created = Watchlist.objects.get_or_create(user=request.user, listing=listing)
    if not created:
        entry.delete()
        messages.info(request, "Removed from your watchlist.")
        watching = False
    else:
        messages.success(request, "Added to your watchlist.")
        watching = True
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return JsonResponse({"watching": watching})
    return redirect(request.POST.get("next") or listing.get_absolute_url())


@login_required
@require_POST
def report_listing(request, slug):
    listing = get_object_or_404(AuctionListing, slug=slug)
    form = ReportForm(request.POST)
    if form.is_valid():
        report = form.save(commit=False)
        report.reporter, report.listing = request.user, listing
        report.save()
        messages.success(request, "Thanks. Our moderation team will review this listing.")
    else:
        messages.error(request, "Please give a reason for the report.")
    return redirect("auction_detail", slug=slug)


@login_required
@require_POST
def review_seller(request, slug):
    listing = get_object_or_404(AuctionListing, slug=slug)
    if listing.seller_id == request.user.pk:
        messages.error(request, "You cannot review yourself.")
        return redirect("auction_detail", slug=slug)
    form = ReviewForm(request.POST)
    if form.is_valid():
        review = form.save(commit=False)
        review.seller, review.reviewer, review.listing = listing.seller, request.user, listing
        review.save()
        messages.success(request, "Review published. Thank you.")
    else:
        messages.error(request, "Please choose a rating between 1 and 5.")
    return redirect("auction_detail", slug=slug)


def _save_images(listing, request):
    main = request.FILES.get("image")
    order = listing.images.count()
    if main:
        AuctionImage.objects.create(listing=listing, image=main, alt_text=listing.title, sort_order=0)
        order += 1
    for f in request.FILES.getlist("extra_images"):
        try:
            validate_image_file(f)
        except Exception:
            continue
        AuctionImage.objects.create(listing=listing, image=f, alt_text=listing.title, sort_order=order)
        order += 1


@login_required
def create_auction(request):
    if not request.user.profile.can_sell:
        messages.error(request, "Your account role does not allow selling. Change it in Account Settings.")
        return redirect("settings")
    form = AuctionForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        listing = form.save(commit=False)
        listing.seller = request.user
        listing.current_price = listing.starting_price
        listing.status = AuctionListing.Status.ACTIVE
        listing.save()
        _save_images(listing, request)
        messages.success(request, "Your auction is live on AUCTRA.")
        return redirect("auction_detail", slug=listing.slug)
    return render(request, "dashboard/create_auction.html", {"form": form, "editing": False})


@login_required
def edit_auction(request, slug):
    listing = get_object_or_404(AuctionListing, slug=slug, seller=request.user)
    if listing.bids.exists() and listing.is_live:
        messages.error(request, "Listings with live bids cannot be edited. You may cancel from My Listings if eligible.")
        return redirect("my_listings")
    form = AuctionForm(request.POST or None, request.FILES or None, instance=listing)
    if request.method == "POST" and form.is_valid():
        form.save()
        _save_images(listing, request)
        messages.success(request, "Listing updated.")
        return redirect("my_listings")
    return render(request, "dashboard/create_auction.html", {"form": form, "editing": True, "listing": listing})


@login_required
@require_POST
def cancel_auction(request, slug):
    listing = get_object_or_404(AuctionListing, slug=slug, seller=request.user)
    if listing.bids.exists():
        messages.error(request, "You cannot cancel an auction that already has bids.")
    elif listing.status != AuctionListing.Status.ACTIVE:
        messages.error(request, "Only active auctions can be cancelled.")
    else:
        listing.status = AuctionListing.Status.CANCELLED
        listing.save(update_fields=["status", "updated_at"])
        messages.success(request, "Auction cancelled.")
    return redirect("my_listings")
