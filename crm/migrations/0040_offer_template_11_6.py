"""Wzornik ofert 11.6 (poprawiony cennik).

- Taryfy komórkowe: kolejny numer 25 zł albo taniej 15 zł (nowe pole `extra_price_low`), M100 z promocją 55 zł.
- Światłowód: blok 55 / 75 / 110 zł, dom 65 / 85 / 120 zł; w promocji „12 miesięcy za 10 zł” dom płaci 20 zł.
- Magenta TV M i L: promocja „6 miesięcy gratis”; nowy dodatek CANAL+ SUPER SPORT (6 miesięcy gratis, potem 63,89 zł).
- Początek oferty: nowe zdanie z wzornika (tylko gdy manager go nie zmieniał).

Zmieniamy tylko taryfy z cenami ze starego wzornika – ceny poprawione ręcznie przez managera zostają.
"""

from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import migrations, models

D = Decimal
MOBILE = ("S", "M100", "M", "L", "VIP")
# nazwa: (stara cena, nowa cena, nowa cena w miesiącach promocji)
FIBER = {
    "Światłowód M – blok": (D("45"), D("55"), D("10")),
    "Światłowód M – dom": (D("55"), D("65"), D("20")),
    "Światłowód L – blok": (D("65"), D("75"), D("10")),
    "Światłowód L – dom": (D("75"), D("85"), D("20")),
    "Światłowód VIP – blok": (D("100"), D("110"), D("10")),
    "Światłowód VIP – dom": (D("110"), D("120"), D("20")),
}
OLD_GREETING = ("Szanowni Państwo,\n\nnawiązując do naszej rozmowy, przesyłam propozycję przeniesienia usług "
                "do sieci T-Mobile, dopasowaną do Państwa potrzeb.")
NEW_GREETING = ("Szanowni Państwo,\n\ndziękuję za poświęcony czas i zainteresowanie naszą ofertą. Przesyłam propozycję "
                "przeniesienia usług do sieci T-Mobile, przygotowaną specjalnie dla Państwa.")


def forwards(apps, schema_editor):
    from crm.tariffs import SPORT_NAME, STANDARD_TARIFFS, TV_PROMO, fiber_info, tariff_defaults, tv_info

    Product = apps.get_model("crm", "Product")
    OfferConfig = apps.get_model("crm", "OfferConfig")
    for p in Product.objects.filter(name__in=MOBILE, extra_price=D("25"), extra_price_low__isnull=True):
        p.extra_price_low = D("15")
        p.save(update_fields=["extra_price_low"])
    Product.objects.filter(name="M100", price=D("55"), promo_price=D("65")).update(promo_price=D("55"))
    for name, (old, new, month) in FIBER.items():
        for p in Product.objects.filter(name=name, price=old):
            p.price = new
            if p.promo_price in (None, old):
                p.promo_price = new
            if p.promo_month_price == D("10"):
                p.promo_month_price = month
            if "Jedyna promocja na światłowód" in (p.info or ""):
                p.info = fiber_info(" dom" in name)
            p.save(update_fields=["price", "promo_price", "promo_month_price", "info"])
    for plan in ("M", "L"):
        for p in Product.objects.filter(name=f"Magenta TV {plan}", promo_price__isnull=True):
            p.promo_price = p.price
            p.promo_label, p.promo_months, p.promo_month_price = TV_PROMO, 6, D("0")
            if (p.info or "").startswith("Liczba kanałów"):
                p.info = tv_info(plan)
            p.save(update_fields=["promo_price", "promo_label", "promo_months", "promo_month_price", "info"])
    # dodatek CANAL+ SUPER SPORT – tylko gdy w CRM są już taryfy TV (pusty katalog zostaje pusty)
    if Product.objects.filter(name__startswith="Magenta TV").exists() and not Product.objects.filter(name=SPORT_NAME).exists():
        order, row = next((i, r) for i, r in enumerate(STANDARD_TARIFFS, start=1) if r[0] == SPORT_NAME)
        Product.objects.create(name=SPORT_NAME, **tariff_defaults(order, *row[1:]))
    OfferConfig.objects.filter(greeting=OLD_GREETING).update(greeting=NEW_GREETING)


class Migration(migrations.Migration):
    dependencies = [("crm", "0039_dialer_pause_and_hangup")]
    operations = [
        migrations.AddField(
            model_name="product",
            name="extra_price_low",
            field=models.DecimalField(
                blank=True, decimal_places=2, max_digits=10, null=True, validators=[MinValueValidator(0)],
                verbose_name="kolejny numer – tańsza opcja (zł)",
            ),
        ),
        migrations.AlterField(
            model_name="offerconfig",
            name="greeting",
            field=models.TextField(blank=True, default=NEW_GREETING, verbose_name="początek oferty"),
        ),
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
