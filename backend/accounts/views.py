from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib.auth.models import User

from auctions.models import AuctionListing, SellerReview

from .forms import ProfileForm, RegisterForm


def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, f"Welcome to AUCTRA, {user.username}. Your account is ready.")
        return redirect("dashboard")
    return render(request, "registration/register.html", {"form": form})


@login_required
def profile_settings(request):
    profile = request.user.profile
    form = ProfileForm(request.POST or None, request.FILES or None, instance=profile, user=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Your profile has been updated.")
        return redirect("settings")
    return render(request, "dashboard/settings.html", {"form": form, "profile": profile})


def seller_public_profile(request, username):
    seller = get_object_or_404(User.objects.select_related("profile"), username=username)
    listings = (AuctionListing.objects.filter(seller=seller, status=AuctionListing.Status.ACTIVE)
                .select_related("category").prefetch_related("images", "bids").order_by("-created_at"))
    reviews = SellerReview.objects.filter(seller=seller).select_related("reviewer")[:10]
    from django.db.models import Avg
    avg = reviews.aggregate(a=Avg("rating"))["a"]
    return render(request, "accounts/seller_profile.html",
                  {"seller": seller, "listings": listings, "reviews": reviews, "avg_rating": avg})
