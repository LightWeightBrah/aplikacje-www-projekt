"""Taryfy firmowe T-Mobile z wzornika ofert zespołu (wersja 11.7; M100 z promocją 65 zł): komórkowe S / M100 / M / L / VIP,
światłowód M / L / VIP (blok i dom) i Magenta TV S / M / L.

Używa ich `seed_demo` (lokalnie), przycisk „Wgraj taryfy z wzornika” na stronie „Taryfy i produkty”
i komenda `manage.py load_tariffs` (także na serwerze). Ceny potem zmienia manager na stronie.
"""

from decimal import Decimal

from .models import Product
from .tv_channels import CANAL_PLUS_SUPER_SPORT, CHANNEL_COUNTS, CHANNELS_AS_OF, all_groups

def features(*points):
    return chr(10).join(points)   # chr(10) = nowa linia: jeden punkt oferty w linii


def mobile(internet, card):
    """Punkty oferty komórkowej – kolejność i słowa jak we wzorniku ofert (wersja 11.0)."""
    return features(
        "Nielimitowane rozmowy do wszystkich sieci komórkowych i stacjonarnych w Polsce",
        "Roaming w UE: 23 GB",
        "Nielimitowane SMS-y i MMS-y w kraju i w roamingu UE",
        f"Internet na telefonach komórkowych: {internet}",
        "Prędkość internetu: 150 Mb/s",
        f"Internet na karcie internetowej: {card}",
    )


def fiber(speed):
    return features(
        f"Prędkość światłowodu: {speed}",
        "Internet światłowodowy: bez limitu danych",
        "Opłata za przyłączenie do sieci: 1,00 zł netto",
    )


def _zl(value):
    return f"{value:.2f}".replace(".00", "").replace(".", ",") + " zł"


def mobile_info(speed, eu_minutes, price=None, promo_price=None):
    """Ściąga dla agenta (nie trafia do oferty) – z materiałów szkoleniowych Magenta Biznes i wzornika ofert 11.7."""
    lines = []
    if price is not None and promo_price is not None:
        if promo_price == price:
            lines.append(f"Cennik (wzornik 11.7, netto): {_zl(price)} z promocją i bez – „6 miesięcy gratis” "
                         "to tu po prostu 6 miesięcy za 0 zł, potem ta sama cena")
        else:
            lines.append(f"Cennik (wzornik 11.7, netto): bez promocji {_zl(price)}, z „6 miesięcy gratis” "
                         f"{_zl(promo_price)} od 7. miesiąca")
    return features(
        *lines,
        f"Prędkość internetu na karcie internetowej (KI): {speed}",
        "Pierwszy numer (Kontrakt Podstawowy): internet 150 Mb/s, roaming w UE 23 GB",
        "Kolejny numer (Kontrakt Dodatkowy) za 25 zł: internet 30 Mb/s i 19 GB w UE. Z prędkością jak numer główny "
        "(150 Mb/s): +10 zł, czyli 35 zł – w ofercie „Prędkość kolejnych numerów”. KD Plus za 50 zł: 300 Mb/s i 27 GB w UE",
        f"Minuty do UE (połączenia z Polski na numery w innych krajach UE): {eu_minutes} na karcie, "
        "na numerach 100 (bez telefonu) albo 200 (z telefonem); kraje spoza UE nie wchodzą w pakiet",
        "Promocja „6 miesięcy gratis”: przez 6 miesięcy 0 zł za numer główny (pierwszy), kolejne numery płatne "
        "od początku; potem cena z promocją",
        "Klient chce tańsze numery? Dodaj w ofercie osobną usługę „JUMP proFirma XS” (15 zł za numer, 10 GB)",
        "Nie łączyć negocjowanych cen KP ze zniżką 6×0 na karcie internetowej",
    )


