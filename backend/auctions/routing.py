from django.urls import re_path

from .consumers import AuctionConsumer

websocket_urlpatterns = [
    re_path(r"ws/auctions/(?P<listing_id>\d+)/$", AuctionConsumer.as_asgi()),
]
