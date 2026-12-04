# Solid CRM – notatki do prezentacji

Gdzie w kodzie są poszczególne wymagania i jak działają. Najpierw podstawy, żeby reszta była zrozumiała, potem każde wymaganie po kolei.

Numer w nawiasie, np. `views.py:289`, to numer linii w pliku – w edytorze (VS Code / PyCharm) Ctrl+G i wpisuję numer.

---

## Część 1. Podstawy – bez tego reszta nie ma sensu

### Co to w ogóle jest za aplikacja

CRM dla zespołu, który dzwoni do firm i sprzedaje usługi telekomunikacyjne (przeniesienie numerów, światłowód, telewizja).
- **Agent** dzwoni: klika „Następny klient”, rozmawia, zapisuje wynik rozmowy.
- **Manager** wgrywa bazy firm z Excela, pilnuje zespołu, ogląda wyniki.

### Jak działa strona internetowa (w skrócie)

Są dwie strony:
- **frontend** – to, co widać w przeglądarce (przyciski, tabelki). U mnie: szablony HTML + JavaScript.
- **backend (serwer)** – program, który działa „w tle”, trzyma dane i decyduje, co komu wolno. U mnie: Python + Django.

Przeglądarka wysyła do serwera **zapytanie** („daj mi moich klientów”), serwer odsyła **odpowiedź** z danymi. Tak jak kelner: przyjmuje zamówienie, idzie do kuchni, przynosi danie.

### API, czyli „okienko” do serwera

**API** to zestaw adresów, pod które frontend wysyła zapytania. Np.:
- `GET /api/leads/` – daj listę klientów
- `POST /api/leads/next/` – daj mi następnego klienta

**Metody HTTP** – mówią, co chcę zrobić:
- `GET` – pobierz (tylko czytam)
- `POST` – utwórz coś nowego / wykonaj akcję
- `PUT` / `PATCH` – zmień (PUT całość, PATCH tylko część pól)
- `DELETE` – usuń

**CRUD** = Create, Read, Update, Delete – cztery podstawowe operacje na danych (dodaj, odczytaj, zmień, usuń).

**REST API** – API zbudowane właśnie tak: adres mówi *na czym* działam (`/api/leads/`), metoda mówi *co* robię (`GET`, `POST`…).

**JSON** – format, w jakim serwer odsyła dane. Wygląda tak:
```json
{"id": 5, "phone": "500100200", "status": "new", "company_name": "Kowalski Sp. z o.o."}
```
Po prostu pary „nazwa: wartość”.

### Kody odpowiedzi (liczby, które zwraca serwer)

Każda odpowiedź ma liczbę, która mówi, jak poszło:
- **200 OK** – udało się
- **201 Created** – udało się i coś zostało utworzone
- **400 Bad Request** – złe dane (np. termin w przeszłości)
- **401 Unauthorized** – nie jesteś zalogowany (serwer nie wie, kim jesteś)
- **403 Forbidden** – wiem, kim jesteś, ale nie wolno Ci (np. agent próbuje zrobić coś, co może tylko manager)
- **404 Not Found** – nie ma takiej rzeczy
- **409 Conflict** – zapytanie jest dobre, ale nie pasuje do obecnej sytuacji (np. masz zaległe oddzwonienia, więc nie dostaniesz nowego klienta)

### Python – kilka słów, które padają cały czas

- **funkcja** (`def nazwa():`) – kawałek kodu, który coś robi; można go wywołać wiele razy.
- **klasa** (`class Nazwa:`) – „przepis” na obiekt; zbiera dane i funkcje w jedną całość.
- **dziedziczenie** – `class B(A):` znaczy „B to A plus coś więcej”. B dostaje wszystko od A i może dołożyć swoje.
- **metoda** – funkcja wewnątrz klasy.
- **dekorator** – linijka z `@` nad funkcją, np. `@login_required`. Dokleja do funkcji dodatkowe zachowanie (tu: „wpuść tylko zalogowanych”).
- **wyjątek** (`raise`, `try/except`) – sposób na zgłoszenie błędu i jego obsłużenie.

### Django i DRF

- **Django** – framework (gotowy „szkielet”) do stron w Pythonie. Daje gotowe: bazę danych, logowanie, panel admina, adresy.
- **DRF (Django REST Framework)** – dodatek do Django do robienia API.
- **SQLite** – baza danych w jednym pliku (`db.sqlite3`). Baza = tabele jak w Excelu.
- **ORM** – Django pozwala rozmawiać z bazą w Pythonie zamiast w SQL. Piszę `Lead.objects.filter(status="new")`, a Django sam zamienia to na zapytanie do bazy.
- **queryset** – „zapytanie o listę rekordów z bazy”, np. `Lead.objects.all()` = wszyscy klienci.

### Jak idzie jedno zapytanie przez mój kod

Przykład: agent otwiera listę swoich klientów (`GET /api/leads/`).

1. **Przeglądarka** wysyła zapytanie i dołącza token (taki „identyfikator”, skąd serwer wie, kto pyta).
2. **`config/urls.py` i `crm/urls.py`** – serwer patrzy na adres i szuka, kto go obsługuje → `LeadViewSet`.
3. **Uprawnienia** (`crm/permissions.py`) – czy ta osoba w ogóle może tu wejść? Jak nie → 401 / 403.
4. **`get_queryset`** (`crm/roles.py`) – jakich klientów ta osoba może zobaczyć? Agent → tylko swoich, manager → wszystkich.
5. **Filtry, wyszukiwanie, strony** (`crm/filters.py`) – np. tylko status „oddzwonić”, po 20 na stronę.
6. **Serializer** (`crm/serializers.py`) – zamienia rekordy z bazy na JSON.
7. **Odpowiedź** wraca do przeglądarki, JavaScript rysuje tabelkę.

