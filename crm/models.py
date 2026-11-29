from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models

from decimal import Decimal

# kolejny numer z prędkością jak numer główny (zamiast 30 Mb/s) kosztuje o 10 zł więcej (wzornik 11.7)
FAST_EXTRA = Decimal("10")


class Product(models.Model):
    name = models.CharField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    # Cena jednostkowa z katalogu (ustawia manager). Przy sprzedaży cena jest kopiowana do
    # SaleItem, więc późniejsza zmiana ceny nie zmienia wartości dawnych sprzedaży.
    price = models.DecimalField(
        "cena jednostkowa (zł)",
        max_digits=10,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    unit = models.CharField("jednostka", max_length=20, default="szt.")
    # Taryfy (abonamenty): cena pierwszego numeru z promocją i dopłata za każdy kolejny numer.
    # Zwykły produkt ma extra_price = 0 i wtedy wartość = cena × ilość.
    promo_price = models.DecimalField(
        "cena z promocją (zł)", max_digits=10, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0)],
    )
    extra_price = models.DecimalField(
        "każdy kolejny numer (zł)", max_digits=10, decimal_places=2, default=0,
        validators=[MinValueValidator(0)],
    )
    # Tańsza cena kolejnego numeru do wyboru w ofercie (wzornik 11.6: 25 zł albo 15 zł). Puste = tylko extra_price.
    extra_price_low = models.DecimalField(
        "kolejny numer – tańsza opcja (zł)", max_digits=10, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0)],
    )
    # Punkty oferty, po jednym w linii (trafiają do treści oferty dla klienta)
    features = models.TextField("co zawiera (punkty oferty)", blank=True)
    # Promocja tej taryfy. Puste pola = ustawienia z „Ustawienia i oferty” (np. „6 miesięcy gratis”).
    # Przez `promo_months` miesięcy klient płaci `promo_month_price`, potem `promo_price` (np. światłowód:
    # 12 miesięcy po 50 zł, od 13. miesiąca 85 zł).
    promo_label = models.CharField("nazwa promocji", max_length=80, blank=True)
    promo_months = models.PositiveSmallIntegerField("miesiące promocji", null=True, blank=True)
    promo_month_price = models.DecimalField(
        "cena w miesiącach promocji (zł)", max_digits=10, decimal_places=2, default=0,
        validators=[MinValueValidator(0)],
    )
    # Inne promocje do wyboru (np. światłowód: „6 miesięcy za 0 zł” albo „12 miesięcy za 10 zł”):
    # lista {"label", "months", "month_price", "price"} – przez `months` miesięcy `month_price`, potem `price`.
    promos = models.JSONField("inne promocje", default=list, blank=True)
    # Ściąga dla agenta (np. lista kanałów TV): widać ją w „Dzwonieniu”, nie trafia do oferty
    info = models.TextField("informacje dla agenta", blank=True)
    sort_order = models.PositiveSmallIntegerField("kolejność", default=100)

    def promo_choices(self, default_label=""):
        """Wszystkie promocje taryfy: najpierw główna (pola promo_*), potem `promos`.

        Każda: {"label", "months", "month_price", "price"} (Decimal). Pusta lista = taryfa bez promocji (np. TV).
        """
        import re
        from decimal import Decimal, InvalidOperation

        out = []
        if self.promo_price is not None:
            label = (self.promo_label or default_label or "").strip()
            months = self.promo_months
            if months is None:
                found = re.match(r"\s*(\d+)", label)
                months = int(found.group(1)) if found else 0
            out.append({"label": label, "months": int(months), "month_price": self.promo_month_price or Decimal("0"),
                        "price": self.promo_price})
        for raw in self.promos if isinstance(self.promos, list) else []:
            try:
                out.append({"label": str(raw.get("label") or "").strip()[:80], "months": max(0, min(60, int(raw.get("months") or 0))),
                            "month_price": Decimal(str(raw.get("month_price") or 0)), "price": Decimal(str(raw["price"]))})
            except (AttributeError, KeyError, TypeError, ValueError, InvalidOperation):
                continue   # zły wpis (np. ręcznie poprawiony plik) pomijamy
        return out

    def promo_choice(self, option=0, default_label=""):
        """Wybrana promocja (numer z listy promo_choices; zły numer = pierwsza) albo None."""
        choices = self.promo_choices(default_label)
        if not choices:
            return None
        option = int(option or 0)
        return choices[option] if 0 <= option < len(choices) else choices[0]

    def extra_for(self, low=False, fast=False):
        """Cena każdego kolejnego numeru: zwykła albo tańsza opcja (gdy taryfa ją ma i agent ją wybrał).
        fast = kolejne numery z prędkością jak numer główny zamiast 30 Mb/s: +10 zł za numer (wzornik 11.7)."""
        price = self.extra_price_low if low and self.extra_price and self.extra_price_low is not None else self.extra_price
        if fast and self.extra_price:
            price += FAST_EXTRA
        return price

    def monthly_total(self, quantity=1, promo=False, option=0, low=False, fast=False):
        """Wartość miesięczna: pierwszy numer (z promocją albo bez) + kolejne numery po extra_price."""
        quantity = max(int(quantity or 1), 1)
        choice = self.promo_choice(option) if promo else None
        first = choice["price"] if choice else self.price
        if self.extra_price:
            return first + (quantity - 1) * self.extra_for(low, fast)
        return first * quantity

    def promo_months_total(self, quantity=1, option=0, low=False, fast=False):
        """Opłata miesięczna w miesiącach promocji. Taryfa komórkowa: promocja dotyczy tylko numeru głównego
        (pierwszego), kolejne numery płacą od początku (wzornik 11.6); inne usługi: cena promocyjna × ilość."""
        from decimal import Decimal

        quantity = max(int(quantity or 1), 1)
        choice = self.promo_choice(option)
        month_price = choice["month_price"] if choice else Decimal("0")
        if self.extra_price:
            return month_price + (quantity - 1) * self.extra_for(low, fast)
        return month_price * quantity

    class Meta:
        verbose_name = "Produkt"
        verbose_name_plural = "Produkty"
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name


