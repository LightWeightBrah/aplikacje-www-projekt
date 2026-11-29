"""Ściąga dla agenta w taryfach S / M100 / M / L / VIP wg wzornika ofert 11.7.

Dochodzi cennik z promocją i bez, 19 GB w UE i +10 zł za pełną prędkość na kolejnych numerach,
a „6 miesięcy gratis” dotyczy tylko numeru głównego. Zmieniamy tylko ściągę, którą CRM sam wpisał
(każda linia zaczyna się jak linia ze wzornika) – tekst poprawiony przez managera zostaje."""

from django.db import migrations

MOBILE = ("S", "M100", "M", "L", "VIP")
GENERATED = (
    "Cennik (wzornik",
    "Prędkość internetu na karcie internetowej (KI):",
    "Pierwszy numer (Kontrakt Podstawowy):",
    "Kolejny numer (Kontrakt Dodatkowy) za 25 zł:",
    "Minuty do UE",
    "Promocja „6 miesięcy gratis”:",
    "Kolejny numer (2., 3., …) w tej taryfie:",
    "Klient chce tańsze numery?",
    "Nie łączyć negocjowanych cen KP",
)


def generated(text):
    lines = [x.strip() for x in (text or "").splitlines() if x.strip()]
    return bool(lines) and all(x.startswith(GENERATED) for x in lines)


def forwards(apps, schema_editor):
    from crm.tariffs import STANDARD_TARIFFS

    Product = apps.get_model("crm", "Product")
    new = {row[0]: row[5]["info"] for row in STANDARD_TARIFFS if row[0] in MOBILE}
    for p in Product.objects.filter(name__in=MOBILE):
        if generated(p.info) and p.info != new[p.name]:
            p.info = new[p.name]
            p.save(update_fields=["info"])


class Migration(migrations.Migration):
    dependencies = [("crm", "0044_model_str_meta")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