Przy zapisie (np. zapis rozmowy) jest jeszcze krok: serializer **sprawdza dane** (walidacja), a potem logika z `crm/services.py` zapisuje wszystko do bazy.

### Gdzie co leży

- `requirements.txt` – lista bibliotek, których projekt potrzebuje
- `manage.py` – „pilot” do projektu: uruchamianie serwera, testów, migracji
- `config/settings.py` – ustawienia całego projektu
- `config/urls.py` – główne adresy + logowanie
- `crm/` – moja aplikacja, w niej:
  - `models.py` – jak wyglądają tabele w bazie
  - `serializers.py` – zamiana na JSON + sprawdzanie danych
  - `views.py` – co się dzieje po wejściu na dany adres API
  - `urls.py` – lista adresów API
  - `permissions.py` – kto co może
  - `roles.py` – kto jest agentem, kto managerem, kto co widzi
  - `filters.py` – filtrowanie listy klientów
  - `services.py` – „mózg”: losowanie klienta, zapis rozmowy, cofanie, statystyki
  - `tests.py` i `test_*.py` – testy
  - `web_views.py` + `templates/` – zwykłe strony HTML
  - `static/crm/js/` – JavaScript (frontend)
  - `migrations/` – historia zmian w bazie
- pliki `*_api.py` (`work_api.py`, `users_api.py`, `phone_api.py`…) – dodatkowe endpointy zbudowane tak samo jak w `views.py`; to rozbudowa ponad wymagania

---

## Część 2. Wymagania po kolei

### 1. Biblioteki – `requirements.txt`

Lista „klocków”, które instaluję komendą `pip install -r requirements.txt`:
- `Django` – framework
- `djangorestframework` – API
- `djangorestframework_simplejwt` – logowanie tokenem (JWT)
- `django-filter` – filtrowanie list
- `drf-spectacular` – automatyczna dokumentacja API (Swagger)
- `openpyxl` – czytanie i zapis Excela

---

### 2. Modele – `crm/models.py`

**Po ludzku:** model to opis tabeli w bazie. Klasa = tabela, pole = kolumna, jeden obiekt = jeden wiersz.

Przykład (uproszczony):
```python
class Lead(models.Model):
    phone = models.CharField(max_length=30)      # kolumna z tekstem (telefon)
    status = models.CharField(choices=...)       # kolumna z wyborem z listy
    attempts_count = models.PositiveIntegerField(default=0)   # liczba, ile razy dzwoniono
```

Modeli jest 23, ale najważniejsze są te:
- `Product` (linia 12) – taryfa / usługa, którą sprzedajemy
- `Company` (130) – firma klienta (NIP, KRS, REGON, adres)
- `LeadBatch` (164) – paczka klientów, np. jeden wgrany plik Excel
- `Lead` (211) – **klient do obdzwonienia**, najważniejszy model
- `Activity` (331) – jedna rozmowa (wynik, notatka, następny termin)

**Lead** = osoba/firma, do której mamy zadzwonić. Słowo z branży sprzedażowej.

#### Relacje – jak tabele są ze sobą połączone

**ForeignKey (klucz obcy)** – „wiele do jednego”.
Jeden agent ma wielu klientów, ale klient ma jednego opiekuna. W tabeli klientów jest kolumna „id opiekuna”.
```python
owner = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="leads")
```
`Lead` ma 4 takie połączenia (linie 222–249): z paczką, firmą, produktem i opiekunem (agentem).
`owner` pusty (`None`) = klient jest w **puli** (nikt go jeszcze nie prowadzi).

**OneToOneField** – „jeden do jednego”.
- `AgentProfile.user` (481) – każdy użytkownik ma dokładnie jeden profil z ustawieniami (zdjęcie, cel minut itd.)
- `Offer.activity` (678) – jedna rozmowa „wysłałem ofertę” ma dokładnie jedną ofertę

**related_name** – jak się dostać „od drugiej strony”.
Przy `owner` jest `related_name="leads"`, więc mając agenta mogę napisać `agent.leads.all()` → wszyscy jego klienci. Przy rozmowach: `lead.activities.all()` → historia rozmów klienta.

**on_delete** – co się stanie, gdy usunę rzecz, na którą coś wskazuje:
- `SET_NULL` (np. `Lead.owner`) – usuwam agenta → jego klienci **zostają**, tylko pole „opiekun” robi się puste (wracają do puli). Zrobione specjalnie, żeby nie stracić klientów.
- `CASCADE` (np. nagranie rozmowy, linia 828) – usuwam połączenie → nagranie znika razem z nim.

#### Walidatory – pilnują poprawnych danych
- NIP musi mieć 10 cyfr, KRS 10, REGON 9 albo 14 (`Company`, linie 136–147, `RegexValidator` – sprawdza wzorzec tekstu)
- ceny nie mogą być ujemne (`MinValueValidator(0)`)
- cel minut na godzinę od 1 do 60 (linia 507)