class Company(models.Model):
    name = models.CharField(max_length=200)
    nip = models.CharField(
        max_length=10,
        blank=True,
        db_index=True,
        validators=[RegexValidator(r"^\d{10}$", "NIP musi mieć dokładnie 10 cyfr.")],
    )
    krs = models.CharField(
        max_length=10,
        blank=True,
        db_index=True,
        validators=[RegexValidator(r"^\d{10}$", "KRS musi mieć dokładnie 10 cyfr.")],
    )
    regon = models.CharField(
        max_length=14,
        blank=True,
        validators=[RegexValidator(r"^(\d{9}|\d{14})$", "REGON ma 9 lub 14 cyfr.")],
    )
    # Adres z rejestru (CEIDG/KRS): ulica z numerem w jednym polu, np. „ul. Lipowa 5/2”
    street = models.CharField("ulica i numer", max_length=200, blank=True)
    postal_code = models.CharField("kod pocztowy", max_length=10, blank=True)
    city = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Firma"
        verbose_name_plural = "Firmy"
        ordering = ["name"]

    def __str__(self):
        return self.name


class LeadBatch(models.Model):
    """Paczka leadów, np. jeden import z pliku Excel/CSV (jedna 'baza')."""

    name = models.CharField(max_length=150, unique=True)
    source_file_name = models.CharField(max_length=255, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="lead_batches",
    )
    # Baza przypisana jednemu agentowi (jak „własny Excel”): tylko on losuje z niej leady.
    # Puste = wspólna pula dla wszystkich.
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_batches",
        verbose_name="przypisana agentowi",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Baza leadów"
        verbose_name_plural = "Bazy leadów"
        ordering = ["-created_at"]

    def __str__(self):
        return self.name


PORTING_MONTHS_BEFORE_END = 12   # numer przenosimy najwcześniej 12 miesięcy przed końcem umowy


def porting_from(contract_end):
    """Umowa do końca miesiąca `contract_end` → 1. dzień miesiąca, od którego można przenosić numery.

    Umowa do marca 2027 (do 31.03.2027) → od 1.04.2026 zostaje mniej niż 12 miesięcy.
    """
    if not contract_end:
        return None
    month = contract_end.year * 12 + contract_end.month - 1 - PORTING_MONTHS_BEFORE_END + 1
    return contract_end.replace(year=month // 12, month=month % 12 + 1, day=1)


class Lead(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "Nowy"
        CALLBACK = "callback", "Do oddzwonienia"
        INTERESTED = "interested", "Zainteresowany"
        OFFER = "offer", "Oferta wysłana"
        WON = "won", "Sprzedany"
        LOST = "lost", "Bez sprzedaży"
        DO_NOT_CALL = "do_not_call", "Nie dzwonić"
        UNREACHABLE = "unreachable", "Nieosiągalny"

    batch = models.ForeignKey(
        LeadBatch,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="leads",
    )
    company = models.ForeignKey(
        Company,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="leads",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="leads",
    )
    # owner = None oznacza, że lead jest w puli (nikt go nie prowadzi)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="leads",
    )
    # Osoba kontaktowa jest opcjonalna: w bazach z CEIDG zwykle znamy tylko firmę
    contact_name = models.CharField("osoba kontaktowa", max_length=150, blank=True)
    phone = models.CharField(max_length=30, db_index=True)
    phone_alt = models.CharField("dodatkowy telefon", max_length=30, blank=True)
    email = models.EmailField(blank=True)
    # Obecna sieć klienta (kody z OPERATORS, po przecinku, np. „play,orange”)
    operators = models.CharField("obecny operator", max_length=60, blank=True)
    # Do kiedy klient ma umowę u obecnego operatora: zawsze 1. dzień miesiąca = „do końca tego miesiąca”
    # (klienci pamiętają miesiąc, nie dzień). Numer można przenieść najwcześniej 12 miesięcy przed końcem.
    contract_end = models.DateField("umowa u obecnego operatora do", null=True, blank=True)
    contract_open_ended = models.BooleanField("umowa bez terminu", default=False)
    # Stałe informacje o kliencie (nie wpis w historii): np. „ma 5 numerów w Play, umowa do marca”
    client_comment = models.TextField("informacje o kliencie", blank=True)
    # Kto i kiedy ostatnio zmienił te informacje (widać przy polu, np. „Anna, dziś 14:20”)
    client_comment_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        verbose_name="informacje zmienił",
    )
    client_comment_at = models.DateTimeField("informacje zmienione", null=True, blank=True)
    # Czy klient wie, skąd dzwonimy (przedstawiliśmy ofertę T-Mobile), czy tylko umówiliśmy termin
    knows_caller = models.BooleanField("wie, skąd dzwonimy", default=False)
    # „Słabe” oddzwonienie: klient tylko rzucił „proszę zadzwonić później” (krótka rozmowa, bez oferty),
    # a w umówionym terminie nie odebrał – wraca jak zwykła ponowna próba (ustawia CRM sam)
    callback_weak = models.BooleanField("oddzwonienie bez rozmowy o ofercie", default=False)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.NEW,
        db_index=True,
    )
    value = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    next_contact_at = models.DateTimeField(null=True, blank=True, db_index=True)
    next_contact_note = models.CharField(max_length=255, blank=True)
    # Termin, który klient sam wskazał (oddzwonienie / zainteresowany). Zostaje, gdy agent
    # nie dodzwoni się w terminie i system przesuwa ponowną próbę, żeby było widać, o co chodziło.
    agreed_contact_at = models.DateTimeField(null=True, blank=True)
    # Ile razy z rzędu nie odebrał, gdy był umówiony kontakt (zerowane po rozmowie)
    missed_calls = models.PositiveIntegerField(default=0)
    attempts_count = models.PositiveIntegerField(default=0)
    claimed_at = models.DateTimeField(null=True, blank=True)
    last_activity_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Lead"
        verbose_name_plural = "Leady"
        ordering = ["next_contact_at", "-created_at"]

    def __str__(self):
        return f"{self.display_name} ({self.phone})"

    @property
    def display_name(self):
        """Najważniejsza nazwa leada: firma, a gdy jej brak osoba kontaktowa albo numer."""
        if self.company_id and self.company.name:
            return self.company.name
        return self.contact_name or self.phone

    @property
    def porting_from(self):
        """Pierwszy dzień, od którego wolno przenieść numery: 12 miesięcy przed końcem umowy (None = nie wiadomo)."""
        if self.contract_open_ended:
            return None
        return porting_from(self.contract_end)

    def clean(self):
        # Zasada: lead do oddzwonienia musi mieć termin (sprawa jest opcjonalna)
        if self.status == self.Status.CALLBACK and not self.next_contact_at:
            raise ValidationError("Status 'Do oddzwonienia' wymaga terminu.")