def fiber_info(home):
    where = "dom (SFH) – zabudowa jednorodzinna, +10 zł (także w promocji: 20 zł)" if home else "blok (MFH) – zabudowa wielorodzinna"
    return features(
        f"Cena dla: {where}",
        "Prędkość zależy tylko od taryfy (M 300 / L 600 / VIP 900 Mb/s) – blok i dom różnią się tylko ceną",
        "Umowa na 24 miesiące, router HOME BOX w cenie",
        "Jedyna promocja na światłowód: „12 miesięcy za 10 zł” (dom: 20 zł), od 13. miesiąca cena z cennika "
        "(wzornik 11.6; „6 miesięcy za 0 zł” i „12 miesięcy za 50 zł” na światłowód NIE obowiązują)",
        "Cennik (wzornik 11.6, netto): blok M 55 / L 75 / VIP 110 zł, dom M 65 / L 85 / VIP 120 zł",
        "Przyłączenie do sieci 1 zł netto; po 24 miesiącach abonament rośnie o 10 zł netto",
        "Przed sprzedażą sprawdź dostępność światłowodu pod adresem klienta",
    )


def kp_features():
    return features(
        "Nielimitowane rozmowy, SMS-y i MMS-y w kraju i w roamingu UE",
        "Internet w kraju bez limitu danych, prędkość do 150 Mb/s",
        "100 minut na połączenia z Polski do innych krajów UE",
        "Roaming w UE: 23 GB (po wyczerpaniu 4,73 zł netto za 1 GB)",
        "Każdy kolejny numer (Kontrakt Dodatkowy): 25,00 zł netto, internet do 30 Mb/s",
    )


def kp_info():
    return features(
        "Sam numer głosowy, bez karty internetowej – np. do zestawu ze światłowodem "
        "(promocja światłowodu „12 miesięcy za 10 zł” wymaga Kontraktu Podstawowego)",
        "W taryfach S / M100 / M / L / VIP Kontrakt Podstawowy jest już w środku (pierwszy numer) – nie dodawaj go osobno",
        "Promocja: 6 miesięcy za 0 zł, potem 40 zł netto",
        "Minuty do UE: 100 bez telefonu, 200 z telefonem; kraje spoza UE nie wchodzą w pakiet",
        "Kontrakt Dodatkowy za 35 zł ma 150 Mb/s, KD Plus za 50 zł – 300 Mb/s",
    )


def jump_features():
    return features(
        "Nielimitowane rozmowy, SMS-y i MMS-y w Polsce i w UE",
        "10 GB internetu bez limitu prędkości",
        "Internet w roamingu UE: 8,95 GB",
        "Umowa na 24 miesiące",
    )


def tv_info(plan):
    """Ściąga z kanałami pakietu (lista T-Mobile) – agent ma ją pod ręką, gdy klient pyta o kanały."""
    # pakiety się sumują: w M i L pokazujemy WSZYSTKIE kanały (też te z S i M), nie tylko dochodzące
    every = [f"{group}: {', '.join(names)}" for group, names in all_groups(plan)]
    return features(
        f"Liczba kanałów: {CHANNEL_COUNTS[plan]} (lista T-Mobile, stan na {CHANNELS_AS_OF})",
        "Oglądanie na dekoderze i na 3 urządzeniach naraz (telefon, tablet, komputer), wideo na żądanie (VOD)",
        *every,
        "Za dopłatą: pakiet CANAL+ SUPER SPORT (" + ", ".join(CANAL_PLUS_SUPER_SPORT[:6]) + " i inne)"
        + (": do M i L – 6 miesięcy gratis, potem 63,89 zł netto (69 zł brutto); w ofercie dodaj „" + SPORT_NAME + "”"
           if plan in ("M", "L") else " – tylko do pakietów M i L"),
    )


SPORT_NAME = "Magenta TV dodatek CANAL+ SUPER SPORT"


