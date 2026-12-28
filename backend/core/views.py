from django.contrib import messages
from django.contrib.auth.models import User
from django.db.models import Avg, Count, Sum
from django.shortcuts import redirect, render
from django.utils import timezone

from auctions.models import AuctionListing, Bid, Category, SellerReview
from auctions.services import close_expired_auctions

from .forms import ContactForm, NewsletterForm
from .models import NewsletterSubscriber


def _annotated(qs):
    return qs.select_related("seller", "seller__profile", "category").prefetch_related("images", "bids")


def home(request):
    close_expired_auctions()
    now = timezone.now()
    live = _annotated(AuctionListing.objects.filter(
        status=AuctionListing.Status.ACTIVE, start_at__lte=now, end_at__gt=now))
    featured = live.filter(is_featured=True)[:8] or live.order_by("-views")[:8]
    ending_soon = live.order_by("end_at")[:8]
    live_latest = live.order_by("-created_at")[:8]
    categories = Category.objects.filter(is_active=True).annotate(
        listing_count=Count("listings", filter=None)).order_by("-listing_count", "name")[:8]
    featured_sellers = (User.objects.filter(listings__status=AuctionListing.Status.ACTIVE)
                        .annotate(listing_count=Count("listings", distinct=True),
                                  avg_rating=Avg("seller_reviews__rating"))
                        .order_by("-listing_count")[:4])
    testimonials = SellerReview.objects.select_related("reviewer", "seller").order_by("-created_at")[:3]
    stats = {
        "live_auctions": live.count(),
        "total_bids": Bid.objects.count(),
        "members": User.objects.count(),
        "total_value": Bid.objects.aggregate(s=Sum("amount"))["s"] or 0,
    }
    if request.method == "POST" and "newsletter_email" in request.POST:
        form = NewsletterForm({"email": request.POST.get("newsletter_email")})
        if form.is_valid():
            NewsletterSubscriber.objects.get_or_create(email=form.cleaned_data["email"])
            messages.success(request, "Thanks for subscribing to AUCTRA updates.")
        else:
            messages.error(request, "Please enter a valid email for the newsletter.")
        return redirect("home")
    watched_ids = set()
    if request.user.is_authenticated:
        watched_ids = set(request.user.watchlist.values_list("listing_id", flat=True))
    return render(request, "core/home.html", {
        "featured": featured, "ending_soon": ending_soon, "live_latest": live_latest,
        "categories": categories, "featured_sellers": featured_sellers,
        "testimonials": testimonials, "stats": stats, "watched_ids": watched_ids,
    })


def about(request):
    stats = {"members": User.objects.count(), "auctions": AuctionListing.objects.count(),
             "bids": Bid.objects.count(), "categories": Category.objects.count()}
    return render(request, "core/about.html", {"stats": stats})


def how_it_works(request):
    return render(request, "core/how_it_works.html")


def contact(request):
    form = ContactForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Your message has been sent. We usually reply within one business day.")
        return redirect("contact")
    return render(request, "core/contact.html", {"form": form})


def faq(request):
    return render(request, "core/faq.html")


def privacy(request):
    return render(request, "core/privacy.html")


def terms(request):
    return render(request, "core/terms.html")