class Activity(models.Model):
    class Outcome(models.TextChoices):
        NO_ANSWER = "no_answer", "Nie odebrał"
        CALLBACK = "callback", "Prosił o oddzwonienie"
        INTERESTED = "interested", "Zainteresowany"
        SOLD = "sold", "Sprzedane"
        REFUSED = "refused", "Odmowa"
        WRONG_NUMBER = "wrong_number", "Zły numer"
        NOTE = "note", "Notatka"
        # Rozmowa, po której wysłano ofertę (szczegóły w Offer); lead czeka na decyzję klienta
        OFFER = "offer", "Wysłana oferta"
        # Agent odrzuca leada bez dzwonienia (np. firma już nie istnieje); powód w skip_reason
        SKIPPED = "skipped", "Pominięty bez dzwonienia"

    class SkipReason(models.TextChoices):
        CLOSED = "closed", "Firma nie istnieje / zawieszona"
        HAS_TMOBILE = "has_tmobile", "Już jest w T-Mobile"
        NO_PHONE = "no_phone", "Brak numeru / numer stacjonarny"
        DUPLICATE = "duplicate", "Duplikat"
        OTHER = "other", "Inny powód"

    lead = models.ForeignKey(
        Lead,
        on_delete=models.CASCADE,
        related_name="activities",
    )
    agent = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="activities",
    )
    outcome = models.CharField(max_length=20, choices=Outcome.choices)
    # Powód pominięcia: tekst przycisku z listy managera (crm/phrases.py → skip_never / skip_lost);
    # starsze wpisy mają kody z SkipReason (closed, has_tmobile, …)
    skip_reason = models.CharField("powód pominięcia", max_length=60, blank=True)
    note = models.TextField(blank=True)
    # Ile sekund trwała rozmowa (wypełnia aplikacja dialera z rejestru połączeń telefonu; puste = nie wiadomo).
    # Z tego liczymy minuty rozmów na godzinę (cel managera: min. 15 min na godzinę pracy).
    call_seconds = models.PositiveIntegerField("czas rozmowy (s)", null=True, blank=True)
    # Na kiedy był zaplanowany ten kontakt (termin leada w chwili rozmowy) i na kiedy ustawiono
    # kolejny. Razem z created_at pokazują w historii: „miał być o 12:00, zadzwoniono 12:10,
    # następna próba o 13:10”.
    planned_at = models.DateTimeField(null=True, blank=True)
    rescheduled_to = models.DateTimeField(null=True, blank=True)
    # Stan leada sprzed tego wpisu: pozwala cofnąć ostatni zapis tuż po pomyłce (patrz services.undo_activity)
    undo_state = models.JSONField(null=True, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Aktywność"
        verbose_name_plural = "Aktywności"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.lead} - {self.get_outcome_display()}"


# Wpisy, które nie są telefonem (nie liczą się jako próba ani rozmowa w statystykach)
NON_CALL_OUTCOMES = (Activity.Outcome.NOTE, Activity.Outcome.SKIPPED)

# Sieci, z których przenosimy klientów (kod, nazwa); kolejność = kolejność przycisków w karcie leada
OPERATORS = (
    ("play", "Play"),
    ("orange", "Orange"),
    ("plus", "Plus"),
    ("tmobile", "T-Mobile"),
    ("other", "Inna sieć"),
)
OPERATOR_CODES = tuple(code for code, _ in OPERATORS)