def sport_problem(products):
    """Dodatek CANAL+ SUPER SPORT jest tylko do Magenta TV M albo L (regulamin T-Mobile dla firm).
    Zwraca komunikat błędu albo pusty tekst."""
    import re

    names = [p.name for p in products]
    if not any(re.search(r"canal\+?\s*super\s*sport", n, re.I) for n in names):
        return ""
    tv_ml = re.compile(r"^\s*magenta\s+tv\s+(m|l)(\s|$)", re.I)
    if any(tv_ml.match(n) for n in names):
        return ""
    return "Dodatek CANAL+ SUPER SPORT można dodać tylko do Magenta TV M albo L – dodaj też pakiet TV."


def sport_info():
    return features(
        "Dodatek tylko do Magenta TV M albo L (do S się nie da)",
        "Przez pierwsze 6 miesięcy gratis, potem 63,89 zł netto (69 zł brutto) miesięcznie",
        "Kanały: " + ", ".join(CANAL_PLUS_SUPER_SPORT),
    )


def tv(channels, plan_l):
    points = [f"Liczba kanałów: {channels}", "Dostępność na 3 urządzeniach"]
    if plan_l:
        points.append("Pakiet L przez 1 miesiąc")
    return features(*points, "Udostępnienie dekodera", "Wideo na żądanie")


D = Decimal
NONE = None   # brak promocji (telewizja)
# Jedyna promocja światłowodu (potwierdzone 09.11.2026): 12 miesięcy po 10 zł, od 13. miesiąca cena standardowa.
# „6 miesięcy za 0 zł” jest tylko na numery, „12 miesięcy za 50 zł” na światłowód już nie ma.
FIBER_PROMO = "12 miesięcy za 10 zł"


FIBER_HOME_EXTRA = D("10")   # dom (SFH) jest o 10 zł droższy – także w miesiącach promocji (20 zł)
# Kolejny numer w S–VIP kosztuje 25 zł (Kontrakt Dodatkowy); 15 zł to tańszy numer JUMP proFirma XS. W ofercie
# (wzornik 11.6) jest zdanie „Każdy kolejny numer można dobrać w dalszym czasie za 15/25 zł” – stąd ta cena.
EXTRA_LOW = D("15")
TV_PROMO = "6 miesięcy gratis"


def fiber_extra(home):
    return {"promo_label": FIBER_PROMO, "promo_months": 12, "promo_month_price": D("10") + (FIBER_HOME_EXTRA if home else 0),
            "info": fiber_info(home), "promos": []}


def mobile_extra(speed, eu_minutes, price=None, promo_price=None):
    return {"info": mobile_info(speed, eu_minutes, price, promo_price), "extra_price_low": EXTRA_LOW}


def tv_extra(plan):
    more = {"info": tv_info(plan)}
    if plan in ("M", "L"):   # wzornik 11.6: oferta promocyjna – M i L gratis przez pierwsze 6 miesięcy
        more.update(promo_label=TV_PROMO, promo_months=6, promo_month_price=D("0"))
    return more