#### UniqueConstraint – „to nie może się powtórzyć”
- `WorkDay` (934) – jedna osoba ma jeden wpis „dzień pracy” na jeden dzień
- `SmsReminder` (883) – na jeden umówiony termin idzie najwyżej jeden SMS
- `IncomingSms` (1013) – ten sam SMS nie zapisze się dwa razy

Baza sama odrzuci duplikat.

#### `__str__` i `class Meta` (są w każdym modelu)
- `__str__` – jak obiekt wygląda jako tekst, np. w panelu admina. `Lead` wyświetla się jako „Nazwa firmy (telefon)” (linia 308).
- `class Meta` – dodatkowe ustawienia: polska nazwa tabeli (`verbose_name`) i domyślna kolejność sortowania (`ordering`).

#### Inne
- `Lead.Status` (212) – lista dozwolonych statusów: nowy, do oddzwonienia, zainteresowany, oferta wysłana, sprzedany, bez sprzedaży, nie dzwonić, nieosiągalny.
- `clean()` (325) – zasada: klient „do oddzwonienia” musi mieć termin.

#### Migracje (`crm/migrations/`)
Gdy zmieniam model (np. dodaję kolumnę), Django tworzy plik migracji (`python manage.py makemigrations`), a `python manage.py migrate` zmienia bazę. Coś jak historia zmian w tabelach – jest ich 46.

---

### 3. Serializery – `crm/serializers.py`

**Po ludzku:** serializer to „tłumacz” między bazą a JSON-em:
- przy odczycie: obiekt z bazy → JSON dla przeglądarki,
- przy zapisie: JSON z przeglądarki → **sprawdza, czy dane są poprawne** → obiekt w bazie.

**ModelSerializer** – serializer, który sam bierze pola z modelu, nie muszę ich wypisywać ręcznie. Przykład: `LeadSerializer` (linia 274).

**Pole z innej tabeli:**
```python
company_name = serializers.CharField(source="company.name", read_only=True)
```
W JSON-ie klienta od razu jest nazwa firmy, a nie tylko jej numer id. `read_only` = tylko do odczytu, nie da się tego zmienić przez API.

**SerializerMethodField** – pole, którego nie ma w bazie, tylko jest **wyliczane**. Piszę funkcję `get_<nazwa_pola>`, a jej wynik trafia do JSON-a. Przykład: `last_contact_outcome` – wynik ostatniej rozmowy z klientem (linie 289–303). Nie trzymam tego w tabeli klientów, tylko liczę z historii rozmów.

**Zagnieżdżenie (serializer w serializerze)** – `LeadDetailSerializer` (linia 465):
```python
class LeadDetailSerializer(LeadSerializer):        # wszystko co LeadSerializer, plus:
    activities = ActivitySerializer(many=True, read_only=True)       # lista rozmów
    assignments = LeadAssignmentSerializer(many=True, read_only=True) # historia przypisań
```
`many=True` = to jest lista. Efekt: `GET /api/leads/5/` zwraca klienta **razem** z całą historią rozmów w środku.

#### Walidacja – sprawdzanie danych przed zapisem

**`validate_<pole>`** – sprawdza jedno pole:
```python
def validate_next_contact_at(self, value):          # linia 444
    if value and value < timezone.now():            # jeśli termin jest wcześniej niż "teraz"
        raise serializers.ValidationError("Termin kolejnego kontaktu nie może być w przeszłości.")
    return value
```
Też `validate_phone` (420) – sprawdza numer telefonu.

**`validate`** – sprawdza kilka pól naraz, gdy zasada zależy od więcej niż jednego pola:
- `LeadSerializer.validate` (452) – status „Do oddzwonienia” albo „Zainteresowany” **musi** mieć termin. Przy częściowej zmianie (PATCH) brakujące pola bierze z tego, co już jest w bazie.
- `ActivitySerializer.validate` (219) – np. rozmowa z wynikiem „Sprzedane” musi mieć listę sprzedanych produktów, a „Wysłana oferta” musi mieć termin, kiedy zadzwonić ponownie.

Jak coś się nie zgadza → serwer zwraca **400** z opisem błędu po polsku.

---

### 4. Widoki (ViewSety) i router

**Po ludzku:** widok to kod, który się wykonuje, gdy ktoś wejdzie na dany adres. **ViewSet** to klasa, która obsługuje od razu cały zestaw adresów dla jednej rzeczy.

**ModelViewSet** daje gotowy CRUD:
- `GET /api/leads/` – lista
- `GET /api/leads/5/` – jeden klient
- `POST /api/leads/` – dodaj
- `PUT/PATCH /api/leads/5/` – zmień
- `DELETE /api/leads/5/` – usuń

**Router** (`DefaultRouter` w `crm/urls.py`) – sam tworzy te adresy. Wystarczy linijka:
```python
router.register("leads", views.LeadViewSet)
```
Tak samo zarejestrowane są: produkty, firmy, paczki, klienci, rozmowy, przypisania, użytkownicy.

#### `LeadViewSet` (`views.py:289`) – najważniejsza klasa, prawie wszystkie wymagania w jednym miejscu
```python
class LeadViewSet(OwnerScopedMixin, viewsets.ModelViewSet):
    queryset = Lead.objects.select_related("product", "company", "owner", "batch", ...)   # skąd brać dane (+ optymalizacja)
    permission_classes = [IsAgentOrManager, IsLeadOwnerOrManager]  # kto może
    filterset_class = LeadFilter                                    # filtry
    search_fields = ["contact_name", "phone", "email", "company__name", ...]  # po czym można szukać
    ordering_fields = ["next_contact_at", "created_at", ...]       # po czym można sortować
```

