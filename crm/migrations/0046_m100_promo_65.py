"""M100 z „6 miesięcy gratis”: od 7. miesiąca 65 zł netto (bez promocji 55 zł).

Wzorniki 3.0 i 11.0 miały 65 zł, 11.6 i 11.7 – 55 zł (pomyłka: w każdej innej taryfie cena z promocją
jest wyższa niż bez niej; potwierdzone 29.11.2026). Zmieniamy tylko cenę 55 zł ze wzornika – cena
ustawiona ręcznie przez managera zostaje. Ściągę dla agenta odświeżamy, gdy wpisał ją CRM."""

from decimal import Decimal

from django.db import migrations


def forwards(apps, schema_editor):
    import importlib

    from crm.tariffs import STANDARD_TARIFFS

    generated = importlib.import_module("crm.migrations.0045_mobile_info_11_7").generated
    Product = apps.get_model("crm", "Product")
    row = next(r for r in STANDARD_TARIFFS if r[0] == "M100")
    for p in Product.objects.filter(name="M100", price=Decimal("55"), promo_price=Decimal("55")):
        p.promo_price = Decimal("65")
        if generated(p.info):
            p.info = row[5]["info"]
        p.save(update_fields=["promo_price", "info"])


class Migration(migrations.Migration):
    dependencies = [("crm", "0045_mobile_info_11_7")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