# nazwa, cena netto 1. numeru / sztuki, cena po promocji, każdy kolejny numer, punkty oferty, dodatki:
# inna promocja niż „6 miesięcy gratis” (promo_label, promo_months, promo_month_price), inne promocje
# do wyboru (promos) i ściąga dla agenta (info).
# Kolejny numer = 0 → zwykły produkt: cena × ilość (np. 2 łącza, 2 pakiety TV).
STANDARD_TARIFFS = (
    # Komórkowe – przeniesienie numerów
    ("S", D("45"), D("50"), D("25"),
     mobile("50 GB przez pierwsze 3 miesiące, następnie 40 GB (internet współdzielony)", "40 GB"),
     mobile_extra("150 Mb/s", 50, D("45"), D("50"))),
    # M100 z promocją 65 zł jak we wzornikach 3.0 i 11.0 (11.6 / 11.7 miały 55 – pomyłka, potwierdzone 29.11.2026:
    # w każdej innej taryfie cena z promocją jest wyższa niż bez niej)
    ("M100", D("55"), D("65"), D("25"), mobile("100 GB (internet współdzielony)", "100 GB"),
     mobile_extra("150 Mb/s", 50, D("55"), D("65"))),
    ("M", D("70"), D("85"), D("25"), mobile("Bez limitu", "Bez limitu"), mobile_extra("150 Mb/s", 100, D("70"), D("85"))),
    ("L", D("85"), D("105"), D("25"), mobile("Bez limitu", "Bez limitu"), mobile_extra("300 Mb/s", 200, D("85"), D("105"))),
    ("VIP", D("105"), D("140"), D("25"), mobile("Bez limitu", "Bez limitu"), mobile_extra("bez limitu", 500, D("105"), D("140"))),
    # Sam numer głosowy (Kontrakt Podstawowy + kolejne Kontrakty Dodatkowe) i najtańszy numer – z maila po szkoleniu
    ("Kontrakt Podstawowy", D("40"), D("40"), D("25"), kp_features(),
     {"promo_label": "6 miesięcy za 0 zł", "promo_months": 6, "promo_month_price": D("0"), "info": kp_info()}),
    ("JUMP proFirma XS", D("15"), NONE, D("15"), jump_features(),
     {"info": features("Najtańszy numer: 15 zł netto, umowa na 24 miesiące",
                       "Po wyczerpaniu limitu w UE: 7,48 zł netto za 1 GB")}),
    # Magenta Światłowód Biznes (umowa na 24 miesiące) – cena zależy od zabudowy: blok (MFH) albo dom (SFH)
    # (wzornik 11.6: blok 55 / 75 / 110, dom 65 / 85 / 120)
    ("Światłowód M – blok", D("55"), D("55"), D("0"), fiber("do 300 Mb/s"), fiber_extra(False)),
    ("Światłowód M – dom", D("65"), D("65"), D("0"), fiber("do 300 Mb/s"), fiber_extra(True)),
    ("Światłowód L – blok", D("75"), D("75"), D("0"), fiber("do 600 Mb/s"), fiber_extra(False)),
    ("Światłowód L – dom", D("85"), D("85"), D("0"), fiber("do 600 Mb/s"), fiber_extra(True)),
    ("Światłowód VIP – blok", D("110"), D("110"), D("0"), fiber("do 900 Mb/s"), fiber_extra(False)),
    ("Światłowód VIP – dom", D("120"), D("120"), D("0"), fiber("do 900 Mb/s"), fiber_extra(True)),
    # Magenta TV – ceny netto z rabatami (brutto z VAT 8%: 20 / 50 / 80 zł)
    # liczby kanałów jak na t-mobile.pl (lista z 1.07.2026); wzornik 11.0 miał jeszcze 85 / 147 / 193
    # (wzornik 11.6: M i L w ofercie promocyjnej 6 miesięcy gratis, potem cena z cennika)
    ("Magenta TV S", D("18.52"), NONE, D("0"), tv(CHANNEL_COUNTS["S"], True), tv_extra("S")),
    ("Magenta TV M", D("46.30"), D("46.30"), D("0"), tv(CHANNEL_COUNTS["M"], True), tv_extra("M")),
    ("Magenta TV L", D("74.07"), D("74.07"), D("0"), tv(CHANNEL_COUNTS["L"], False), tv_extra("L")),
    # dodatek do M i L: 6 miesięcy gratis, potem 63,89 zł netto (69 zł brutto)
    (SPORT_NAME, D("63.89"), D("63.89"), D("0"),
     features("Pakiet CANAL+ SUPER SPORT (dodatek do Magenta TV M albo L)",
              "Przez pierwsze 6 miesięcy gratis, potem 63,89 zł netto (69 zł brutto)"),
     {"promo_label": TV_PROMO, "promo_months": 6, "promo_month_price": D("0"), "info": sport_info()}),
)



def tariff_defaults(order, price, promo, extra, points, more=None):
    more = more or {}
    return {"price": price, "promo_price": promo, "extra_price": extra, "features": points,
            "unit": "mies.", "sort_order": order, "is_active": True,
            "promo_label": more.get("promo_label", ""), "promo_months": more.get("promo_months"),
            "promo_month_price": more.get("promo_month_price", Decimal("0")), "info": more.get("info", ""),
            "promos": more.get("promos", []), "extra_price_low": more.get("extra_price_low")}