- **`get_serializer_class`** (306) – wybiera serializer zależnie od sytuacji:
  - lista klientów → zwykły `LeadSerializer` (lekki, szybki),
  - jeden klient → `LeadDetailSerializer` (z całą historią).
  Po co: lista 20 klientów z pełną historią każdego byłaby ciężka i wolna. Historia jest potrzebna dopiero, gdy klikam w jednego klienta.
- **`get_permissions`** (311) – usuwanie i przepisywanie klientów tylko dla managera.
- **`perform_create`** (318) – co się dzieje przy dodaniu klienta: dodał agent → klient od razu jest jego; dodał manager → klient trafia do puli.
- **`@action`** – dodatkowy adres poza CRUD-em. Np. `@action(... url_path="next")` daje `POST /api/leads/next/`.

---

### 5. Szybkie pobieranie danych – `select_related` / `prefetch_related`

**Problem (tzw. N+1):** pobieram listę 20 klientów (1 zapytanie do bazy). Potem dla każdego wyświetlam nazwę firmy – i Django dla każdego osobno pyta bazę o firmę (+20 zapytań), o agenta (+20), o produkt (+20). Wychodzi ponad 60 zapytań zamiast jednego.

**Rozwiązanie:**
- **`select_related`** – „pobierz od razu też firmę, agenta i produkt” – baza łączy tabele (JOIN) i wszystko przychodzi **jednym** zapytaniem. Działa dla ForeignKey / OneToOne. U mnie: `views.py:290` (klienci) i `views.py:536` (rozmowy).
- **`prefetch_related`** – to samo dla relacji „wiele” (np. lista rozmów klienta): jedno dodatkowe zapytanie na wszystkie naraz, a nie po jednym na każdego klienta.

---

### 6. Logowanie – JWT

**Po ludzku:** loguję się raz loginem i hasłem, a serwer daje mi **token** – coś jak opaska na festiwalu. Potem przy każdym zapytaniu pokazuję opaskę, zamiast podawać hasło od nowa.

Token to długi ciąg znaków, podpisany przez serwer – nie da się go podrobić.

Są dwa tokeny:
- **access** – krótko ważny (ok. 5 min), dołączam do każdego zapytania
- **refresh** – dłużej ważny, służy tylko do wzięcia nowego access, jak stary wygaśnie (bez ponownego wpisywania hasła)

Gdzie to jest:
- `config/settings.py:187` – ustawienie: logowanie przez JWT, a domyślnie wszystko wymaga zalogowania (bez tokena → **401**)
- `config/urls.py`:
  - `/api/token/` – logowanie (login + hasło → tokeny)
  - `/api/token/refresh/` – nowy access
  - `/api/me/` – „kim jestem” (kod w `crm/me_view.py`)
- `CrmTokenSerializer` (`config/urls.py:11`) – dopisuję do tokena własne informacje: login, imię i nazwisko, rola. Frontend od razu wie, kto jest zalogowany.
- `LoginView` – maksymalnie 10 prób logowania na minutę z jednego adresu IP, żeby nikt nie zgadywał haseł w kółko.
- frontend: `app.js:100` – JavaScript dokleja token do każdego zapytania (`Authorization: Bearer <token>`), a `app.js:37` – gdy token wygaśnie, sam bierze nowy przez refresh.

---

### 7. Role i to, kto co widzi (`models.Q`)

**Role** to zwykłe grupy użytkowników w Django: „Agent” i „Manager” (tworzy je komenda `python manage.py setup_roles`). Superuser (administrator) też liczy się jako manager.

W `crm/roles.py`:
- `is_manager` (linia 7) – czy ktoś jest managerem
- `is_agent` (14) – czy ktoś jest agentem
- **`visible_to`** (19) – kto co widzi:
```python
def visible_to(user, queryset, owner_lookup="owner", also=None):
    if is_manager(user):
        return queryset                    # manager: wszystko
    rule = Q(owner=user)                   # agent: tylko tam, gdzie on jest opiekunem
    if also is not None:
        rule |= also                       # |= znaczy "LUB": albo pierwszy warunek, albo drugi
    return queryset.filter(rule)           # zwróć tylko pasujące
```

**`Q`** – sposób na zapisanie warunku do bazy, który można łączyć: `|` = LUB, `&` = I, `~` = NIE.

**`OwnerScopedMixin`** (`views.py:98`) – mała klasa, którą „doklejam” do widoków (mixin = klocek do dziedziczenia). Ma metodę `get_queryset`, która woła `visible_to`. Używają jej widoki klientów, rozmów i przypisań – dzięki temu zasada „agent widzi tylko swoje” jest w jednym miejscu, a nie powtórzona trzy razy.

**`get_queryset`** – metoda widoku, która mówi „z jakich rekordów w ogóle korzystam”. Jeśli rekordu tu nie ma, dla tej osoby on po prostu nie istnieje.

