from django import forms
from django.utils import timezone

from .models import AuctionListing, Category, Report, SellerReview

MAX_IMAGE_BYTES = 5 * 1024 * 1024
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}


def validate_image_file(f):
    if f.size > MAX_IMAGE_BYTES:
        raise forms.ValidationError("Each image must be 5 MB or smaller.")
    content_type = getattr(f, "content_type", "")
    if content_type and content_type not in ALLOWED_IMAGE_TYPES:
        raise forms.ValidationError("Only JPEG, PNG, WebP or GIF images are allowed.")
    return f


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput())
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single_file_clean = super().clean
        if isinstance(data, (list, tuple)):
            return [single_file_clean(d, initial) for d in data]
        return single_file_clean(data, initial)


class AuctionForm(forms.ModelForm):
    image = forms.ImageField(required=False, help_text="Main product image (JPEG/PNG/WebP, max 5 MB)")
    extra_images = MultipleFileField(required=False, help_text="Optional extra gallery images")

    class Meta:
        model = AuctionListing
        fields = ["title", "category", "description", "specifications", "condition", "location",
                  "starting_price", "min_increment", "reserve_price", "start_at", "end_at", "is_featured"]
        widgets = {
            "start_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "end_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "description": forms.Textarea(attrs={"rows": 5}),
            "specifications": forms.Textarea(attrs={"rows": 4}),
        }

    def clean_image(self):
        f = self.cleaned_data.get("image")
        return validate_image_file(f) if f else f

    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get("start_at"), cleaned.get("end_at")
        if start and end and end <= start:
            self.add_error("end_at", "End time must be after the start time.")
        if end and end <= timezone.now() and not self.instance.pk:
            self.add_error("end_at", "End time must be in the future.")
        reserve, start_price = cleaned.get("reserve_price"), cleaned.get("starting_price")
        if reserve and start_price and reserve < start_price:
            self.add_error("reserve_price", "Reserve price cannot be below the starting price.")
        return cleaned


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name", "description", "icon", "is_active"]


class ReportForm(forms.ModelForm):
    class Meta:
        model = Report
        fields = ["reason", "details"]
        widgets = {"details": forms.Textarea(attrs={"rows": 3})}


class ReviewForm(forms.ModelForm):
    class Meta:
        model = SellerReview
        fields = ["rating", "comment"]
        widgets = {"comment": forms.Textarea(attrs={"rows": 3})}
