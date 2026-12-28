"""Seed AUCTRA with realistic demo data and locally generated product images.

The catalogue is written for a Pakistani marketplace: every price and bid
increment is in PKR, sellers are based in Pakistani cities, and each lot has
its own description and specifications rather than shared boilerplate.
"""
import io
import random
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.utils import timezone
from PIL import Image, ImageDraw, ImageFont

from auctions.models import AuctionImage, AuctionListing, Bid, Category, SellerReview, Watchlist

CATEGORIES = [
    ("Watches", "⌚",
     "Rolex, Omega and the odd vintage chronograph. Box, papers and service history are "
     "stated upfront — no vague 'mint condition' claims."),
    ("Vehicles", "🏎️",
     "From a restored '67 Mustang to a modern 911. Registration city, mileage and "
     "paperwork status go on every listing before you bid."),
    ("Art & Collectibles", "🎨",
     "Original paintings, signed first editions and framed memorabilia from galleries "
     "and private collectors across Pakistan."),
    ("Jewellery", "💎",
     "Gold, diamonds and coloured stones with weights and certificates listed plainly, "
     "so you know exactly what you are bidding on."),
    ("Electronics", "📱",
     "Cameras, headphones and flagship tech, tested before listing. Shutter counts and "
     "battery health included where they matter."),
    ("Fashion", "👜",
     "Limited sneakers and designer bags that sold out in stores. Sizes, receipts and "
     "honest condition notes on every lot."),
    ("Home & Living", "🛋️",
     "Persian rugs, walnut chairs and furniture with a story. Dimensions are always "
     "listed — measure your doorway first."),
    ("Sports & Outdoors", "🏆",
     "Match-worn jerseys, carbon road bikes and signed gear, with provenance and frame "
     "sizes spelled out."),
]