Przykład z LUB – `ActivityViewSet.also_visible` (`views.py:542`): agent widzi rozmowy **swoich klientów LUB rozmowy, które sam przeprowadził** (`Q(agent=user)`). Po co: jeśli manager przepisze klienta innemu agentowi, pierwszy agent dalej widzi w historii swoje dzisiejsze rozmowy.

Efekt: agent pyta o cudzego klienta (`GET /api/leads/7/`) → dostaje **404**, bo z jego punktu widzenia takiego klienta nie ma.

---

### 8. Własne uprawnienia – `crm/permissions.py`

**Po ludzku:** uprawnienie to „ochroniarz” przy wejściu do widoku – sprawdza, czy wpuścić. Wymagane były min. 2 własne klasy, mam 4:

- `IsAgentOrManager` (linia 6) – trzeba mieć jakąkolwiek rolę. Zalogowany, ale bez roli → **403**.
- `IsManager` (15) – tylko manager.
- `IsManagerOrReadOnly` (22) – czytać może każdy z rolą, zmieniać tylko manager. Np. produkty: agent widzi taryfy, ale nie może zmienić cen.
- `IsLeadOwnerOrManager` (33) – sprawdza **konkretnego klienta**: wpuszcza tylko jego opiekuna albo managera.

Każda dziedziczy po `BasePermission` (gotowa klasa z DRF) i nadpisuje jedną metodę:
- `has_permission` – sprawdzane **przed** szukaniem konkretnego rekordu: „czy w ogóle możesz wejść w ten adres?”
- `has_object_permission` – sprawdzane **dla konkretnego rekordu**: „czy ten klient jest Twój?”

Przykład:
```python
class IsManager(BasePermission):
    def has_permission(self, request, view):
        return is_manager(request.user)     # True = wpuść, False = 403
```

---

### 9. Endpointy „ponad CRUD” – najciekawsza część

Endpoint = jeden adres API. Tu są te, które robią coś więcej niż zwykłe dodaj/zmień/usuń.

Dwa pojęcia, które tu padają:
- **transakcja (`transaction.atomic()`)** – „wszystko albo nic”. Kilka zapisów do bazy traktuję jak jeden. Jeśli w połowie coś się wywali, baza cofa się do stanu sprzed – nie zostaje nic „w połowie zapisane”. Jak przelew w banku: pieniądze albo zejdą z jednego konta i wpłyną na drugie, albo nic się nie stanie.
- **blokada wiersza (`select_for_update()`)** – „zajmuję ten rekord, nikt inny go teraz nie zmienia, dopóki nie skończę”. Jak kartka „zajęte” na drzwiach.

#### a) „Następny klient” – `POST /api/leads/next/`
Widok: `views.py:331`, logika: funkcja `claim_next_lead` w `services.py:213`.

Co się dzieje:
1. Czy agent ma zaległe oddzwonienia? Tak → **409** („najpierw oddzwoń”).
2. Buduje pulę: klienci bez opiekuna, status „nowy”, bez tych, których ten agent już kiedyś miał.
3. Losuje jednego.
4. **W transakcji** (linia 251) przypisuje go agentowi, ale **z warunkiem**: „tylko jeśli ten klient dalej nie ma opiekuna”:
   ```python
   Lead.objects.filter(id=lead_id, owner__isnull=True).update(owner=user, ...)
   ```
   Po co: jeśli dwóch agentów kliknie w tej samej sekundzie i wylosuje tego samego klienta, baza wykona to tylko raz. Pierwszy dostaje klienta, drugiemu „nic się nie zmieniło” i losuje kolejnego. Nikt nie dzwoni do tej samej firmy dwa razy.
   W tej samej transakcji zapisuje się wpis do historii przypisań – albo zapiszą się oba, albo żaden.
5. Pula pusta → **404**.

#### b) „Cofnij” – `POST /api/activities/{id}/undo/`
Widok: `views.py:601`, logika: `undo_activity` w `services.py:309`.

Agent zapisał rozmowę i zorientował się, że kliknął zły wynik. Ma chwilę, żeby cofnąć.
- `select_for_update()` (linie 317–318) blokuje rozmowę i klienta, żeby nikt ich w tym czasie nie zmienił.
- Sprawdza: czy to jego zapis, czy minęło mniej niż 30 sekund, czy to ostatni wpis, czy nikt nie przejął klienta. Coś nie gra → **409**.
- Przywraca klienta do stanu sprzed zapisu (stan był zapamiętany przy zapisie) i usuwa wpis.
- Podobna rzecz: „Przywróć do dzwonienia” – `reopen_lead` (`services.py:350`), zamknięty klient wraca do pracy.

#### c) Zapis rozmowy – `POST /api/activities/`
Widok: `views.py:559`, logika: `register_activity` w `services.py:450`, cały w transakcji.

Jednym kliknięciem „Zapisz”:
- zapisuje rozmowę do historii,
- zwiększa licznik prób,
- zmienia status klienta (np. „zainteresowany”),
- ustawia następny termin (np. „nie odebrał” → system sam ustawia kolejną próbę innego dnia o dobrej godzinie),
- przy sprzedaży zapisuje, co sprzedano i za ile.

#### d) Statystyki – `GET /api/stats/`
Widok: `StatsViewSet` (`views.py:818`), liczenie: `build_stats` (`services.py:1154`) i `agent_stats` (977).