class SaleItem(models.Model):
    """Jedna pozycja sprzedaży: co i ile sprzedano w rozmowie z wynikiem „Sprzedane”.

    Nazwa, jednostka i cena są kopiowane z katalogu w chwili sprzedaży (zmiana ceny albo
    nazwy produktu później nie przepisuje historii), a `total` = ilość × cena jednostkowa.
    Data i agent sprzedaży to data i agent rozmowy (`activity`); usunięcie rozmowy
    (np. cofnięcie zapisu) usuwa też jej pozycje.
    """

    activity = models.ForeignKey(
        Activity,
        on_delete=models.CASCADE,
        related_name="sale_items",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sale_items",
    )
    product_name = models.CharField(max_length=120)
    unit = models.CharField(max_length=20, blank=True)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    total = models.DecimalField(max_digits=14, decimal_places=2)
    # Taryfy: na ile miesięcy umowa i ile wynosi prowizja (zobowiązanie × mnożnik z ustawień ofert)
    term_months = models.PositiveSmallIntegerField("okres umowy (mies.)", null=True, blank=True)
    promo = models.BooleanField("z promocją", default=False)
    promo_label = models.CharField("nazwa promocji", max_length=80, blank=True)
    commission = models.DecimalField("prowizja (zł)", max_digits=14, decimal_places=2, default=0)

    class Meta:
        verbose_name = "Pozycja sprzedaży"
        verbose_name_plural = "Pozycje sprzedaży"
        ordering = ["id"]

    def __str__(self):
        return f"{self.product_name} × {self.quantity} = {self.total}"


class LeadAssignment(models.Model):
    """Historia przypisań leada: kto go prowadził i dlaczego się zmienił."""

    lead = models.ForeignKey(
        Lead,
        on_delete=models.CASCADE,
        related_name="assignments",
    )
    from_agent = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assignments_from",
    )
    to_agent = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assignments_to",
    )
    reason = models.CharField(max_length=255, blank=True)
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Przypisanie leada"
        verbose_name_plural = "Przypisania leadów"
        ordering = ["-assigned_at"]

    def __str__(self):
        return f"{self.lead}: {self.from_agent} -> {self.to_agent}"