def clean_promos(value):
    """Sprawdza listę „innych promocji” (z API albo z pliku): [{"label", "months", "month_price", "price"}]."""
    from decimal import InvalidOperation

    if value in (None, ""):
        return []
    if not isinstance(value, list) or len(value) > 6:
        raise ValueError("Inne promocje: najwyżej 6 pozycji.")
    out = []
    for raw in value:
        if not isinstance(raw, dict):
            raise ValueError("Inne promocje: zły format.")
        label = str(raw.get("label") or "").strip()[:80]
        if not label:
            raise ValueError("Inne promocje: każda promocja musi mieć nazwę.")
        try:
            months = int(str(raw.get("months") or 0).strip())
            month_price = Decimal(str(raw.get("month_price") or 0).replace(",", ".").replace("zł", "").strip()).quantize(Decimal("0.01"))
            price = Decimal(str(raw.get("price")).replace(",", ".").replace("zł", "").strip()).quantize(Decimal("0.01"))
        except (TypeError, ValueError, InvalidOperation):
            raise ValueError(f"Promocja „{label}”: miesiące i ceny muszą być liczbami.")
        if not 0 <= months <= 60 or month_price < 0 or price < 0:
            raise ValueError(f"Promocja „{label}”: miesiące 0–60, ceny nie mogą być ujemne.")
        out.append({"label": label, "months": months, "month_price": str(month_price), "price": str(price)})
    return out


def promos_to_text(promos):
    """Do pliku Excela: jedna promocja w linii „nazwa; miesiące; cena w miesiącach; cena potem”."""
    return chr(10).join(f"{p['label']}; {p['months']}; {p['month_price']}; {p['price']}" for p in clean_promos(promos))


def promos_from_text(text):
    rows = []
    for line in str(text or "").splitlines():
        if not line.strip():
            continue
        parts = [x.strip() for x in line.split(";")]
        if len(parts) != 4:
            raise ValueError(f"Inne promocje: „{line.strip()}” – wpisz „nazwa; miesiące; cena w miesiącach; cena potem”.")
        rows.append({"label": parts[0], "months": parts[1] or 0, "month_price": parts[2] or 0, "price": parts[3]})
    return clean_promos(rows)


# ---------------------------------------------------------------- plik Excela z taryfami
# Jeden wiersz = jedna taryfa. Ten sam układ ma eksport i import, więc najprościej:
# „Pobierz plik taryf” → zmień ceny w Excelu → „Wgraj plik taryf”.
TARIFF_COLUMNS = (
    ("name", "Nazwa"),
    ("price", "Cena 1. numeru (zł netto)"),
    ("promo_price", "Cena z promocją (zł netto)"),
    ("extra_price", "Każdy kolejny numer (zł)"),
    ("unit", "Jednostka"),
    ("features", "Co zawiera (punkty oferty, każdy w nowej linii)"),
    ("description", "Opis"),
    ("is_active", "Do sprzedaży (tak/nie)"),
    ("sort_order", "Kolejność"),
    ("promo_label", "Nazwa promocji (puste = z ustawień)"),
    ("promo_months", "Miesiące promocji"),
    ("promo_month_price", "Cena w miesiącach promocji (zł netto)"),
    ("info", "Informacje dla agenta (np. lista kanałów)"),
    ("promos", "Inne promocje (nazwa; miesiące; cena w miesiącach; cena potem)"),
    ("extra_price_low", "Kolejny numer – tańsza opcja (zł, puste = brak)"),
)
MAX_TARIFF_FILE_BYTES = 1024 * 1024


class TariffFileError(Exception):
    """Pliku nie da się wczytać (zły format, brak kolumny „Nazwa”)."""


def _plain(text):
    import unicodedata

    text = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode().lower()
    return "".join(ch for ch in text if ch.isalnum())