# Prices and increments are PKR. Increments scale with the lot: Rs 5,000 on
# sneakers, Rs 25,000 on a Submariner, Rs 100,000+ on collector cars.
LISTINGS = [
    {
        "title": "Rolex Submariner Date 41mm — Oystersteel",
        "category": "Watches", "seller": "ahmed_collects",
        "price": 2450000, "increment": 25000, "hours": 26, "featured": True,
        "color": (18, 60, 110), "condition": "like_new",
        "description": (
            "2022 Submariner Date, bought from the authorised dealer in Karachi and worn in "
            "rotation with two other watches, so the case sides are clean and the bracelet has "
            "barely any stretch. Full set: inner and outer box, warranty card dated March 2022, "
            "both hang tags and the spare links. Happy to meet at a bank in Clifton for "
            "inspection, or ship insured anywhere in Pakistan once payment clears."
        ),
        "specifications": (
            "Reference: 126610LN\n"
            "Year: 2022\n"
            "Case: 41mm Oystersteel, ceramic bezel\n"
            "Movement: Calibre 3235, running +2 sec/day\n"
            "Included: Box, warranty card, hang tags, spare links\n"
            "Pickup: Clifton, Karachi"
        ),
    },
    {
        "title": "Omega Speedmaster Moonwatch Professional",
        "category": "Watches", "seller": "ahmed_collects",
        "price": 1385000, "increment": 15000, "hours": 9, "featured": True,
        "color": (30, 30, 60), "condition": "like_new",
        "description": (
            "Hesalite Moonwatch from 2021, the newer 3861 movement version. Light desk-diving "
            "marks on the clasp, crystal unmarked, and the chronograph hand resets dead centre "
            "every time. Comes with the big presentation box, NATO strap, loupe and cards. "
            "Ships insured from Karachi and usually reaches Lahore or Islamabad the next "
            "working day."
        ),
        "specifications": (
            "Reference: 310.30.42.50.01.001\n"
            "Year: 2021\n"
            "Case: 42mm steel, hesalite crystal\n"
            "Movement: Calibre 3861, manual wind\n"
            "Included: Presentation box, NATO strap, loupe, cards\n"
            "Pickup: Clifton, Karachi"
        ),
    },
    {
        "title": "1967 Ford Mustang Fastback — Fully Restored",
        "category": "Vehicles", "seller": "omar_motors",
        "price": 18500000, "increment": 100000, "hours": 72, "featured": True,
        "color": (120, 30, 30), "condition": "refurbished",
        "description": (
            "1967 Fastback with the 289 V8 and a four-speed manual, restored in Islamabad over "
            "2022–23 with photo documentation of the bodywork, engine rebuild and new interior. "
            "Starts on the button, does not overheat in traffic, and the underside is as clean "
            "as the paint. Registered in Islamabad with a complete file; viewing by appointment "
            "in F-7, and we can help arrange a carrier to Karachi or Lahore."
        ),
        "specifications": (
            "Engine: 289ci V8, rebuilt 2023\n"
            "Gearbox: 4-speed manual\n"
            "Colour: Highland Green over black\n"
            "Mileage: 4,800 km since restoration\n"
            "Registration: Islamabad, complete file\n"
            "Included: Restoration photos, spare keys"
        ),
    },
    {
        "title": "Porsche 911 Carrera S (992) — Low Miles",
        "category": "Vehicles", "seller": "omar_motors",
        "price": 88000000, "increment": 200000, "hours": 50, "featured": False,
        "color": (40, 40, 48), "condition": "like_new",
        "description": (
            "2021 Carrera S in GT Silver over black leather, 18,400 km, always garaged and "
            "serviced at the Porsche centre with the stamps to prove it. Sport Chrono, PASM and "
            "the sports exhaust are all on the spec sheet, and the tyres were replaced last "
            "year with most of their tread left. The car is in Islamabad for inspection — "
            "serious bidders are welcome to bring their own mechanic."
        ),
        "specifications": (
            "Year: 2021 (992 generation)\n"
            "Engine: 3.0L flat-six twin-turbo, 450 hp\n"
            "Mileage: 18,400 km\n"
            "Options: Sport Chrono, PASM, sports exhaust\n"
            "Registration: Islamabad\n"
            "Service history: Full, dealer stamps"
        ),
    },
    {
        "title": "Original Abstract Oil Painting — 'Blue Hour'",
        "category": "Art & Collectibles", "seller": "zoya_gallery",
        "price": 385000, "increment": 10000, "hours": 14, "featured": True,
        "color": (20, 70, 130), "condition": "like_new",
        "description": (
            "Original oil on canvas by Karachi artist Areeba Shah, painted in 2023 and shown "
            "once at a group exhibition in DHA before coming back to the studio. Deep blues with "
            "a band of burnt orange along the horizon — it reads very differently in morning "
            "light, which is half the charm. Sold framed in black ash and ready to hang; we "
            "deliver within Karachi ourselves and crate it properly for other cities."
        ),
        "specifications": (
            "Artist: Areeba Shah (Karachi)\n"
            "Medium: Oil on canvas\n"
            "Size: 122 × 91 cm (48 × 36 in)\n"
            "Year: 2023\n"
            "Framing: Black ash, wired and ready to hang\n"
            "Provenance: Artist's studio, exhibition label on reverse"
        ),
    },
    {
        "title": "Signed First Edition — Classic Novel Collection",
        "category": "Art & Collectibles", "seller": "ahmed_collects",
        "price": 145000, "increment": 5000, "hours": 40, "featured": False,
        "color": (90, 60, 25), "condition": "used",
        "description": (
            "Five signed first editions collected over a decade, mostly from estate sales in "
            "Karachi and one from a dealer in London. Dust jackets are present on all five; the "
            "oldest volume has light foxing on the endpapers, photographed honestly in the "
            "gallery rather than hidden. Packed between boards in a double-walled box and "
            "shipped insured from Karachi."
        ),
        "specifications": (
            "Volumes: 5 signed first editions\n"
            "Dust jackets: Present on all five\n"
            "Condition: Very good; light foxing on one volume\n"
            "Included: Provenance notes for each book\n"
            "Shipping: Insured, double-boxed from Karachi"
        ),
    },
    {
        "title": "18K Gold Diamond Tennis Bracelet — 4.2ct",
        "category": "Jewellery", "seller": "sara_luxury",
        "price": 1150000, "increment": 25000, "hours": 6, "featured": True,
        "color": (110, 85, 20), "condition": "like_new",
        "description": (
            "18K yellow gold tennis bracelet, 4.2 carats total, made by a Gulberg jeweller in "
            "2020 and worn maybe a dozen times since. The stones are bright and well matched — "
            "the certificate in the photos lists colour and clarity stone by stone. Sara will "
            "ship insured to any city in Pakistan, or hand over in person in Lahore against "
            "cleared payment."
        ),
        "specifications": (
            "Metal: 18K yellow gold\n"
            "Stones: 4.2ct total, round brilliant diamonds\n"
            "Length: 17.5 cm\n"
            "Clasp: Box clasp with safety latch\n"
            "Certificate: Included, stone-by-stone grading"
        ),
    },
    {
        "title": "Sapphire & Platinum Ring — GIA Certified",
        "category": "Jewellery", "seller": "sara_luxury",
        "price": 795000, "increment": 15000, "hours": 33, "featured": False,
        "color": (25, 45, 120), "condition": "like_new",
        "description": (
            "Ceylon sapphire of just over two carats, set in platinum with a diamond either "
            "side. The GIA report is in the photos, and the stone is that deep cornflower blue "
            "that photographs never quite capture. Currently a size 14 (US 7); resizing by a "
            "good Lahore jeweller usually runs Rs 8,000–12,000 if you need it adjusted."
        ),
        "specifications": (
            "Centre stone: 2.08ct Ceylon sapphire\n"
            "Setting: Platinum, 0.34ct side diamonds\n"
            "Report: GIA certificate included\n"
            "Ring size: 14 (US 7), resizable\n"
            "Pickup: Gulberg, Lahore"
        ),
    },
    {
        "title": "Leica M11 Rangefinder Camera + 35mm Lens",
        "category": "Electronics", "seller": "ahmed_collects",
        "price": 1975000, "increment": 25000, "hours": 18, "featured": True,
        "color": (35, 35, 40), "condition": "like_new",
        "description": (
            "M11 bought in 2023 and used for one long trip and a handful of weekends — shutter "
            "count under 4,000, which for an M is barely run in. The 35mm Summicron is the "
            "version with the focus tab, the glass is spotless, and the rangefinder was checked "
            "last year. Box, charger, two batteries and strap all included; collect in Karachi "
            "or have it couriered insured, nationwide."
        ),
        "specifications": (
            "Body: Leica M11, black, 60MP\n"
            "Lens: 35mm f/2 Summicron with focus tab\n"
            "Shutter count: Approx. 3,850\n"
            "Included: Box, charger, 2 batteries, strap\n"
            "Pickup: Clifton, Karachi"
        ),
    },
    {
        "title": "High-End Studio Headphones — Planar Magnetic",
        "category": "Electronics", "seller": "sara_luxury",
        "price": 215000, "increment": 5000, "hours": 4, "featured": False,
        "color": (55, 25, 90), "condition": "like_new",
        "description": (
            "Planar magnetic open-backs bought from an audio dealer in Lahore in 2024, used at "
            "a desk and never travelled with. Pads and headband are unmarked, the cable is the "
            "original balanced one, and they come in the hard case. If you are in Lahore you "
            "can listen before you bid — message Sara to arrange a time."
        ),
        "specifications": (
            "Driver: Planar magnetic, 106mm\n"
            "Impedance: 32 ohms\n"
            "Cable: Balanced, with 3.5mm adapter\n"
            "Case: Hard travel case included\n"
            "Warranty: Dealer card, Lahore"
        ),
    },
    {
        "title": "Designer Leather Tote — Limited Edition",
        "category": "Fashion", "seller": "sara_luxury",
        "price": 345000, "increment": 10000, "hours": 21, "featured": False,
        "color": (120, 70, 40), "condition": "used",
        "description": (
            "Limited-run leather tote in tan, bought at the Dubai Mall boutique in 2022 — the "
            "receipt is in the photos with the name blanked out. Corners show the faintest "
            "rubbing if you look closely, the handles have darkened slightly, and the interior "
            "is clean with no pen marks. Ships from Lahore in its dust bag, boxed rather than "
            "folded flat."
        ),
        "specifications": (
            "Leather: Full-grain calfskin\n"
            "Colour: Tan\n"
            "Size: 38 × 30 × 14 cm\n"
            "Included: Dust bag, receipt copy, authenticity card\n"
            "Pickup: Gulberg, Lahore"
        ),
    },
    {
        "title": "Retro High-Top Sneakers — Deadstock, UK 10",
        "category": "Fashion", "seller": "ahmed_collects",
        "price": 118000, "increment": 5000, "hours": 11, "featured": True,
        "color": (160, 45, 45), "condition": "new",
        "description": (
            "Deadstock pair, UK 10, bought on release day and kept in a smoke-free room in "
            "Karachi ever since — never tried on, laces still factory-tied. The box is crisp "
            "with the original tissue, and the receipt is included. Ships double-boxed anywhere "
            "in Pakistan; Karachi buyers can collect from Clifton instead."
        ),
        "specifications": (
            "Size: UK 10 / US 11\n"
            "Condition: Deadstock, never worn or tried on\n"
            "Included: Box, tissue, receipt, spare laces\n"
            "Storage: Smoke-free, away from sunlight"
        ),
    },
    {
        "title": "Mid-Century Walnut Lounge Chair & Ottoman",
        "category": "Home & Living", "seller": "zoya_gallery",
        "price": 265000, "increment": 10000, "hours": 45, "featured": False,
        "color": (95, 60, 35), "condition": "used",
        "description": (
            "Walnut lounge chair and ottoman in the mid-century style, reupholstered in "
            "charcoal bouclé by a Karachi workshop last year. The frame is solid with no wobble, "
            "and the veneer has one small repaired chip on the back leg that you have to hunt "
            "for. It is a big piece — we can arrange a Suzuki pickup within Karachi, or a "
            "furniture carrier for Lahore and Islamabad."
        ),
        "specifications": (
            "Frame: Walnut veneer, solid legs\n"
            "Upholstery: Charcoal bouclé, redone 2025\n"
            "Chair size: 84 × 86 × 82 cm\n"
            "Ottoman: Included, matching fabric\n"
            "Delivery: Karachi pickup or furniture carrier"
        ),
    },
    {
        "title": "Hand-Knotted Persian Rug — 300×200cm",
        "category": "Home & Living", "seller": "zoya_gallery",
        "price": 575000, "increment": 15000, "hours": 60, "featured": False,
        "color": (105, 35, 55), "condition": "used",
        "description": (
            "Hand-knotted Persian rug, 300 × 200 cm, wool pile on a cotton warp, bought from "
            "an estate in Lahore and professionally washed before listing. Madder red and indigo "
            "with no sun-fade patches, and the fringe is intact at both ends. Rolled and "
            "wrapped for courier, or collect from DHA Karachi and unroll it in the gallery "
            "first."
        ),
        "specifications": (
            "Size: 300 × 200 cm\n"
            "Material: Wool pile, cotton warp\n"
            "Colours: Madder red, indigo, ivory\n"
            "Condition: Professionally washed, no repairs found\n"
            "Pickup: DHA, Karachi"
        ),
    },
    {
        "title": "Signed Match-Worn Football Jersey — Framed",
        "category": "Sports & Outdoors", "seller": "zoya_gallery",
        "price": 240000, "increment": 10000, "hours": 8, "featured": True,
        "color": (20, 95, 60), "condition": "used",
        "description": (
            "Match-worn shirt from the 2019 season, signed across the squad number and framed "
            "behind UV glass by Zoya Gallery. A letter of provenance from the club's kit "
            "manager is mounted on the back, and the frame has proper hanging wire, not the "
            "flimsy kind. Collect in Karachi or we will crate it — framed pieces do not travel "
            "well in a plain cardboard box, and we know it."
        ),
        "specifications": (
            "Season: 2019, match-worn\n"
            "Signature: Across squad number\n"
            "Frame: Black ash, UV glass, 78 × 92 cm\n"
            "Provenance: Kit manager's letter mounted on reverse\n"
            "Delivery: Karachi collection or crated courier"
        ),
    },
    {
        "title": "Carbon Fibre Road Bike — Ultegra Di2",
        "category": "Sports & Outdoors", "seller": "omar_motors",
        "price": 925000, "increment": 15000, "hours": 29, "featured": False,
        "color": (15, 80, 95), "condition": "used",
        "description": (
            "Full-carbon road bike, size 56, built up in 2023 with Ultegra Di2 and deep-section "
            "carbon wheels. Ridden around Islamabad's Margalla loop on weekends, never crashed, "
            "and the chain and cassette were replaced this spring. Omar can box it properly for "
            "courier, or hand it over in Blue Area with the charger and a spare hanger."
        ),
        "specifications": (
            "Frame: Full carbon, size 56\n"
            "Groupset: Shimano Ultegra Di2, 12-speed\n"
            "Wheels: 50mm carbon, tubeless-ready\n"
            "Weight: 7.6 kg as pictured\n"
            "Included: Di2 charger, spare derailleur hanger"
        ),
    },
]

