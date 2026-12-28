from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify


class Category(models.Model):
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=40, blank=True, help_text="Short symbol shown on cards")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "categories"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class AuctionListing(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PENDING = "pending", "Pending approval"
        ACTIVE = "active", "Active"
        ENDED = "ended", "Ended"
        CANCELLED = "cancelled", "Cancelled"
        REJECTED = "rejected", "Rejected"

    class Condition(models.TextChoices):
        NEW = "new", "New"
        LIKE_NEW = "like_new", "Like new"
        USED = "used", "Used"
        REFURBISHED = "refurbished", "Refurbished"

    seller = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="listings")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="listings")
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, blank=True)
    description = models.TextField()
    specifications = models.TextField(blank=True, help_text="One specification per line, e.g. Brand: Rolex")
    condition = models.CharField(max_length=20, choices=Condition.choices, default=Condition.USED)
    location = models.CharField(max_length=120, blank=True)
    starting_price = models.DecimalField(max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    current_price = models.DecimalField(max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal("0"))])
    min_increment = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("10.00"),
                                        validators=[MinValueValidator(Decimal("0.01"))])
    reserve_price = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    start_at = models.DateTimeField(default=timezone.now)
    end_at = models.DateTimeField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    is_featured = models.BooleanField(default=False)
    views = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "end_at"]),
            models.Index(fields=["category", "status"]),
            models.Index(fields=["seller", "status"]),
            models.Index(fields=["-current_price"]),
        ]
        constraints = [
            models.CheckConstraint(condition=models.Q(end_at__gt=models.F("start_at")), name="auction_end_after_start"),
            models.CheckConstraint(condition=models.Q(current_price__gte=0), name="auction_current_price_nonnegative"),
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)[:200] or "auction"
            slug, n = base, 2
            while AuctionListing.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{n}"; n += 1
            self.slug = slug
        if self.pk is None and not self.current_price:
            self.current_price = self.starting_price
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("auction_detail", kwargs={"slug": self.slug})

    @property
    def is_live(self):
        now = timezone.now()
        return self.status == self.Status.ACTIVE and self.start_at <= now < self.end_at

    @property
    def is_upcoming(self):
        return self.status == self.Status.ACTIVE and timezone.now() < self.start_at

    @property
    def is_closed(self):
        return self.status in {self.Status.ENDED, self.Status.CANCELLED, self.Status.REJECTED} or timezone.now() >= self.end_at

    @property
    def status_label(self):
        if self.is_live:
            return "Live"
        if self.is_upcoming:
            return "Upcoming"
        return self.get_status_display()

    @property
    def bid_count(self):
        return self.bids.count()

    @property
    def highest_bid(self):
        return self.bids.order_by("-amount", "-created_at").first()

    @property
    def minimum_next_bid(self):
        if self.bids.exists():
            return self.current_price + self.min_increment
        return max(self.starting_price, self.current_price)

    @property
    def primary_image(self):
        img = self.images.order_by("sort_order", "id").first()
        return img.image.url if img and img.image else ""

    @property
    def spec_list(self):
        return [line.strip() for line in self.specifications.splitlines() if line.strip()]


class AuctionImage(models.Model):
    listing = models.ForeignKey(AuctionListing, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="auctions/%Y/%m/")
    alt_text = models.CharField(max_length=200, blank=True)
    sort_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "id"]


class Bid(models.Model):
    listing = models.ForeignKey(AuctionListing, on_delete=models.CASCADE, related_name="bids")
    bidder = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="bids")
    amount = models.DecimalField(max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["listing", "-amount"]), models.Index(fields=["bidder", "-created_at"])]

    def __str__(self):
        return f"{self.bidder.username} bid {self.amount} on {self.listing.title}"


class Watchlist(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="watchlist")
    listing = models.ForeignKey(AuctionListing, on_delete=models.CASCADE, related_name="watchers")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["user", "listing"], name="unique_watchlist_entry")]


class AuctionResult(models.Model):
    listing = models.OneToOneField(AuctionListing, on_delete=models.CASCADE, related_name="result")
    winner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                               related_name="won_auctions")
    winning_bid = models.OneToOneField(Bid, on_delete=models.SET_NULL, null=True, blank=True, related_name="result")
    final_price = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    reserve_met = models.BooleanField(default=True)
    closed_at = models.DateTimeField(default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Result for {self.listing.title}"


class SellerReview(models.Model):
    seller = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="seller_reviews")
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews_given")
    listing = models.ForeignKey(AuctionListing, on_delete=models.SET_NULL, null=True, blank=True)
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(condition=~models.Q(seller=models.F("reviewer")), name="no_self_review"),
        ]


class Report(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        REVIEWED = "reviewed", "Reviewed"
        DISMISSED = "dismissed", "Dismissed"

    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reports")
    listing = models.ForeignKey(AuctionListing, on_delete=models.CASCADE, related_name="reports")
    reason = models.CharField(max_length=200)
    details = models.TextField(blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