def tariffs_to_xlsx(products):
    """Plik .xlsx z taryfami (bytes) – do zapisania u siebie i wgrania na innym serwerze."""
    import io

    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font

    wb = Workbook()
    ws = wb.active
    ws.title = "Taryfy"
    ws.append([label for _, label in TARIFF_COLUMNS])
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for p in products:
        ws.append([
            p.name, float(p.price), float(p.promo_price) if p.promo_price is not None else None,
            float(p.extra_price), p.unit, p.features, p.description, "tak" if p.is_active else "nie", p.sort_order,
            p.promo_label, p.promo_months, float(p.promo_month_price), p.info, promos_to_text(p.promos),
            float(p.extra_price_low) if p.extra_price_low is not None else None,
        ])
    for letter, width in zip("ABCDEFGHIJKLMNO", (14, 14, 14, 14, 10, 60, 30, 12, 10, 22, 12, 14, 60, 50, 16)):
        ws.column_dimensions[letter].width = width
    for row in ws.iter_rows(min_row=2):
        for index in (5, 12, 13):   # punkty oferty i ściąga dla agenta: tekst w kilku liniach
            row[index].alignment = Alignment(wrap_text=True, vertical="top")
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def _money(value, label, row_no, required=False):
    from decimal import Decimal, InvalidOperation

    if value is None or str(value).strip() == "":
        if required:
            raise ValueError(f"wiersz {row_no}: brak „{label}”")
        return None
    try:
        amount = Decimal(str(value).replace("zł", "").replace(" ", "").replace(",", ".")).quantize(Decimal("0.01"))
    except InvalidOperation:
        raise ValueError(f"wiersz {row_no}: „{label}” to nie kwota ({value})")
    if amount < 0:
        raise ValueError(f"wiersz {row_no}: „{label}” nie może być ujemna")
    return amount


def import_tariffs(uploaded_file):
    """Wgrywa taryfy z pliku .xlsx: taryfa o tej samej nazwie jest aktualizowana, nowa – dodawana.

    Taryf, których nie ma w pliku, nie usuwamy (historia sprzedaży zostaje). Zwraca
    {"created": [...], "updated": [...], "errors": [...]}. Błędny wiersz jest pomijany.
    """
    from zipfile import BadZipFile

    from django.db import transaction
    from openpyxl import load_workbook
    from openpyxl.utils.exceptions import InvalidFileException

    if uploaded_file.size > MAX_TARIFF_FILE_BYTES:
        raise TariffFileError("Plik jest za duży (max 1 MB).")
    try:
        rows = load_workbook(uploaded_file, read_only=True, data_only=True).worksheets[0].iter_rows(values_only=True)
    except (BadZipFile, InvalidFileException, KeyError, IndexError, OSError, ValueError):
        raise TariffFileError("Nie udało się odczytać pliku. Wgraj plik .xlsx (np. pobrany przyciskiem „Pobierz plik taryf”).")
    header = next(rows, None) or ()
    keys = {_plain(label): field for field, label in TARIFF_COLUMNS}
    # krótsze nagłówki też pasują: „Cena”, „Promocja”, „Kolejny numer”, „Punkty”
    keys.update({"cena": "price", "promocja": "promo_price", "cenazpromocja": "promo_price",
                 "kolejnynumer": "extra_price", "punkty": "features", "cozawiera": "features",
                 "dosprzedazy": "is_active", "aktywna": "is_active", "kolejnosc": "sort_order"})
    columns = {}
    for index, title in enumerate(header):
        field = keys.get(_plain(title))
        if field and field not in columns:
            columns[field] = index
    if "name" not in columns or "price" not in columns:
        raise TariffFileError("Pierwszy wiersz pliku musi mieć nagłówki – co najmniej „Nazwa” i „Cena 1. numeru (zł netto)”.")

    result = {"created": [], "updated": [], "errors": []}
    with transaction.atomic():
        for row_no, row in enumerate(rows, start=2):
            get = lambda f: row[columns[f]] if f in columns and columns[f] < len(row) else None  # noqa: E731
            name = str(get("name") or "").strip()
            if not name:
                continue
            try:
                if len(name) > 120:
                    raise ValueError(f"wiersz {row_no}: nazwa jest za długa (max 120 znaków)")
                data = {"price": _money(get("price"), "Cena 1. numeru", row_no, required=True)}
                if "promo_price" in columns:
                    data["promo_price"] = _money(get("promo_price"), "Cena z promocją", row_no)
                if "extra_price" in columns:
                    data["extra_price"] = _money(get("extra_price"), "Każdy kolejny numer", row_no) or 0
                if "promo_month_price" in columns:
                    data["promo_month_price"] = _money(get("promo_month_price"), "Cena w miesiącach promocji", row_no) or 0
                if "promo_months" in columns:
                    raw = get("promo_months")
                    try:
                        data["promo_months"] = None if raw in (None, "") else max(0, min(60, int(float(raw))))
                    except ValueError:
                        raise ValueError(f"wiersz {row_no}: „Miesiące promocji” to nie liczba")
                for field, limit in (("unit", 20), ("features", 2000), ("description", 500),
                                     ("promo_label", 80), ("info", 4000)):
                    if field in columns:
                        data[field] = str(get(field) or "").strip()[:limit]
                if "promos" in columns:
                    data["promos"] = promos_from_text(get("promos"))
                if "extra_price_low" in columns:
                    data["extra_price_low"] = _money(get("extra_price_low"), "Kolejny numer – tańsza opcja", row_no)
                if data.get("unit") == "":
                    data["unit"] = "mies."
                if "is_active" in columns and get("is_active") is not None:
                    data["is_active"] = _plain(get("is_active")) not in ("nie", "no", "0", "false", "n")
                if "sort_order" in columns and get("sort_order") not in (None, ""):
                    try:
                        data["sort_order"] = max(0, min(32767, int(float(get("sort_order")))))
                    except ValueError:
                        raise ValueError(f"wiersz {row_no}: „Kolejność” to nie liczba")
            except ValueError as exc:
                result["errors"].append(str(exc))
                continue
            _, created = Product.objects.update_or_create(name=name, defaults=data)
            result["created" if created else "updated"].append(name)
    return result


