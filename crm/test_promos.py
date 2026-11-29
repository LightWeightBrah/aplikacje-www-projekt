"""Kilka promocji do wyboru w jednej taryfie (np. światłowód: 12×50 zł, 6×0 zł, 12×10 zł),
uzupełnianie starych taryf z wzornika i lista kanałów TV na ekranie „Dzwonienie”."""

from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from .models import Offer, OfferConfig, Product, SaleItem
from .tariffs import clean_promos, load_standard_tariffs, promos_from_text, promos_to_text
from .tests import CrmTestBase


def fiber():
    return Product.objects.create(
        name="Światłowód M – blok", price=Decimal("45"), promo_price=Decimal("85"), extra_price=0,
        promo_label="12 miesięcy za 50 zł", promo_months=12, promo_month_price=Decimal("50"),
        promos=[{"label": "6 miesięcy za 0 zł", "months": 6, "month_price": "0.00", "price": "45.00"},
                {"label": "12 miesięcy za 10 zł", "months": 12, "month_price": "10.00", "price": "45.00"}])


class PromoChoiceTests(CrmTestBase):
    def setUp(self):
        super().setUp()
        self.fiber = fiber()
        self.config = OfferConfig.get()
        self.lead = self.make_lead(owner=self.agent1, phone="555300001")

    def test_every_promo_has_its_own_months_and_price(self):
        from .work import line_numbers

        line = {"product": self.fiber, "quantity": 1, "term": 24, "promo": True}
        main = line_numbers(self.config, line)
        self.assertEqual((main["label"], main["monthly"], main["first"]), ("12 miesięcy za 50 zł", Decimal("85"), Decimal("50.00")))
        six = line_numbers(self.config, {**line, "option": 1})
        # 6 × 0 zł, potem 45 zł: średnio 18 × 45 / 24 = 33,75 zł (jak w mailu ze szkolenia)
        self.assertEqual((six["label"], six["monthly"], six["first"], six["average"]),
                         ("6 miesięcy za 0 zł", Decimal("45.00"), Decimal("0.00"), Decimal("33.75")))
        ten = line_numbers(self.config, {**line, "option": 2})
        self.assertEqual((ten["monthly"], ten["average"]), (Decimal("45.00"), Decimal("27.50")))   # (12×10 + 12×45) / 24
        wrong = line_numbers(self.config, {**line, "option": 9})   # zły numer = pierwsza promocja
        self.assertEqual(wrong["label"], "12 miesięcy za 50 zł")

    def test_offer_api_uses_chosen_promo(self):
        r = self.api(self.agent1).post("/api/offers/", {
            "lead": self.lead.id, "client_email": "klient@example.com",
            "next_contact_at": (timezone.now() + timedelta(days=1)).isoformat(),
            "lines": [{"product": self.fiber.id, "quantity": 1, "term_months": 24, "promo": True, "option": 1}],
        }, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        offer = Offer.objects.get()
        self.assertEqual(offer.monthly_total, Decimal("45.00"))
        self.assertIn("Promocja: 6 miesięcy za 0 zł", offer.body)
        self.assertEqual((offer.lines[0]["option"], offer.lines[0]["promo_label"]), (1, "6 miesięcy za 0 zł"))

    def test_sale_stores_chosen_promo(self):
        r = self.api(self.agent1).post("/api/activities/", {
            "lead": self.lead.id, "outcome": "sold",
            "sale_lines": [{"product": self.fiber.id, "quantity": 1, "term_months": 24, "promo": True, "option": 2}],
        }, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        item = SaleItem.objects.get()
        self.assertEqual((item.unit_price, item.total, item.promo, item.promo_label),
                         (Decimal("45.00"), Decimal("45.00"), True, "12 miesięcy za 10 zł"))

    def test_preview_with_option(self):
        r = self.api(self.agent1).post("/api/offers/preview/", {
            "product": self.fiber.id, "quantity": 1, "term_months": 24, "promo": True, "option": 1}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(Decimal(r.data["monthly_total"]), Decimal("45.00"))


class PromoListTests(CrmTestBase):
    def test_clean_and_text_round_trip(self):
        rows = clean_promos([{"label": "6 miesięcy za 0 zł", "months": "6", "month_price": "0", "price": "45,5"}])
        self.assertEqual(rows, [{"label": "6 miesięcy za 0 zł", "months": 6, "month_price": "0.00", "price": "45.50"}])
        self.assertEqual(promos_from_text(promos_to_text(rows)), rows)
        for bad in ([{"label": "", "price": "1"}], [{"label": "X", "price": "abc"}], [{"label": "X", "months": 99, "price": "1"}], "x"):
            with self.assertRaises(ValueError):
                clean_promos(bad)
        with self.assertRaises(ValueError):
            promos_from_text("tylko nazwa")

    def test_manager_saves_promos_and_bad_ones_are_refused(self):
        p = fiber()
        r = self.api(self.manager).patch(f"/api/products/{p.id}/", {"promos": [{"label": "3 miesiące za 1 zł", "months": 3, "month_price": "1", "price": "45"}]}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        p.refresh_from_db()
        self.assertEqual(p.promos[0]["price"], "45.00")
        r = self.api(self.manager).patch(f"/api/products/{p.id}/", {"promos": [{"label": "", "price": "1"}]}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_load_standard_fills_empty_info_and_promos_only(self):
        old = Product.objects.create(name="Światłowód M – blok", price=Decimal("44"))   # bez promocji (stara wersja)
        tv = Product.objects.create(name="Magenta TV S", price=Decimal("18.52"))
        created, updated = load_standard_tariffs()
        self.assertIn("Światłowód M – blok", updated)
        self.assertIn("Magenta TV S", updated)
        self.assertIn("Kontrakt Podstawowy", created)
        self.assertIn("JUMP proFirma XS", created)
        old.refresh_from_db(); tv.refresh_from_db()
        self.assertEqual(old.price, Decimal("44"))            # cena managera zostaje
        self.assertEqual(old.promos, [])                       # światłowód ma jedną promocję
        self.assertEqual((old.promo_price, old.promo_label), (Decimal("55"), "12 miesięcy za 10 zł"))
        self.assertIn("Polsat", tv.info)
        self.assertEqual(load_standard_tariffs()[1], [])       # drugi raz nic się nie zmienia


class QueueChannelsTests(CrmTestBase):
    def test_queue_page_has_official_channel_list(self):
        self.client.force_login(self.agent1)
        r = self.client.get("/crm/queue/")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'id="tv-channels"')
        tv = r.context["tv_channels"]
        self.assertIn("TVP 1", tv["packages"]["S"][0]["channels"])
        self.assertTrue(any("HBO HD" in g["channels"] for g in tv["packages"]["L"]))


class Template116Tests(CrmTestBase):
    """Wzornik ofert 11.6: kolejny numer 25 albo 15 zł, promocja gratis tylko na numer główny,
    światłowód w domu 20 zł w promocji, Magenta TV M/L 6 miesięcy gratis i dodatek CANAL+ SUPER SPORT."""

    def setUp(self):
        super().setUp()
        load_standard_tariffs()
        self.config = OfferConfig.get()

    def line(self, name, **extra):
        from .work import line_numbers

        return line_numbers(self.config, {"product": Product.objects.get(name=name), "quantity": 1, "term": 24,
                                          "promo": True, **extra})

    def test_new_prices_from_template(self):
        self.assertEqual(Product.objects.get(name="M100").promo_price, Decimal("65"))
        prices ={p.name: p.price for p in Product.objects.filter(name__startswith="Światłowód")}
        self.assertEqual(prices["Światłowód M – blok"], Decimal("55"))
        self.assertEqual(prices["Światłowód VIP – dom"], Decimal("120"))
        self.assertEqual(Product.objects.get(name="M").extra_price_low, Decimal("15"))

    def test_mobile_promo_only_for_first_number_and_cheaper_extras(self):
        n = self.line("M", quantity=3, low=True)
        # 85 + 2 × 15; w 6 miesiącach promocji: numer główny 0 zł + 2 × 15 zł
        self.assertEqual((n["monthly"], n["first"], n["extra"]), (Decimal("115.00"), Decimal("30.00"), Decimal("15.00")))
        self.assertEqual(n["average"], Decimal("93.75"))   # (6 × 30 + 18 × 115) / 24
        normal = self.line("M", quantity=3)
        self.assertEqual((normal["monthly"], normal["first"]), (Decimal("135.00"), Decimal("50.00")))
        one = self.line("M", low=True)   # jeden numer – tańsza opcja nic nie zmienia
        self.assertEqual((one["monthly"], one["first"], one["low"]), (Decimal("85.00"), Decimal("0.00"), False))

    def test_offer_text_shows_first_number_and_extras(self):
        from .work import offer_letter_html

        html = offer_letter_html(self.config, [{"product": Product.objects.get(name="L"), "quantity": 2, "term": 24,
                                                "promo": True, "low": True}])
        self.assertIn("dotyczy numeru głównego (pierwszego)", html)
        self.assertIn("Opłata miesięczna przez pierwsze 6 miesięcy: 15,00 zł netto", html)
        self.assertIn("Pierwszy numer: 105,00 zł netto (przez pierwsze 6 miesięcy gratis)", html)
        self.assertIn("Każdy kolejny numer (2.): 15,00 zł netto", html)
        self.assertIn("za 15/25 zł netto miesięcznie", html)
        self.assertIn("dziękuję za poświęcony czas", html)

    def test_fiber_house_pays_20_in_promo(self):
        dom = self.line("Światłowód M – dom")
        self.assertEqual((dom["monthly"], dom["first"]), (Decimal("65.00"), Decimal("20.00")))
        blok = self.line("Światłowód M – blok")
        self.assertEqual((blok["monthly"], blok["first"], blok["average"]), (Decimal("55.00"), Decimal("10.00"), Decimal("32.50")))

    def test_tv_promo_and_sport_addon(self):
        m = self.line("Magenta TV M")
        self.assertEqual((m["label"], m["first"], m["monthly"]), ("6 miesięcy gratis", Decimal("0.00"), Decimal("46.30")))
        self.assertIsNone(Product.objects.get(name="Magenta TV S").promo_price)   # S bez promocji
        sport = self.line("Magenta TV dodatek CANAL+ SUPER SPORT")
        self.assertEqual((sport["first"], sport["monthly"]), (Decimal("0.00"), Decimal("63.89")))

    def test_sale_with_cheaper_extras(self):
        lead = self.make_lead(owner=self.agent1, phone="555300099")
        m = Product.objects.get(name="M")
        r = self.api(self.agent1).post("/api/activities/", {
            "lead": lead.id, "outcome": "sold",
            "sale_lines": [{"product": m.id, "quantity": 4, "term_months": 24, "promo": True, "low": True}]}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(SaleItem.objects.get().total, Decimal("130.00"))   # 85 + 3 × 15

    def test_preview_with_cheaper_extras(self):
        m = Product.objects.get(name="S")
        r = self.api(self.agent1).post("/api/offers/preview/", {"product": m.id, "quantity": 2, "term_months": 24, "low": True},
                                       format="json")
        self.assertEqual(r.data["monthly_total"], "60.00")   # 45 + 15

    def test_template_117_extra_numbers_speed(self):
        """Wzornik 11.7: kolejne numery 30 Mb/s albo z prędkością numeru głównego za +10 zł; roaming 23 / 19 GB."""
        from .work import offer_letter_html

        fast = self.line("M", quantity=3, fast=True)
        self.assertEqual((fast["monthly"], fast["extra"]), (Decimal("155.00"), Decimal("35.00")))   # 85 + 2 × 35
        html = offer_letter_html(self.config, [{"product": Product.objects.get(name="M"), "quantity": 2, "term": 24,
                                                "promo": False, "fast": False}])
        self.assertIn("Każdy kolejny numer (2.): 25,00 zł netto – prędkość 30 Mb/s", html)
        self.assertIn("23 GB na numerze głównym, 19 GB na każdym kolejnym numerze", html)
        self.assertIn("150 Mb/s na numerze głównym, 30 Mb/s na każdym kolejnym numerze", html)
        self.assertIn("o 10 zł więcej", html)
        one = offer_letter_html(self.config, [{"product": Product.objects.get(name="M"), "quantity": 1, "term": 24, "promo": False}])
        self.assertNotIn("19 GB", one)
        self.assertEqual(self.line("M", fast=True)["monthly"], Decimal("85.00"))   # jeden numer – dopłata nie dotyczy

    def test_agent_info_matches_template_117(self):
        """Ściąga dla agenta: cennik z promocją i bez, 19 GB w UE, +10 zł za pełną prędkość kolejnych numerów."""
        import importlib

        m100, l_plan = Product.objects.get(name="M100"), Product.objects.get(name="L")
        self.assertIn("bez promocji 55 zł, z „6 miesięcy gratis” 65 zł", m100.info)
        self.assertIn("bez promocji 85 zł, z „6 miesięcy gratis” 105 zł", l_plan.info)
        self.assertIn("19 GB w UE", l_plan.info)
        self.assertIn("+10 zł, czyli 35 zł", l_plan.info)
        rule = importlib.import_module("crm.migrations.0045_mobile_info_11_7").generated
        self.assertTrue(rule(l_plan.info))
        self.assertFalse(rule(l_plan.info + "\nWłasna uwaga managera"))   # poprawiona ręcznie – zostaje

    def test_m100_with_and_without_promo(self):
        """M100: bez promocji 55 zł, z „6 miesięcy gratis” 6 × 0 zł, potem 65 zł."""
        m100 = self.line("M100", quantity=1)
        self.assertEqual((m100["monthly"], m100["first"]), (Decimal("65.00"), Decimal("0.00")))
        self.assertEqual(m100["average"], Decimal("48.75"))   # 18 × 65 / 24
        no = self.line("M100", promo=False)
        self.assertEqual((no["promo"], no["monthly"], no["first"], no["average"]), (False, Decimal("55.00"), None, None))

    def test_migration_fixes_m100_promo_price(self):
        import importlib

        from django.apps import apps

        Product.objects.filter(name="M100").update(promo_price=Decimal("55"), info="Cennik (wzornik 11.7, netto): stary")
        importlib.import_module("crm.migrations.0046_m100_promo_65").forwards(apps, None)
        m100 = Product.objects.get(name="M100")
        self.assertEqual(m100.promo_price, Decimal("65"))
        self.assertIn("65 zł", m100.info)
        Product.objects.filter(name="M100").update(promo_price=Decimal("60"))   # cena managera zostaje
        importlib.import_module("crm.migrations.0046_m100_promo_65").forwards(apps, None)
        self.assertEqual(Product.objects.get(name="M100").promo_price, Decimal("60"))


class SportAddonTests(Template116Tests):
    """CANAL+ SUPER SPORT tylko jako dodatek do Magenta TV M albo L."""

    def offer(self, *names):
        lead = self.make_lead(owner=self.agent1, phone="555300177")
        lines = [{"product": Product.objects.get(name=n).id, "quantity": 1, "term_months": 24, "promo": True} for n in names]
        return self.api(self.agent1).post("/api/offers/", {"lead": lead.id, "lines": lines, "client_email": "k@example.com",
                                                          "next_contact_at": (timezone.now() + timedelta(days=1)).isoformat()},
                                          format="json")

    def test_addon_alone_or_with_tv_s_is_rejected(self):
        self.assertEqual(self.offer("Magenta TV dodatek CANAL+ SUPER SPORT").status_code, 400)
        self.assertEqual(self.offer("Magenta TV S", "Magenta TV dodatek CANAL+ SUPER SPORT").status_code, 400)

    def test_addon_with_tv_l_is_total_of_both(self):
        r = self.offer("Magenta TV L", "Magenta TV dodatek CANAL+ SUPER SPORT")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(Offer.objects.get().monthly_total, Decimal("137.96"))   # 74,07 + 63,89
