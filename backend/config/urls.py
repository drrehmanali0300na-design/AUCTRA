from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from accounts import views as account_views
from auctions import views as auction_views
from auctions.api import AuctionViewSet, CategoryViewSet
from core import views as core_views
from dashboard import views as dash

router = DefaultRouter()
router.register("auctions", AuctionViewSet, basename="api-auction")
router.register("categories", CategoryViewSet, basename="api-category")

urlpatterns = [
    path("django-admin/", admin.site.urls),
    # Public
    path("", core_views.home, name="home"),
    path("about/", core_views.about, name="about"),
    path("how-it-works/", core_views.how_it_works, name="how_it_works"),
    path("contact/", core_views.contact, name="contact"),
    path("faq/", core_views.faq, name="faq"),
    path("privacy/", core_views.privacy, name="privacy"),
    path("terms/", core_views.terms, name="terms"),
    # Auctions
    path("auctions/", auction_views.auction_list, name="auction_list"),
    path("categories/", auction_views.category_list, name="category_list"),
    path("auctions/<slug:slug>/", auction_views.auction_detail, name="auction_detail"),
    path("auctions/<slug:slug>/bid/", auction_views.place_bid_view, name="place_bid"),
    path("auctions/<slug:slug>/watch/", auction_views.toggle_watchlist, name="toggle_watchlist"),
    path("auctions/<slug:slug>/report/", auction_views.report_listing, name="report_listing"),
    path("auctions/<slug:slug>/review/", auction_views.review_seller, name="review_seller"),
    path("sellers/<str:username>/", account_views.seller_public_profile, name="seller_profile"),
    # Auth
    path("register/", account_views.register, name="register"),
    path("login/", auth_views.LoginView.as_view(template_name="registration/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("password-reset/", auth_views.PasswordResetView.as_view(
        template_name="registration/password_reset.html",
        email_template_name="registration/password_reset_email.html"), name="password_reset"),
    path("password-reset/done/", auth_views.PasswordResetDoneView.as_view(
        template_name="registration/password_reset_done.html"), name="password_reset_done"),
    path("reset/<uidb64>/<token>/", auth_views.PasswordResetConfirmView.as_view(
        template_name="registration/password_reset_confirm.html"), name="password_reset_confirm"),
    path("reset/done/", auth_views.PasswordResetCompleteView.as_view(
        template_name="registration/password_reset_complete.html"), name="password_reset_complete"),
    # Buyer dashboard
    path("dashboard/", dash.overview, name="dashboard"),
    path("dashboard/my-bids/", dash.my_bids, name="my_bids"),
    path("dashboard/bid-history/", dash.bid_history, name="bid_history"),
    path("dashboard/watchlist/", dash.watchlist, name="watchlist"),
    path("dashboard/won/", dash.won_auctions, name="won"),
    path("dashboard/notifications/", dash.notifications_page, name="notifications"),
    path("dashboard/profile/", account_views.profile_settings, name="profile"),
    path("dashboard/settings/", account_views.profile_settings, name="settings"),
    # Seller dashboard
    path("seller/", dash.seller_overview, name="seller_overview"),
    path("seller/create/", auction_views.create_auction, name="create_auction"),
    path("seller/listings/", dash.my_listings, name="my_listings"),
    path("seller/listings/<slug:slug>/edit/", auction_views.edit_auction, name="edit_auction"),
    path("seller/listings/<slug:slug>/cancel/", auction_views.cancel_auction, name="cancel_auction"),
    path("seller/performance/", dash.seller_performance, name="seller_performance"),
    # Custom admin
    path("admin-panel/", dash.admin_dashboard, name="admin_dashboard"),
    path("admin-panel/users/", dash.admin_users, name="admin_users"),
    path("admin-panel/users/<int:user_id>/suspend/", dash.admin_toggle_suspend, name="admin_toggle_suspend"),
    path("admin-panel/auctions/", dash.admin_auctions, name="admin_auctions"),
    path("admin-panel/auctions/<int:listing_id>/<str:action>/", dash.admin_auction_action, name="admin_auction_action"),
    path("admin-panel/categories/", dash.admin_categories, name="admin_categories"),
    path("admin-panel/categories/<int:category_id>/edit/", dash.admin_category_edit, name="admin_category_edit"),
    path("admin-panel/categories/<int:category_id>/delete/", dash.admin_category_delete, name="admin_category_delete"),
    path("admin-panel/bids/", dash.admin_bids, name="admin_bids"),
    path("admin-panel/reports/", dash.admin_reports, name="admin_reports"),
    # API
    path("api/", include(router.urls)),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