class AgentProfile(models.Model):
    """Ustawienia agenta nadawane przez managera (na razie: podgląd wyników zespołu)."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="agent_profile",
    )
    can_view_team_stats = models.BooleanField(
        "może widzieć wyniki innych agentów",
        default=True,
        help_text="Odznacz, aby ukryć ranking i statystyki innych agentów przed tym agentem.",
    )
    show_in_ranking = models.BooleanField(
        "pokazuj w rankingu",
        default=True,
        help_text="Dotyczy managerów (agenci są w rankingu zawsze): odznacz, gdy manager nie dzwoni.",
    )
    must_change_password = models.BooleanField(
        "musi ustawić nowe hasło",
        default=False,
        help_text="Włączane po założeniu konta lub resecie hasła przez managera; zdejmowane po zmianie hasła przez użytkownika.",
    )
    # Puste = cel całego zespołu (Ustawienia i oferty → „Cel minut rozmów”)
    goal_minutes_per_hour = models.PositiveSmallIntegerField(
        "minut rozmów na godzinę pracy (cel)",
        null=True,
        blank=True,
        default=None,
        validators=[MinValueValidator(1), MaxValueValidator(60)],
        help_text="Własny cel tej osoby; puste = cel zespołu ustawiony przez managera (domyślnie 15).",
    )
    # „Wyłącz dzwonienie przez telefon” (np. agent jest w domu, a telefon z dialerem został w pracy):
    # parowanie zostaje, ale CRM nie wysyła numerów do wybrania (SMS-y z przypomnieniem dalej idą)
    dialer_paused = models.BooleanField("dzwonienie przez telefon wyłączone", default=False)
    # „Wyślij na mój telefon”: prywatny numer agenta (SMS idzie z telefonu z dialerem)
    private_phone = models.CharField("mój prywatny numer", max_length=30, blank=True)
    avatar = models.TextField(
        "zdjęcie profilowe",
        blank=True,
        help_text="Małe zdjęcie jako data URL (przeglądarka zmniejsza je przed wysłaniem).",
    )

    class Meta:
        verbose_name = "Profil agenta"
        verbose_name_plural = "Profile agentów"

    def __str__(self):
        return f"Profil: {self.user}"


# SMS-y z przypomnieniem – jak w screenplayu i wg RSN („No Show No Dough”): nie „przypomnienie jak
# u dentysty”, tylko „jesteśmy umówieni” + jak dać znać, gdy coś wypadnie. Pola {imie}, {kiedy} itd. –
# crm.sms.render_sms. Trzy rodzaje, bo klient jest na innym etapie:
#  - po ofercie: wyliczenie już jest w jego skrzynce, więc SMS do niego odsyła,
#  - po rozmowie (zainteresowany / oddzwonić, wie, kto dzwoni),
#  - tylko termin (odebrał, ale nie usłyszał, w jakiej sprawie): bez T-Mobile i bez sprzedaży.
DEFAULT_SMS_OFFER_TEXT = (
    "Dzień dobry, tu {imie}. {Kiedy} dzwonię, tak jak się umawialiśmy, żeby omówić wyliczenie, "
    "które wysłaliśmy Państwu mailem. Gdyby coś wypadło, proszę o SMS na ten numer, przełożymy."
)
DEFAULT_SMS_TALKED_TEXT = (
    "Dzień dobry, tu {imie}. {Kiedy} dzwonię, tak jak się umawialiśmy. "
    "Gdyby coś wypadło, proszę o SMS na ten numer, przełożymy."
)
DEFAULT_SMS_STRANGER_TEXT = (
    "Dzień dobry, tu {imie}. Tak jak się umówiliśmy, zadzwonię {kiedy}. "
    "Gdyby ta pora nie pasowała, proszę o SMS na ten numer."
)


class TeamRules(models.Model):
    """Zasady pracy z leadami dla całego zespołu (jeden wiersz, zmienia go manager).

    Wartości startowe pochodzą z config/settings.py; po pierwszej zmianie przez managera
    obowiązują te zapisane tutaj. Odczyt: crm.rules.get_rules().
    """

    max_attempts_per_agent = models.PositiveSmallIntegerField(
        "limit prób jednego agenta", default=3
    )
    unreachable_after_agents = models.PositiveSmallIntegerField(
        "ilu agentów bez skutku, by lead był nieosiągalny", default=5
    )
    retry_after_first_minutes = models.PositiveIntegerField(
        "ponowna próba po 1. nieodebraniu (min)", default=120
    )
    retry_after_second_minutes = models.PositiveIntegerField(
        "ponowna próba po 2. nieodebraniu (min)", default=1440
    )
    retry_after_next_minutes = models.PositiveIntegerField(
        "ponowna próba po kolejnych nieodebraniach (min)", default=2880
    )
    work_start_hour = models.PositiveSmallIntegerField("początek dnia pracy (godzina)", default=9)
    work_end_hour = models.PositiveSmallIntegerField("koniec dnia pracy (godzina)", default=17)
    # Dni pracy: cyfry 1–7 (1 = poniedziałek … 7 = niedziela), np. „12345” = pon–pt, „123456” = pon–sob
    work_days = models.CharField("dni pracy", max_length=7, default="12345")
    # Kolejne ponowne próby, gdy klient nie odebrał w umówionym terminie (minuty po nieodebranym telefonie):
    # 1. próba za [0], 2. za [1] … po ostatniej kolejne co tyle, ile ostatnia
    callback_retry_steps = models.JSONField(
        "ponowne próby po nieodebranym umówionym kontakcie (min)", default=list
    )
    claim_timeout_hours = models.PositiveIntegerField(
        "po ilu godzinach nietknięty lead wraca do puli", default=24
    )
    unreachable_cooldown_days = models.PositiveIntegerField(
        "po ilu dniach nieosiągalne leady można zwrócić do obiegu", default=30
    )
    # Losowanie nowych firm: False = wszystko losowo, True = najpierw firmy jednoosobowe, potem spółki
    companies_last = models.BooleanField("spółki na końcu przy losowaniu", default=False)
    # Cel całego zespołu: tyle minut rozmów na każdą godzinę pracy (agent może mieć własny w Zespół → Edytuj)
    goal_minutes_per_hour = models.PositiveSmallIntegerField("cel: minut rozmów na godzinę pracy", default=15)
    # SMS z przypomnieniem przed umówionym telefonem: wysyła go aplikacja dialera z telefonu agenta
    # (z jego karty SIM, jak zwykły SMS – bez bramki i dopłat), tylko gdy telefon jest włączony
    sms_reminder_minutes = models.PositiveIntegerField("ile minut przed terminem wysłać SMS", default=60)
    # zabezpieczenie: na ten sam numer kolejny SMS najwcześniej po tylu minutach (też próbny)
    sms_min_gap_minutes = models.PositiveIntegerField("odstęp między SMS-ami na ten sam numer (min)", default=60)
    sms_offer_enabled = models.BooleanField("SMS po wysłanej ofercie", default=True)
    sms_offer_text = models.TextField("treść SMS-a po wysłanej ofercie", default=DEFAULT_SMS_OFFER_TEXT)
    sms_talked_enabled = models.BooleanField("SMS po rozmowie", default=True)
    sms_talked_text = models.TextField("treść SMS-a po rozmowie", default=DEFAULT_SMS_TALKED_TEXT)
    # domyślnie wyłączony: klient nie wie jeszcze, kto i w jakiej sprawie dzwoni
    sms_stranger_enabled = models.BooleanField("SMS, gdy umówiony jest tylko termin", default=False)
    sms_stranger_text = models.TextField("treść SMS-a, gdy umówiony jest tylko termin", default=DEFAULT_SMS_STRANGER_TEXT)
    # Wynik rozmowy: czy agent MUSI podać powód (domyślnie nie – powód jest opcjonalny)
    require_skip_reason = models.BooleanField("wymagaj powodu przy „Pomiń firmę”", default=False)
    require_refuse_reason = models.BooleanField("wymagaj powodu przy „Odmowa”", default=False)
    # Gotowe przyciski przy wynikach (wzory komentarzy, powody odmowy): {wynik: [teksty]};
    # brak klucza = lista domyślna z crm/phrases.py
    quick_phrases = models.JSONField("gotowe przyciski przy wynikach rozmowy", default=dict, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    class Meta:
        verbose_name = "Ustawienia zespołu"
        verbose_name_plural = "Ustawienia zespołu"

    def __str__(self):
        return "Ustawienia zespołu"


class OfferConfig(models.Model):
    """Ustawienia ofert (jeden wiersz, zmienia manager): dokąd idą oferty i jak liczymy prowizję.

    Tryb „forward”: oferta idzie na jeden adres (np. osoby, która ma firmowy e-mail i wysyła ją
    klientowi). Tryb „direct”: oferta idzie od razu do klienta (gdy agenci mają własne adresy).
    """

    class Mode(models.TextChoices):
        FORWARD = "forward", "Na jeden adres (np. do osoby wysyłającej oferty)"
        DIRECT = "direct", "Od razu do klienta"

    mode = models.CharField("sposób wysyłki", max_length=10, choices=Mode.choices, default=Mode.FORWARD)
    forward_email = models.EmailField("adres do przekazywania ofert", blank=True)
    forward_name = models.CharField("kto wysyła oferty (imię)", max_length=60, blank=True, default="")
    commission_24 = models.DecimalField("mnożnik prowizji – umowa 24 mies.", max_digits=5, decimal_places=2, default=6)
    commission_36 = models.DecimalField("mnożnik prowizji – umowa 36 mies.", max_digits=5, decimal_places=2, default=9)
    default_term = models.PositiveSmallIntegerField("domyślny okres umowy (mies.)", default=36)
    promo_label = models.CharField("nazwa promocji", max_length=80, blank=True, default="6 miesięcy gratis")
    greeting = models.TextField(
        "początek oferty", blank=True,
        default="Szanowni Państwo,\n\ndziękuję za poświęcony czas i zainteresowanie naszą ofertą. Przesyłam propozycję przeniesienia usług do sieci T-Mobile, przygotowaną specjalnie dla Państwa.",
    )
    closing = models.TextField("zakończenie oferty", blank=True, default="W razie pytań zapraszam do kontaktu.")
    signature = models.CharField("podpis pod ofertą", max_length=120, blank=True, default="Zespół Ofert T-Mobile")
    contact_phone = models.CharField(
        "telefon do kontaktu w ofercie", max_length=30, blank=True,
        help_text="Puste: w ofercie nie ma linii z telefonem (osoba wysyłająca może ją dopisać).",
    )
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
    )

    class Meta:
        verbose_name = "Ustawienia ofert"
        verbose_name_plural = "Ustawienia ofert"

    def __str__(self):
        return "Ustawienia ofert"

    @classmethod
    def get(cls):
        return cls.objects.first() or cls.objects.create()

    def multiplier(self, term_months):
        return self.commission_24 if int(term_months or 0) == 24 else self.commission_36


class Offer(models.Model):
    """Oferta przygotowana dla klienta (zapisana razem z rozmową „Wysłana oferta”)."""

    lead = models.ForeignKey(Lead, on_delete=models.CASCADE, related_name="offers")
    agent = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="offers")
    activity = models.OneToOneField(Activity, on_delete=models.SET_NULL, null=True, blank=True, related_name="offer")
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True, blank=True, related_name="offers")
    product_name = models.CharField(max_length=120)
    quantity = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    term_months = models.PositiveSmallIntegerField(default=36)
    promo = models.BooleanField(default=False)
    monthly_total = models.DecimalField(max_digits=12, decimal_places=2)
    commission = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    # Zestaw kilku usług w jednej ofercie (np. numery + światłowód + TV): lista pozycji
    # {product, product_name, quantity, term_months, promo, monthly}. Pola wyżej = pierwsza pozycja i suma.
    lines = models.JSONField("pozycje oferty", default=list, blank=True)
    client_email = models.EmailField(blank=True)
    recipient = models.EmailField("wysłano na adres", blank=True)
    sent = models.BooleanField("wysłana przez system", default=False)
    # Gotowy list do klienta (jak we wzorniku ofert): treść maila HTML i załącznik oferta-….html
    html = models.TextField("oferta jako HTML", blank=True)
    subject = models.CharField(max_length=200)
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Oferta"
        verbose_name_plural = "Oferty"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.product_name} ×{self.quantity} dla {self.lead}"


class DialerDevice(models.Model):
    """Telefon agenta z aplikacją dialera (sparowany kodem z CRM)."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="dialer_devices")
    name = models.CharField(max_length=80, blank=True)
    token = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_seen = models.DateTimeField(null=True, blank=True)
    # Czy na telefonie jest włączone nagrywanie rozmów (usługa ułatwień dostępu dialera + zgoda na mikrofon);
    # None = starsza aplikacja, która tego nie zgłasza
    can_record = models.BooleanField(null=True, blank=True)
    app_version = models.CharField(max_length=20, blank=True)

    class Meta:
        verbose_name = "Telefon z dialerem"
        verbose_name_plural = "Telefony z dialerem"

    def __str__(self):
        return f"{self.name or 'Telefon'} ({self.user})"