**Agregacja** = liczenie podsumowań (ile, suma, średnia) **w bazie**, a nie w Pythonie – baza robi to dużo szybciej.
```python
calls=Count("id", filter=~Q(outcome__in=NON_CALL_OUTCOMES)),   # ile rozmów
sold=Count("id", filter=Q(outcome=Outcome.SOLD)),              # ile sprzedanych
...aggregate(total=Sum("total"))                               # suma sprzedaży
```
`Count` – policz, `Sum` – zsumuj, `filter=Q(...)` – licz tylko te, które spełniają warunek. Dzięki temu kilka liczników (rozmowy, sprzedane, odmowy…) wychodzi z **jednego** zapytania.

---

### 10. Filtrowanie, wyszukiwanie, stronicowanie

Włączone dla całego API w `config/settings.py:194`. Lista pokazuje po 20 rekordów na stronę.

W adresie po znaku `?` dopisuję, czego chcę:
```
/api/leads/?status=callback&attempts_min=1&search=kowalski&ordering=-created_at&page=2
```
= klienci „do oddzwonienia”, z co najmniej 1 próbą, w których występuje „kowalski”, od najnowszych, druga strona.

`LeadFilter` (`crm/filters.py:8`) – jakie filtry są dostępne:
- zwykłe: `status`, `owner` (opiekun), `batch` (paczka), `product`
- `pool=true` – tylko klienci w puli (bez opiekuna)
- **zakresowe** (od–do):
  - `next_contact_from` / `next_contact_to` – termin kontaktu od / do
  - `created_from` / `created_to` – data dodania od / do
  - `attempts_min` / `attempts_max` – liczba prób od / do
  
  W kodzie to `lookup_expr="gte"` (większe lub równe, czyli „od”) i `lookup_expr="lte"` (mniejsze lub równe, czyli „do”).
- `overdue=true` – zaległe (termin już minął), własna funkcja `filter_overdue`

- `search=` – szuka tekstu w imieniu, telefonie, mailu, nazwie firmy, NIP-ie, KRS-ie
- `ordering=` – sortowanie (minus na początku = odwrotnie)
- `page=` – numer strony, `page_size=` – ile na stronę (max 500), ustawione w `crm/pagination.py`

---

### 11. Swagger – dokumentacja API

Adres: `/api/docs/`. To strona, która **sama się tworzy z mojego kodu** (biblioteka drf-spectacular) i pokazuje wszystkie adresy API. Można je tam klikać i testować bez pisania kodu.

`@extend_schema` – dekorator nad widokiem (np. `views.py:324`), w którym dopisuję rzeczy, których Swagger sam by nie zgadł: jakie parametry przyjmuje, co może zwrócić (np. 404 albo 409).

Jak używać:
1. `POST /api/token/` → wpisuję login i hasło → dostaję `access`
2. przycisk **Authorize** → wklejam token (bez słowa „Bearer”)
3. teraz mogę klikać endpointy jako zalogowany użytkownik

---

### 12. Testy

**Po ludzku:** test to mały program, który sprawdza mój program. Np. „zaloguj się jako agent, poproś o cudzego klienta, sprawdź, że dostałeś odmowę”. Jak ktoś coś zepsuje, test od razu krzyknie.

Mam **675 testów**, wszystkie przechodzą. Uruchomienie: `python manage.py test` (trwa ok. 5 sekund).

Testy działają na **osobnej, tymczasowej bazie** – nie ruszają prawdziwych danych. Po testach baza jest kasowana.

`CrmTestBase` (`tests.py:30`) – wspólny początek dla testów: tworzy grupy, dwóch agentów, managera i użytkownika bez roli. Dziedziczy po `APITestCase` (gotowa klasa z DRF do testowania API). `force_authenticate` = „udaj, że ten użytkownik jest zalogowany” (bez wysyłania hasła).

Przykład testu:
```python
def test_unauthenticated_request_returns_401(self):      # tests.py:62
    response = self.api().get("/api/leads/")              # pytam o klientów bez logowania
    self.assertEqual(response.status_code, 401)           # sprawdzam, że dostałem 401
```

Testy na każdy wymagany kod:
- 200 – agent dostaje klienta z puli (`tests.py:238`)
- 201 – dodanie czegoś nowego, np. `tests.py:118`
- 400 – złe dane, np. `tests.py:196`
- 401 – bez logowania (`tests.py:62`)
- 403 – brak uprawnień, np. `tests.py:108`
- 404 – pusta pula (`tests.py:253`)
- 409 – zaległe oddzwonienie blokuje nowego klienta (`tests.py:261`)

---

### 13. Widok MVT (Lab 3) – `/crm/leads/`

**MVT** = Model – View – Template:
- **Model** – dane (z `models.py`)
- **View** – funkcja, która je pobiera
- **Template** – szablon HTML, który je wyświetla

To „klasyczny” sposób Django: serwer sam składa gotową stronę HTML (zamiast wysyłać JSON do JavaScriptu).

Kod (`web_views.py:11`):
```python
@login_required                                  # tylko dla zalogowanych
def lead_list(request):
    leads = visible_to(request.user, Lead.objects...)   # agent widzi tylko swoich
    return render(request, "crm/lead_list.html", {"leads": leads})   # wstaw dane do szablonu HTML
```
Szablon: `crm/templates/crm/lead_list.html`. Żeby to zobaczyć, trzeba się zalogować przez `/admin/`.

---

### 14. README