DEMO_PASSWORD = "AuctraDemo123!"


def make_image(title, base_color, variant=0):
    """Generate a decent-looking product placeholder: gradient, glow, initials, title.

    Each variant shifts the composition a little — ring position, diagonal
    stripes or a dot grid — so a listing's three photos do not look identical.
    """
    w, h = 1200, 900
    img = Image.new("RGB", (w, h), base_color)
    draw = ImageDraw.Draw(img, "RGBA")
    for y in range(h):
        ratio = y / h
        draw.line([(0, y), (w, y)], fill=(
            int(base_color[0] * (1 - ratio * 0.55) + 8 * ratio),
            int(base_color[1] * (1 - ratio * 0.55) + 15 * ratio),
            int(base_color[2] * (1 - ratio * 0.45) + 29 * ratio)))
    rng = random.Random(title + str(variant))
    for _ in range(46):
        x, y = rng.randint(0, w), rng.randint(0, h)
        r = rng.randint(2, 7)
        draw.ellipse([x - r, y - r, x + r, y + r], fill=(125, 211, 252, rng.randint(50, 160)))
    try:
        big = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 210)
        small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 44)
        tiny = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 34)
        label = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 30)
    except OSError:
        big = small = tiny = label = ImageFont.load_default()

    if variant == 1:
        # Diagonal light stripes behind an off-centre ring.
        for offset in range(-h, w, 150):
            draw.line([(offset, h), (offset + h, 0)], fill=(255, 255, 255, 16), width=42)
        cx, cy, rad = w // 2 + 130, h // 2 - 80, 190
    elif variant == 2:
        # Dot grid and a tighter double ring.
        for gx in range(70, w, 95):
            for gy in range(60, h - 190, 95):
                draw.ellipse([gx - 4, gy - 4, gx + 4, gy + 4], fill=(255, 255, 255, 42))
        cx, cy, rad = w // 2 - 130, h // 2 - 55, 175
    else:
        cx, cy, rad = w // 2, h // 2 - 60, 215

    # Glowing ring + big initial
    for i in range(14):
        draw.ellipse([cx - rad - i * 3, cy - rad - i * 3, cx + rad + i * 3, cy + rad + i * 3],
                     outline=(56, 189, 248, max(8, 90 - i * 7)), width=3)
    if variant == 2:
        draw.ellipse([cx - rad + 26, cy - rad + 26, cx + rad - 26, cy + rad - 26],
                     outline=(248, 250, 252, 90), width=2)
    initials = "".join(word[0] for word in title.replace("—", " ").split()[:2]).upper()
    draw.text((cx, cy), initials, font=big, fill=(248, 250, 252), anchor="mm")

    # Lot-view label, top-left, with a short accent rule under it.
    draw.text((56, 48), f"LOT VIEW 0{variant + 1}", font=label, fill=(186, 230, 253))
    draw.rectangle([58, 96, 58 + 64, 100], fill=(56, 189, 248, 220))

    short = title if len(title) <= 46 else title[:43] + "…"
    draw.text((w // 2, h - 150), short, font=small, fill=(248, 250, 252), anchor="mm")
    draw.text((w // 2, h - 92), "AUCTRA  •  Discover. Bid. Win.", font=tiny,
              fill=(148, 163, 184), anchor="mm")
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=88)
    return buf.getvalue()


class Command(BaseCommand):
    help = "Create demo categories, users, listings, bids and reviews (idempotent)."

    def handle(self, *args, **options):
        rng = random.Random(42)
        categories = {}
        for name, icon, desc in CATEGORIES:
            cat, _ = Category.objects.get_or_create(
                name=name, defaults={"icon": icon, "description": desc})
            if cat.icon != icon or cat.description != desc:
                cat.icon, cat.description = icon, desc
                cat.save(update_fields=["icon", "description"])
            categories[name] = cat

        def make_user(username, email, role, display, location, bio, staff=False):
            user, created = User.objects.get_or_create(
                username=username, defaults={"email": email, "is_staff": staff, "is_superuser": staff})
            if created:
                user.set_password(DEMO_PASSWORD)
                user.save()
            profile = user.profile
            profile.role, profile.display_name, profile.location = role, display, location
            profile.bio = bio
            profile.save()
            return user

        admin = make_user(
            "admin", "admin@auctra.example", "both", "AUCTRA Admin", "Lahore",
            "AUCTRA's moderation and support desk in Lahore. We review reported listings, "
            "settle disputes and answer the support inbox Monday to Saturday.", staff=True)
        sellers = {
            "ahmed_collects": make_user(
                "ahmed_collects", "ahmed@auctra.example", "seller", "Ahmed Raza", "Karachi",
                "Runs Raza Timepieces & Collectibles from Clifton, Karachi since 2016. Mostly "
                "Swiss watches and cameras, plus the occasional deadstock sneaker. Every watch "
                "is timed and photographed before it goes up — what you see is what arrives."),
            "sara_luxury": make_user(
                "sara_luxury", "sara@auctra.example", "seller", "Sara Khan", "Lahore",
                "Sara's Luxury Closet, Gulberg, Lahore, selling since 2019. Jewellery, designer "
                "bags and premium audio sourced from boutiques in Lahore and Dubai, with "
                "receipts kept for almost everything."),
            "omar_motors": make_user(
                "omar_motors", "omar@auctra.example", "seller", "Omar Motors", "Islamabad",
                "Omar Motors, Blue Area, Islamabad. Fifteen years buying and selling collector "
                "cars and performance machines; if the paperwork is not clean, the car does "
                "not get listed."),
            "zoya_gallery": make_user(
                "zoya_gallery", "zoya@auctra.example", "both", "Zoya Gallery", "Karachi",
                "Zoya Gallery on Khayaban-e-Ittehad, DHA Karachi, open since 2018. Original "
                "art, rugs and statement furniture from Pakistani artists and estates — framed, "
                "washed and ready for your wall."),
        }
        buyers = [
            make_user("bilal_bids", "bilal@auctra.example", "buyer", "Bilal Ahmed", "Faisalabad",
                      "Faisalabad-based collector, mostly watches and sneakers. Bids late, pays "
                      "fast, and has yet to win a Submariner."),
            make_user("fatima_finds", "fatima@auctra.example", "both", "Fatima Noor", "Multan",
                      "Multan. Buys jewellery and pieces for the home, and occasionally sells "
                      "from her own collection. Fussy about packing, and expects the same from "
                      "sellers."),
            make_user("hassan_hunts", "hassan@auctra.example", "buyer", "Hassan Ali", "Rawalpindi",
                      "Rawalpindi. Into classic cars and signed sports memorabilia; drives over "
                      "to Islamabad to inspect anything with an engine before bidding on it."),
        ]
        demo = make_user(
            "demo", "demo@auctra.example", "both", "Demo User", "Karachi",
            "Demo account for exploring AUCTRA from Karachi. Bid, watch and sell with this "
            "login to see how the marketplace feels from both sides.")

        now = timezone.now()
        created_listings = []
        for lot in LISTINGS:
            seller = sellers[lot["seller"]]
            listing, created = AuctionListing.objects.get_or_create(
                title=lot["title"],
                defaults={
                    "seller": seller, "category": categories[lot["category"]],
                    "description": lot["description"],
                    "specifications": lot["specifications"],
                    "condition": lot["condition"], "location": seller.profile.location,
                    "starting_price": Decimal(lot["price"]),
                    "current_price": Decimal(lot["price"]),
                    "min_increment": Decimal(lot["increment"]),
                    "start_at": now - timedelta(hours=rng.randint(2, 30)),
                    "end_at": now + timedelta(hours=lot["hours"]),
                    "status": AuctionListing.Status.ACTIVE, "is_featured": lot["featured"],
                    "views": rng.randint(120, 4200),
                })
            if created:
                for variant in range(3):
                    AuctionImage.objects.create(
                        listing=listing,
                        image=ContentFile(make_image(lot["title"], lot["color"], variant),
                                          name=f"{listing.slug}-{variant}.jpg"),
                        alt_text=lot["title"], sort_order=variant)
                # Seed a few bids from buyers (never the seller)
                current = Decimal(lot["price"])
                for _ in range(rng.randint(1, 5)):
                    bidder = rng.choice([b for b in buyers + [demo] if b.pk != seller.pk])
                    current += Decimal(lot["increment"]) * rng.randint(1, 4)
                    Bid.objects.create(listing=listing, bidder=bidder, amount=current)
                listing.current_price = current
                listing.save(update_fields=["current_price"])
            created_listings.append(listing)

        # One upcoming lot, opening tomorrow
        upcoming, created = AuctionListing.objects.get_or_create(
            title="Vintage Chronograph — 1972, Box & Papers",
            defaults={
                "seller": sellers["ahmed_collects"], "category": categories["Watches"],
                "description": (
                    "Collector-grade 1972 chronograph with its original box and papers, from a "
                    "single-family collection in Karachi. The dial has aged to a warm cream, the "
                    "pushers are crisp, and it was serviced in 2024 with the receipt kept. "
                    "Bidding opens tomorrow; inspections in Clifton by appointment before then."
                ),
                "specifications": (
                    "Year: 1972\n"
                    "Movement: Manual wind, serviced 2024\n"
                    "Case: 38mm steel, original finish\n"
                    "Included: Original box, papers, service receipt\n"
                    "Pickup: Clifton, Karachi"
                ),
                "condition": "used", "location": "Karachi",
                "starting_price": Decimal(1450000), "current_price": Decimal(1450000),
                "min_increment": Decimal(25000),
                "start_at": now + timedelta(days=1), "end_at": now + timedelta(days=4),
                "status": AuctionListing.Status.ACTIVE, "is_featured": True})
        if created:
            AuctionImage.objects.create(
                listing=upcoming,
                image=ContentFile(make_image(upcoming.title, (70, 50, 20)),
                                  name="vintage-chronograph.jpg"),
                alt_text=upcoming.title, sort_order=0)

        # Reviews + watchlist for demo user
        for seller, reviewer, rating, comment in [
            (sellers["ahmed_collects"], buyers[0], 5,
             "Bought the Omega through Ahmed in March. It reached Faisalabad in two days, "
             "double-boxed with the warranty card exactly as photographed, and it runs +3 "
             "seconds a day just like he said."),
            (sellers["sara_luxury"], buyers[1], 5,
             "The tennis bracelet arrived in Multan within 48 hours, in a sealed pouch inside "
             "a proper gift box. Stones matched the certificate, and Sara sent a video before "
             "dispatch without being asked."),
            (sellers["omar_motors"], buyers[2], 4,
             "The Mustang was exactly as described — paint, interior, cold start, all of it. "
             "Only knock: the excise transfer paperwork took an extra day in Islamabad, so "
             "budget a little patience."),
            (sellers["zoya_gallery"], demo, 5,
             "Picked up a framed piece from Zoya Gallery in DHA. Corners protected, glass "
             "taped properly, and they held it two extra days while I arranged a vehicle. "
             "Would buy again."),
        ]:
            SellerReview.objects.get_or_create(
                seller=seller, reviewer=reviewer, defaults={"rating": rating, "comment": comment})
        for listing in created_listings[:3]:
            Watchlist.objects.get_or_create(user=demo, listing=listing)

        self.stdout.write(self.style.SUCCESS(
            "Seed complete. Demo logins (password for all: %s):\n"
            "  admin / demo / ahmed_collects / sara_luxury / bilal_bids" % DEMO_PASSWORD))