class DialerPairing(models.Model):
    """Jednorazowy kod parowania (ważny kilka minut), pokazywany w CRM jako kod QR i cyfry."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    code = models.CharField(max_length=8, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    used = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Kod parowania telefonu"
        verbose_name_plural = "Kody parowania telefonów"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Kod {self.code} ({self.user})"


class CallRequest(models.Model):
    """Połączenie zlecone z CRM: telefon je wybiera i odsyła wynik (czy odebrał, ile trwało).

    Od dialera 1.3 także połączenia, których CRM nie zlecał (z rejestru połączeń telefonu, tylko z numerami
    klientów z CRM): klient oddzwonił do agenta (direction=in) albo agent wybrał numer ręcznie na telefonie.
    Dzięki temu minuty rozmów liczą się ze wszystkich rozmów z klientami. Gdy klient dzwoni, telefon od razu
    zgłasza to CRM (stan „dzwoni”, direction=in) – CRM pokazuje wtedy agentowi, kto dzwoni."""

    class State(models.TextChoices):
        PENDING = "pending", "Czeka na telefon"
        DIALING = "dialing", "Telefon dzwoni"
        DONE = "done", "Zakończone"
        CANCELLED = "cancelled", "Anulowane"

    class Direction(models.TextChoices):
        OUT = "out", "Wychodzące"
        IN = "in", "Przychodzące"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="call_requests")
    lead = models.ForeignKey(Lead, on_delete=models.CASCADE, null=True, blank=True, related_name="call_requests")
    phone = models.CharField(max_length=30)
    state = models.CharField(max_length=10, choices=State.choices, default=State.PENDING, db_index=True)
    answered = models.BooleanField(null=True, blank=True)
    duration_seconds = models.PositiveIntegerField(null=True, blank=True)
    direction = models.CharField(max_length=3, choices=Direction.choices, default=Direction.OUT)
    # True = z rejestru połączeń telefonu (CRM tego połączenia nie zlecał)
    from_phone = models.BooleanField(default=False)
    # agent kliknął w CRM „Rozłącz” (np. poczta głosowa) – dialer 1.4+ kończy połączenie
    hangup = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Połączenie z dialera"
        verbose_name_plural = "Połączenia z dialera"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.phone} – {self.get_state_display()}"


class RecordingConfig(models.Model):
    """Nagrywanie rozmów (jeden wiersz, zmienia manager). Domyślnie wyłączone.

    Nagrania nagrywa aplikacja dialera na telefonie agenta, a CRM odkłada je na Dysk Google
    konta połączonego przez managera (zakres drive.file: CRM widzi tylko pliki, które sam wgrał)."""

    enabled = models.BooleanField("nagrywanie włączone", default=False)
    retention_days = models.PositiveIntegerField("po ilu dniach usuwać nagrania", default=90)
    google_refresh_token = models.TextField(blank=True)
    google_email = models.CharField("połączone konto Google", max_length=254, blank=True)
    folder_id = models.CharField(max_length=128, blank=True)
    connected_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
    )

    class Meta:
        verbose_name = "Ustawienia nagrywania"
        verbose_name_plural = "Ustawienia nagrywania"

    def __str__(self):
        return "Ustawienia nagrywania"

    @classmethod
    def get(cls):
        return cls.objects.first() or cls.objects.create()

    @property
    def drive_connected(self):
        return bool(self.google_refresh_token)

    @property
    def active(self):
        """Telefony nagrywają tylko, gdy manager włączył nagrywanie i podłączył Dysk Google."""
        return self.enabled and self.drive_connected


class CallRecording(models.Model):
    """Nagranie jednej rozmowy z dialera, plik leży na Dysku Google."""

    call = models.OneToOneField(CallRequest, on_delete=models.CASCADE, related_name="recording")
    lead = models.ForeignKey(Lead, on_delete=models.SET_NULL, null=True, blank=True, related_name="recordings")
    agent = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="recordings")
    phone = models.CharField(max_length=30)
    started_at = models.DateTimeField("początek rozmowy")
    duration_seconds = models.PositiveIntegerField(default=0)
    size_bytes = models.PositiveIntegerField(default=0)
    content_type = models.CharField(max_length=60, default="audio/ogg")
    drive_file_id = models.CharField(max_length=128)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Nagranie rozmowy"
        verbose_name_plural = "Nagrania rozmów"
        ordering = ["-started_at"]

    def __str__(self):
        return f"Nagranie {self.phone} {self.started_at:%d.%m.%Y %H:%M}"


class SmsReminder(models.Model):
    """SMS z przypomnieniem o umówionym telefonie, wysłany przez aplikację dialera z telefonu agenta.

    Jeden na lead i termin (unikalna para), więc ten sam termin nie dostanie dwóch SMS-ów,
    a przełożenie terminu daje nowy SMS przed nowym terminem."""

    class State(models.TextChoices):
        QUEUED = "queued", "Czeka na telefon"     # próbny SMS zlecony w ustawieniach
        SENDING = "sending", "Telefon wysyła"
        SENT = "sent", "Wysłany"
        FAILED = "failed", "Nie wysłano"

    class Kind(models.TextChoices):
        OFFER = "offer", "Po wysłanej ofercie"
        TALKED = "talked", "Po rozmowie"
        STRANGER = "stranger", "Umówiony tylko termin"
        TEST = "test", "Próbny"
        SELF = "self", "Na mój telefon"     # agent wysyła sobie tekst / link do pliku na prywatny numer

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sms_reminders")
    # puste przy próbnym SMS-ie (wysłanym z ustawień na wpisany numer)
    lead = models.ForeignKey(Lead, on_delete=models.CASCADE, null=True, blank=True, related_name="sms_reminders")
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.TALKED)
    appointment_at = models.DateTimeField("umówiony termin")
    phone = models.CharField(max_length=30)
    text = models.TextField()
    state = models.CharField(max_length=10, choices=State.choices, default=State.SENDING)
    error = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "SMS z przypomnieniem"
        verbose_name_plural = "SMS-y z przypomnieniem"
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["lead", "appointment_at"], name="one_sms_per_appointment")]

    def __str__(self):
        return f"SMS do {self.lead or self.phone} przed {self.appointment_at:%d.%m %H:%M}"


class Announcement(models.Model):
    """Informacje dla zespołu (panel „Solid info” obok dzwonienia): promocje, argumenty, ogłoszenia."""

    title = models.CharField("tytuł", max_length=120)
    body = models.TextField("treść", blank=True)
    pinned = models.BooleanField("przypięte na górze", default=False)
    is_active = models.BooleanField("widoczne", default=True)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Informacja dla zespołu"
        verbose_name_plural = "Informacje dla zespołu"
        ordering = ["-pinned", "-created_at"]

    def __str__(self):
        return self.title


class WorkDay(models.Model):
    """Dzień pracy agenta: kiedy zaczął i skończył pracę.

    `first_seen` / `last_seen` – obecność w CRM (logowanie, otwarcie „Dzwonienia”, każdy ruch);
    samo odświeżanie strony w tle się nie liczy. `first_work` / `last_work` – prawdziwa praca
    („Następny klient”, telefon, zapis rozmowy): od nich liczy się czas pracy (crm.work.work_span).
    `ended_at` – agent się wylogował; kolejny ruch w CRM tego dnia znów go „otwiera”.
    `breaks` – przerwy (co najmniej 15 min bez pracy) jako lista par [początek, koniec] w ISO.
    Przerwy tylko pokazujemy – czas pracy liczy się od przyjścia do wyjścia razem z nimi.
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="work_days")
    date = models.DateField("dzień")
    first_seen = models.DateTimeField("początek pracy")
    last_seen = models.DateTimeField("ostatnia aktywność")
    ended_at = models.DateTimeField("wylogował się", null=True, blank=True)
    # Prawdziwa praca: „Następny klient”, telefon, zapis rozmowy (samo zalogowanie czy otwarcie strony to nie praca).
    # Od pierwszej do ostatniej takiej chwili liczy się czas pracy.
    first_work = models.DateTimeField("pierwsza praca", null=True, blank=True)
    last_work = models.DateTimeField("ostatnia praca", null=True, blank=True)
    breaks = models.JSONField("przerwy", default=list, blank=True)

    class Meta:
        verbose_name = "Dzień pracy"
        verbose_name_plural = "Dni pracy"
        ordering = ["-date", "user__username"]
        constraints = [models.UniqueConstraint(fields=["user", "date"], name="unique_work_day")]

    def __str__(self):
        return f"{self.user} {self.date}"


