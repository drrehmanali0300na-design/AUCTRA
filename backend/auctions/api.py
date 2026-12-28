from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import AuctionListing, Bid, Category
from .services import BidError, place_bid


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "slug", "description"]


class BidSerializer(serializers.ModelSerializer):
    bidder = serializers.CharField(source="bidder.username", read_only=True)

    class Meta:
        model = Bid
        fields = ["id", "bidder", "amount", "created_at"]


class AuctionSerializer(serializers.ModelSerializer):
    seller = serializers.CharField(source="seller.username", read_only=True)
    category = CategorySerializer(read_only=True)
    bid_count = serializers.IntegerField(read_only=True)
    image = serializers.SerializerMethodField()

    class Meta:
        model = AuctionListing
        fields = ["id", "title", "slug", "description", "seller", "category", "condition",
                  "starting_price", "current_price", "min_increment", "start_at", "end_at",
                  "status", "is_featured", "bid_count", "image"]

    def get_image(self, obj):
        url = obj.primary_image
        request = self.context.get("request")
        return request.build_absolute_uri(url) if (url and request) else url


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Category.objects.filter(is_active=True)
    serializer_class = CategorySerializer


class AuctionViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AuctionSerializer
    lookup_field = "slug"

    def get_queryset(self):
        qs = (AuctionListing.objects.exclude(status__in=["draft", "pending", "rejected"])
              .select_related("seller", "category").prefetch_related("images", "bids"))
        category = self.request.query_params.get("category")
        if category:
            qs = qs.filter(category__slug=category)
        return qs

    @action(detail=True, methods=["get"])
    def bids(self, request, slug=None):
        listing = self.get_object()
        return Response(BidSerializer(listing.bids.select_related("bidder")[:50], many=True).data)

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])
    def bid(self, request, slug=None):
        listing = self.get_object()
        try:
            bid = place_bid(request.user, listing.pk, request.data.get("amount", ""))
        except BidError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(BidSerializer(bid).data, status=201)