def load_standard_tariffs(overwrite=False):
    """Dodaje brakujące taryfy z wzornika. Zwraca (dodane, zaktualizowane) – listy nazw.

    Bez `overwrite` istniejąca taryfa o tej samej nazwie zostaje bez zmian (np. z cenami
    poprawionymi przez managera); z `overwrite` dostaje z powrotem ceny z wzornika.
    """
    created, updated = [], []
    for order, (name, price, promo, extra, points, more) in enumerate(STANDARD_TARIFFS, start=1):
        defaults = tariff_defaults(order, price, promo, extra, points, more)
        if overwrite:
            _, was_created = Product.objects.update_or_create(name=name, defaults=defaults)
            (created if was_created else updated).append(name)
        else:
            product, was_created = Product.objects.get_or_create(name=name, defaults=defaults)
            if was_created:
                created.append(name)
            elif not product.is_active:
                # wyłączona (np. po „Wyczyść wszystkie”) wraca do sprzedaży z cenami z wzornika
                Product.objects.filter(pk=product.pk).update(**defaults)
                created.append(name)
            else:
                # taryfa z wcześniejszej wersji: uzupełniamy tylko puste pola (ceny managera zostają)
                fill = {f: defaults[f] for f in ("info", "promos") if defaults[f] and not getattr(product, f)}
                if product.extra_price_low is None and defaults["extra_price_low"] is not None:
                    fill["extra_price_low"] = defaults["extra_price_low"]
                if product.promo_price is None and defaults["promo_price"] is not None:   # brak promocji = dodajemy z wzornika
                    fill.update({f: defaults[f] for f in ("promo_price", "promo_label", "promo_months", "promo_month_price")})
                if fill:
                    Product.objects.filter(pk=product.pk).update(**fill)
                    updated.append(name)
    return created, updated
