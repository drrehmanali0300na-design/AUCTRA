from django.contrib import admin

from .models import (AuctionImage, AuctionListing, AuctionResult, Bid, Category,
                     Report, SellerReview, Watchlist)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "slug", "is_active"]
    prepopulated_fields = {"slug": ("name",)}


class AuctionImageInline(admin.TabularInline):
    model = AuctionImage
    extra = 1


@admin.register(AuctionListing)
class AuctionListingAdmin(admin.ModelAdmin):
    list_display = ["title", "seller", "category", "status", "current_price", "end_at", "is_featured"]
    list_filter = ["status", "category", "is_featured"]
    search_fields = ["title", "description", "seller__username"]
    inlines = [AuctionImageInline]


@admin.register(Bid)
class BidAdmin(admin.ModelAdmin):
    list_display = ["listing", "bidder", "amount", "created_at"]
    list_filter = ["created_at"]


@admin.register(Watchlist)
class WatchlistAdmin(admin.ModelAdmin):
    list_display = ["user", "listing", "created_at"]


@admin.register(AuctionResult)
class AuctionResultAdmin(admin.ModelAdmin):
    list_display = ["listing", "winner", "final_price", "reserve_met", "closed_at"]


@admin.register(SellerReview)
class SellerReviewAdmin(admin.ModelAdmin):
    list_display = ["seller", "reviewer", "rating", "created_at"]


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ["listing", "reporter", "reason", "status", "created_at"]
    list_filter = ["status"]