`README.md` – opis projektu i instrukcja uruchomienia krok po kroku:
1. `python -m venv .venv` – tworzy osobne środowisko Pythona tylko dla tego projektu (żeby biblioteki nie mieszały się z innymi projektami)
2. włączenie środowiska
3. `pip install -r requirements.txt` – instalacja bibliotek
4. `python manage.py migrate` – tworzy tabele w bazie
5. `python manage.py seed_demo` – wrzuca przykładowe dane i konta
6. `python manage.py runserver` – uruchamia serwer

Na górze README jest też tabelka: wymaganie → gdzie jest w kodzie.

---

## Część 3. Możliwe pytania i odpowiedzi

**Czym się różni ForeignKey od OneToOneField?**
ForeignKey to „wiele do jednego” – wielu klientów ma jednego agenta. OneToOne to „jeden do jednego” – jeden użytkownik ma jeden profil.

**Co się stanie, jak usunę agenta?**
Klient ma `on_delete=SET_NULL`, więc klienci zostają i wracają do puli. W praktyce w aplikacji kont się nie usuwa, tylko dezaktywuje, a manager decyduje, co z klientami – żeby nie stracić historii.

**Po co related_name?**
Żeby wygodnie dostać się od drugiej strony relacji: `agent.leads.all()` zamiast domyślnego `agent.lead_set.all()`.

**Gdzie jest walidacja? Czym się różni validate_pole od validate?**
W serializerach. `validate_pole` sprawdza jedno pole (termin nie w przeszłości), `validate` sprawdza kilka pól razem (status „oddzwonić” wymaga terminu). Do tego walidatory w modelach (NIP 10 cyfr).

**Czemu dwa serializery dla klienta?**
Lista ma być lekka i szybka, a szczegóły z całą historią. `get_serializer_class` wybiera odpowiedni.

**Co to jest problem N+1?**
Pobieram listę, a potem dla każdego elementu osobno pytam bazę o powiązane dane – zamiast 1 zapytania robi się kilkadziesiąt. `select_related` pobiera wszystko naraz.

**Jak to jest, że agent nie widzi cudzych klientów?**
Dwa zabezpieczenia: `get_queryset` (przez `visible_to` z `Q`) od razu filtruje listę do jego klientów, a `IsLeadOwnerOrManager` sprawdza każdego pojedynczego klienta. Manager przechodzi oba.

**Co jak dwóch agentów kliknie „Następny klient” w tym samym momencie?**
Przypisanie jest w transakcji i z warunkiem „tylko jeśli klient dalej nie ma opiekuna”. Baza wykona to raz – drugi agent dostanie innego klienta.

**Po co select_for_update?**
Przy cofaniu rozmowy – blokuje klienta i rozmowę, żeby w trakcie cofania nikt inny ich nie zmienił.

**401 a 403?**
401 – serwer nie wie, kim jesteś (brak tokena). 403 – wie, ale nie masz prawa.

**Jak działa JWT?**
Logowanie na `/api/token/` daje dwa tokeny. Access dołączam do każdego zapytania w nagłówku, refresh służy do wzięcia nowego access. Serwer nie pamięta sesji – sprawdza podpis tokena. W tokenie są też moje dodatkowe dane: login, imię, rola.

**Czemu SQLite?**
Było w wymaganiach i wystarcza dla małego zespołu. Django ukrywa bazę za ORM-em, więc zmiana na np. PostgreSQL to zmiana w ustawieniach, nie w kodzie.

**Po co osobny plik services.py?**
Widok tylko przyjmuje zapytanie i oddaje odpowiedź. Cała logika (losowanie, zapis rozmowy, statystyki) jest osobno, żeby dało się jej używać w kilku miejscach (API, komendy, testy) i łatwiej ją testować.

---

## Część 4. Plan pokazu (ok. 10 minut)

Dzień wcześniej, w terminalu w folderze projektu:
```powershell
.\.venv\Scripts\Activate.ps1
```
```powershell
python manage.py seed_demo --reset
```
```powershell
python manage.py test
```
```powershell
python manage.py runserver
```
(1 – włącza środowisko, 2 – świeże dane demo, 3 – testy, 4 – uruchamia serwer)

Kolejność:
1. **Aplikacja** – `http://127.0.0.1:8000/crm/`, logowanie jako `agent1`: „Następny klient”, zapis rozmowy, „Cofnij”. Potem `manager1`: zespół, raporty.
2. **Swagger** – `/api/docs/`:
   - `POST /api/token/` jako agent1 → kopiuję `access` → Authorize
   - `GET /api/leads/` – widać tylko jego klientów; pokazać filtr `attempts_min=1`
   - `POST /api/leads/next/` → 200
   - jako `agent2` → `POST /api/leads/next/` → 409 (ma zaległe oddzwonienie)
   - jako `agent3` → `GET /api/leaderboard/` → 403 (ma wyłączony ranking)
3. **Kod**, po kolei: `models.py` → `serializers.py` → `views.py` (LeadViewSet) → `permissions.py` → `roles.py` (visible_to) → `services.py` (claim_next_lead, undo_activity) → `filters.py`
4. **Testy na żywo** – `python manage.py test` → „Ran 675 tests … OK”
5. **`/crm/leads/`** – widok MVT (najpierw logowanie przez `/admin/`)

Hasło do kont demo jest w README.

---

## Słowniczek – szybkie przypomnienie

