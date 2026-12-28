from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Avg, Count, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from auctions.forms import CategoryForm
from auctions.models import AuctionListing, AuctionResult, Bid, Category, Report, Watchlist
from auctions.services import close_expired_auctions
from core.models import ContactMessage, NewsletterSubscriber
from notifications.models import Notification


@login_required
def overview(request):
    close_expired_auctions()
    user = request.user
    my_bids = user.bids.select_related("listing").order_by("-created_at")
    active_bid_listings = (AuctionListing.objects.filter(bids__bidder=user, status="active",
                           end_at__gt=timezone.now()).distinct())
    leading = 0
    for listing in active_bid_listings:
        top = listing.bids.order_by("-amount").first()
        if top and top.bidder_id == user.pk:
            leading += 1
    context = {
        "active_bids": active_bid_listings.count(), "leading": leading,
        "won_count": AuctionResult.objects.filter(winner=user).count(),
        "watch_count": user.watchlist.count(),
        "recent_bids": my_bids[:6],
        "notifications": user.notifications.all()[:6],
        "selling_count": user.listings.filter(status="active").count(),
    }
    return render(request, "dashboard/overview.html", context)


@login_required
def my_bids(request):
    bids = (request.user.bids.select_related("listing", "listing__category")
            .prefetch_related("listing__images").order_by("-created_at"))
    seen, rows = set(), []
    for bid in bids:
        if bid.listing_id in seen:
            continue
        seen.add(bid.listing_id)
        top = bid.listing.bids.order_by("-amount").first()
        rows.append({"bid": bid, "listing": bid.listing,
                     "leading": bool(top and top.bidder_id == request.user.pk)})
    return render(request, "dashboard/my_bids.html", {"rows": rows})


@login_required
def bid_history(request):
    bids = request.user.bids.select_related("listing").order_by("-created_at")
    return render(request, "dashboard/bid_history.html", {"bids": bids})


@login_required
def watchlist(request):
    entries = (Watchlist.objects.filter(user=request.user)
               .select_related("listing", "listing__seller", "listing__category")
               .prefetch_related("listing__images", "listing__bids"))
    return render(request, "dashboard/watchlist.html", {"entries": entries})


@login_required
def won_auctions(request):
    results = (AuctionResult.objects.filter(winner=request.user)
               .select_related("listing", "listing__seller").prefetch_related("listing__images"))
    return render(request, "dashboard/won.html", {"results": results})


@login_required
def notifications_page(request):
    notes = request.user.notifications.all()
    if request.method == "POST":
        notes.filter(is_read=False).update(is_read=True)
        messages.success(request, "All notifications marked as read.")
        return redirect("notifications")
    return render(request, "dashboard/notifications.html", {"notifications": notes[:50]})


@login_required
def seller_overview(request):
    listings = request.user.listings.all()
    context = {
        "active": listings.filter(status="active", end_at__gt=timezone.now()).count(),
        "ended": listings.filter(status="ended").count(),
        "total_bids": Bid.objects.filter(listing__seller=request.user).count(),
        "revenue": AuctionResult.objects.filter(listing__seller=request.user, winner__isnull=False)
                   .aggregate(s=Sum("final_price"))["s"] or 0,
        "recent": listings.select_related("category").prefetch_related("images", "bids")[:6],
        "avg_rating": request.user.seller_reviews.aggregate(a=Avg("rating"))["a"],
    }
    return render(request, "dashboard/seller_overview.html", context)


@login_required
def my_listings(request):
    close_expired_auctions()
    listings = (request.user.listings.select_related("category")
                .prefetch_related("images", "bids").order_by("-created_at"))
    return render(request, "dashboard/my_listings.html", {"listings": listings})


@login_required
def seller_performance(request):
    listings = (request.user.listings.annotate(bid_total=Count("bids"))
                .order_by("-bid_total", "-views"))
    chart = [{"title": l.title[:28], "bids": l.bid_total, "views": l.views,
              "price": float(l.current_price)} for l in listings[:8]]
    context = {"listings": listings, "chart": chart,
               "revenue": AuctionResult.objects.filter(listing__seller=request.user, winner__isnull=False)
                          .aggregate(s=Sum("final_price"))["s"] or 0}
    return render(request, "dashboard/performance.html", context)