class AccessDevice(models.Model):
    """Komputer albo telefon, który może otworzyć CRM (jak certyfikat w przeglądarce).

    Na serwerze firmy (DEVICE_LOCK) urządzenie bez aktywacji widzi tylko ekran
    „To urządzenie nie ma dostępu” – nawet ekranu logowania. Aktywacja = jednorazowy kod
    od managera; przeglądarka dostaje wtedy tajny klucz w ciasteczku. W bazie trzymamy
    tylko skrót (hash) klucza, więc wyciek bazy nie daje dostępu.
    """

    name = models.CharField("nazwa urządzenia", max_length=80)
    token_hash = models.CharField(max_length=64, unique=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+", verbose_name="kod wydał")
    created_at = models.DateTimeField("aktywowane", auto_now_add=True)
    last_seen = models.DateTimeField("ostatnio używane", null=True, blank=True)
    revoked_at = models.DateTimeField("zablokowane", null=True, blank=True)

    class Meta:
        verbose_name = "Urządzenie z dostępem"
        verbose_name_plural = "Urządzenia z dostępem"
        ordering = ["-created_at"]

    def __str__(self):
        return self.name


class ActivationCode(models.Model):
    """Jednorazowy kod aktywacji urządzenia (ważny 24 h). W bazie tylko skrót kodu."""

    code_hash = models.CharField(max_length=64, unique=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    device = models.ForeignKey(AccessDevice, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        verbose_name = "Kod aktywacji urządzenia"
        verbose_name_plural = "Kody aktywacji urządzeń"

    def __str__(self):
        return f"Kod aktywacji z {self.created_at:%d.%m.%Y %H:%M}" if self.created_at else "Kod aktywacji"


class IncomingSms(models.Model):
    """SMS, który przyszedł na telefon agenta z dialerem – tylko dotyczący klientów z CRM.

    - „od klienta”: z numeru klienta (np. klient przysłał e-mail SMS-em),
    - „dostępny”: wiadomość od sieci, że numer klienta jest już dostępny / włączony (można dzwonić),
    - „informacja”: inna wiadomość od sieci o numerze klienta (np. „dzwonił do Ciebie”),
    - „automatyczna”: odpowiedź wysłana sama z telefonu klienta („nie mogę teraz odebrać”).
    Inne SMS-y (prywatne, reklamy) nie są zapisywane. Kasowane po SMS_KEEP_DAYS dniach (crm/phone.py)."""

    class Kind(models.TextChoices):
        CLIENT = "client", "Od klienta"
        AVAILABLE = "available", "Numer już dostępny"
        INFO = "info", "Informacja od sieci"
        AUTO = "auto", "Automatyczna odpowiedź"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="incoming_sms")
    lead = models.ForeignKey(Lead, on_delete=models.CASCADE, related_name="incoming_sms")
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.CLIENT)
    sender = models.CharField("nadawca", max_length=40)
    text = models.TextField("treść")
    received_at = models.DateTimeField("odebrany")
    seen = models.BooleanField("przeczytany", default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "SMS od klienta"
        verbose_name_plural = "SMS-y od klientów"
        ordering = ["-received_at"]
        constraints = [models.UniqueConstraint(fields=["user", "sender", "received_at"], name="incoming_sms_once")]

    def __str__(self):
        return f"{self.get_kind_display()}: {self.sender}"


class SharedFile(models.Model):
    """„Wyślij plik na mój telefon”: plik czeka 24 godziny pod jednorazowym, losowym linkiem z SMS-a."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="shared_files")
    name = models.CharField(max_length=200)
    content_type = models.CharField(max_length=100, blank=True)
    data = models.BinaryField()
    size = models.PositiveIntegerField(default=0)
    token = models.CharField(max_length=40, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    downloads = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "Plik na telefon"
        verbose_name_plural = "Pliki na telefon"

    def __str__(self):
        return self.name