- **API** – zestaw adresów, przez które frontend (albo inny program) rozmawia z serwerem.
- **REST** – sposób budowania API: adres mówi *na czym* działam (`/api/leads/`), metoda HTTP mówi *co* robię.
- **Endpoint** – jeden konkretny adres API, np. `POST /api/leads/next/`.
- **CRUD** – Create, Read, Update, Delete: dodaj, odczytaj, zmień, usuń. Cztery podstawowe operacje na danych.
- **GET / POST / PUT / PATCH / DELETE** – metody HTTP: pobierz / utwórz / zmień całość / zmień część / usuń.
- **JSON** – format danych w odpowiedzi, pary „nazwa: wartość”, np. `{"phone": "500100200"}`.
- **Kody odpowiedzi** – 200 ok, 201 utworzono, 400 złe dane, 401 niezalogowany, 403 brak uprawnień, 404 nie ma, 409 konflikt ze stanem.
- **Frontend / backend** – to, co widać w przeglądarce / program na serwerze, który trzyma dane.
- **Django** – framework w Pythonie do robienia stron (gotowy szkielet: baza, logowanie, admin).
- **DRF (Django REST Framework)** – dodatek do Django do robienia API.
- **Framework** – gotowy szkielet aplikacji, do którego dopisuję swoje rzeczy.
- **Biblioteka** – gotowy kod do użycia (np. openpyxl do Excela).
- **venv** – osobne środowisko Pythona dla jednego projektu, żeby biblioteki się nie mieszały.
- **Baza danych / SQLite** – miejsce na dane w tabelach; SQLite to baza w jednym pliku.
- **SQL** – język zapytań do bazy.
- **ORM** – pisanie zapytań do bazy w Pythonie zamiast w SQL (`Lead.objects.filter(...)`).
- **Model** – klasa opisująca tabelę w bazie.
- **Migracja** – plik z opisem zmiany w tabelach; `migrate` wprowadza ją do bazy.
- **Queryset** – zapytanie o listę rekordów z bazy.
- **ForeignKey** – połączenie „wiele do jednego” (wielu klientów → jeden agent).
- **OneToOneField** – połączenie „jeden do jednego” (użytkownik ↔ profil).
- **related_name** – nazwa, pod którą dostaję się do relacji od drugiej strony (`agent.leads`).
- **on_delete** – co zrobić z powiązanymi rekordami przy usuwaniu (`SET_NULL` – wyczyść pole, `CASCADE` – usuń też je).
- **Walidator / walidacja** – sprawdzenie, czy dane są poprawne, zanim trafią do bazy.
- **UniqueConstraint** – zasada w bazie „ta kombinacja nie może się powtórzyć”.
- **Serializer** – „tłumacz” między obiektem z bazy a JSON-em, przy okazji sprawdza dane.
- **SerializerMethodField** – pole w JSON-ie wyliczane funkcją, którego nie ma w bazie.
- **View / widok** – kod wykonywany po wejściu na dany adres.
- **ViewSet / ModelViewSet** – klasa obsługująca od razu cały CRUD dla jednej rzeczy.
- **Router** – sam tworzy adresy dla ViewSetów.
- **Mixin** – mała klasa-klocek, którą doklejam do innych klas przez dziedziczenie.
- **Dekorator** – linijka z `@` nad funkcją, która dodaje jej zachowanie (`@login_required`, `@action`).
- **JWT (JSON Web Token)** – podpisany „bilet” od serwera po zalogowaniu; dołączam go do każdego zapytania zamiast hasła.
- **Access / refresh token** – krótki bilet do zapytań / dłuższy bilet do brania nowego access.
- **Uwierzytelnianie** – sprawdzenie, *kim* jesteś (logowanie, token) → jak nie, 401.
- **Autoryzacja / uprawnienia** – sprawdzenie, *co ci wolno* → jak nie, 403.
- **Permission (BasePermission)** – klasa „ochroniarz”, która decyduje, czy wpuścić do widoku.
- **Rola / grupa** – Agent albo Manager; w Django to grupy użytkowników.
- **Q** – warunek do bazy, który można łączyć: `|` LUB, `&` I, `~` NIE.
- **Transakcja (`transaction.atomic`)** – kilka zapisów jako jeden: wszystko albo nic.
- **select_for_update** – blokada rekordu na czas transakcji, żeby nikt inny go nie zmienił.
- **N+1** – problem: osobne zapytanie do bazy dla każdego elementu listy.
- **select_related / prefetch_related** – pobierz powiązane dane od razu, mniej zapytań.
- **Agregacja (Count, Sum)** – liczenie podsumowań (ile, suma) w bazie.
- **Filtrowanie / wyszukiwanie / sortowanie / paginacja** – zawężenie listy / szukanie tekstu / kolejność / dzielenie na strony.
- **gte / lte** – „większe lub równe” (od) / „mniejsze lub równe” (do).
- **Swagger / OpenAPI** – automatyczna, klikalna dokumentacja API (`/api/docs/`).
- **Test / APITestCase** – program sprawdzający, czy mój program działa dobrze.
- **MVT** – Model, View, Template: dane, kod który je pobiera, szablon HTML który je pokazuje.
- **Szablon (template)** – plik HTML z miejscami na dane.
- **Lead** – potencjalny klient, do którego trzeba zadzwonić.
- **Pula** – klienci, których jeszcze nikt nie prowadzi (bez opiekuna).