# ---- Custom admin (staff only) ----
@staff_member_required
def admin_dashboard(request):
    context = {
        "users": User.objects.count(),
        "active_auctions": AuctionListing.objects.filter(status="active").count(),
        "pending": AuctionListing.objects.filter(status="pending").count(),
        "bids": Bid.objects.count(),
        "revenue": AuctionResult.objects.filter(winner__isnull=False).aggregate(s=Sum("final_price"))["s"] or 0,
        "open_reports": Report.objects.filter(status="open").count(),
        "recent_bids": Bid.objects.select_related("bidder", "listing")[:8],
        "recent_listings": AuctionListing.objects.select_related("seller", "category")[:8],
        "messages_count": ContactMessage.objects.filter(is_read=False).count(),
        "subscribers": NewsletterSubscriber.objects.count(),
    }
    return render(request, "dashboard/admin_dashboard.html", context)


@staff_member_required
def admin_users(request):
    users = User.objects.select_related("profile").annotate(
        listing_count=Count("listings", distinct=True), bid_count=Count("bids", distinct=True)
    ).order_by("-date_joined")
    return render(request, "dashboard/admin_users.html", {"users": users})


@staff_member_required
@require_POST
def admin_toggle_suspend(request, user_id):
    user = get_object_or_404(User, pk=user_id)
    if user.is_staff:
        messages.error(request, "Staff accounts cannot be suspended here.")
    else:
        user.profile.is_suspended = not user.profile.is_suspended
        user.profile.save(update_fields=["is_suspended"])
        state = "suspended" if user.profile.is_suspended else "reinstated"
        Notification.objects.create(user=user, title=f"Account {state}",
                                    message=f"Your AUCTRA account has been {state} by an administrator.")
        messages.success(request, f"{user.username} {state}.")
    return redirect("admin_users")


@staff_member_required
def admin_auctions(request):
    listings = AuctionListing.objects.select_related("seller", "category").prefetch_related("bids")
    status = request.GET.get("status", "")
    if status:
        listings = listings.filter(status=status)
    return render(request, "dashboard/admin_auctions.html",
                  {"listings": listings.order_by("-created_at")[:100], "status": status})


@staff_member_required
@require_POST
def admin_auction_action(request, listing_id, action):
    listing = get_object_or_404(AuctionListing, pk=listing_id)
    if action == "approve":
        listing.status = AuctionListing.Status.ACTIVE
        messages.success(request, "Listing approved and active.")
    elif action == "reject":
        listing.status = AuctionListing.Status.REJECTED
        messages.success(request, "Listing rejected.")
    elif action == "feature":
        listing.is_featured = not listing.is_featured
        messages.success(request, "Featured flag updated.")
    elif action == "cancel":
        listing.status = AuctionListing.Status.CANCELLED
        messages.success(request, "Listing cancelled.")
    else:
        messages.error(request, "Unknown action.")
        return redirect("admin_auctions")
    listing.save()
    return redirect("admin_auctions")


@staff_member_required
def admin_categories(request):
    form = CategoryForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Category created.")
        return redirect("admin_categories")
    categories = Category.objects.annotate(listing_count=Count("listings"))
    return render(request, "dashboard/admin_categories.html", {"form": form, "categories": categories})


@staff_member_required
def admin_category_edit(request, category_id):
    category = get_object_or_404(Category, pk=category_id)
    form = CategoryForm(request.POST or None, instance=category)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Category updated.")
        return redirect("admin_categories")
    return render(request, "dashboard/admin_category_edit.html", {"form": form, "category": category})


@staff_member_required
@require_POST
def admin_category_delete(request, category_id):
    category = get_object_or_404(Category, pk=category_id)
    if category.listings.exists():
        messages.error(request, "Categories with listings cannot be deleted. Deactivate it instead.")
    else:
        category.delete()
        messages.success(request, "Category deleted.")
    return redirect("admin_categories")


@staff_member_required
def admin_bids(request):
    bids = Bid.objects.select_related("bidder", "listing").order_by("-created_at")[:100]
    return render(request, "dashboard/admin_bids.html", {"bids": bids})


@staff_member_required
def admin_reports(request):
    if request.method == "POST":
        report = get_object_or_404(Report, pk=request.POST.get("report_id"))
        report.status = request.POST.get("status", Report.Status.REVIEWED)
        report.save(update_fields=["status", "updated_at"])
        messages.success(request, "Report updated.")
        return redirect("admin_reports")
    by_category = (AuctionListing.objects.values("category__name")
                   .annotate(total=Count("id"), bids=Count("bids")).order_by("-total"))
    context = {
        "reports": Report.objects.select_related("reporter", "listing")[:50],
        "by_category": by_category,
        "revenue": AuctionResult.objects.filter(winner__isnull=False).aggregate(s=Sum("final_price"))["s"] or 0,
        "sold": AuctionResult.objects.filter(winner__isnull=False).count(),
        "unsold": AuctionResult.objects.filter(winner__isnull=True).count(),
        "messages": ContactMessage.objects.all()[:20],
    }
    return render(request, "dashboard/admin_reports.html", context)
