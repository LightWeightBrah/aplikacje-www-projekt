"""Nieodebrany umówiony kontakt: lead jest śledzony, a nie zostaje zaległy w nieskończoność."""

from datetime import timedelta

from django.utils import timezone

from .models import Lead
from .rules import callback_retry_at, get_rules
from .tests import CrmTestBase


class MissedCallTests(CrmTestBase):
    def post(self, lead, outcome, **extra):
        body = {"lead": lead.pk, "outcome": outcome}
        body.update(extra)
        return self.api(self.agent1).post("/api/activities/", body, format="json")

    def appointment(self, minutes, status=Lead.Status.INTERESTED):
        when = timezone.now() + timedelta(minutes=minutes)
        return self.make_lead(
            owner=self.agent1,
            status=status,
            next_contact_at=when,
            agreed_contact_at=when,
            next_contact_note="Wycena",
        )

    def test_no_answer_after_agreed_time_counts_as_missed_and_schedules_retry(self):
        lead = self.appointment(-30)
        agreed = lead.agreed_contact_at
        before = timezone.now()
        r = self.post(lead, "no_answer")
        self.assertEqual(r.status_code, 201)
        lead.refresh_from_db()
        self.assertEqual(lead.missed_calls, 1)
        self.assertEqual(lead.agreed_contact_at, agreed)
        self.assertEqual(lead.status, Lead.Status.INTERESTED)
        self.assertEqual(lead.next_contact_note, "Wycena")
        # 1. próba wg ustawień (domyślnie za 15 min, w godzinach i dniach pracy)
        expected = callback_retry_at(get_rules(), 0, before)
        self.assertLess(abs((lead.next_contact_at - expected).total_seconds()), 60)
        self.assertGreaterEqual(lead.next_contact_at, before + timedelta(minutes=15))

    def test_lead_is_not_overdue_after_missed_call_so_next_lead_can_be_taken(self):
        lead = self.appointment(-30)
        self.post(lead, "no_answer")
        self.make_lead(owner=None)
        r = self.api(self.agent1).post("/api/leads/next/")
        self.assertEqual(r.status_code, 200)

    def test_agent_can_choose_retry_time(self):
        lead = self.appointment(-10)
        when = timezone.now() + timedelta(days=1)
        self.post(lead, "no_answer", next_contact_at=when.isoformat())
        lead.refresh_from_db()
        self.assertEqual(lead.next_contact_at, when)
        self.assertEqual(lead.missed_calls, 1)

    def test_missed_calls_accumulate(self):
        lead = self.appointment(-30)
        self.post(lead, "no_answer")
        Lead.objects.filter(pk=lead.pk).update(
            next_contact_at=timezone.now() - timedelta(minutes=1)
        )
        self.post(lead, "no_answer")
        lead.refresh_from_db()
        self.assertEqual(lead.missed_calls, 2)

    def test_early_call_does_not_count_and_keeps_appointment(self):
        lead = self.appointment(180)
        original = lead.next_contact_at
        self.post(lead, "no_answer")
        lead.refresh_from_db()
        self.assertEqual(lead.missed_calls, 0)
        self.assertEqual(lead.next_contact_at, original)

    def test_no_answer_without_appointment_is_not_a_missed_appointment(self):
        # zwykła nieodebrana próba nie jest „nieodebranym umówionym kontaktem”;
        # system tylko proponuje ponowną próbę (szczegóły: test_retry.py)
        lead = self.make_lead(owner=self.agent1)
        self.post(lead, "no_answer")
        lead.refresh_from_db()
        self.assertEqual(lead.missed_calls, 0)
        self.assertIsNone(lead.agreed_contact_at)
        self.assertIsNotNone(lead.next_contact_at)

    def test_conversation_resets_counter_and_stores_new_agreement(self):
        lead = self.appointment(-30)
        self.post(lead, "no_answer")
        when = timezone.now() + timedelta(days=2)
        self.post(lead, "callback", next_contact_at=when.isoformat(), next_contact_note="Decyzja")
        lead.refresh_from_db()
        self.assertEqual(lead.missed_calls, 0)
        self.assertEqual(lead.agreed_contact_at, when)

    def test_closing_the_lead_clears_tracking(self):
        lead = self.appointment(-30)
        self.post(lead, "no_answer")
        self.post(lead, "refused")
        lead.refresh_from_db()
        self.assertEqual(lead.missed_calls, 0)
        self.assertIsNone(lead.agreed_contact_at)
        self.assertIsNone(lead.next_contact_at)

    def test_api_exposes_fields_read_only(self):
        lead = self.appointment(-30)
        self.post(lead, "no_answer")
        r = self.api(self.agent1).get(f"/api/leads/{lead.pk}/")
        self.assertEqual(r.data["missed_calls"], 1)
        self.assertIn("agreed_contact_at", r.data)
        r = self.api(self.manager).patch(
            f"/api/leads/{lead.pk}/", {"missed_calls": 9}, format="json"
        )
        lead.refresh_from_db()
        self.assertEqual(lead.missed_calls, 1)


class TopicTests(CrmTestBase):
    """Sprawa (next_contact_note) jest opcjonalna i zapamiętywana między rozmowami."""

    def post(self, lead, outcome, **extra):
        body = {"lead": lead.pk, "outcome": outcome}
        body.update(extra)
        return self.api(self.agent1).post("/api/activities/", body, format="json")

    def test_callback_without_topic_is_accepted(self):
        lead = self.make_lead(owner=self.agent1)
        when = timezone.now() + timedelta(days=1)
        r = self.post(lead, "callback", next_contact_at=when.isoformat())
        self.assertEqual(r.status_code, 201)
        lead.refresh_from_db()
        self.assertEqual(lead.status, Lead.Status.CALLBACK)
        self.assertEqual(lead.next_contact_note, "")

    def test_topic_is_kept_when_new_term_has_no_topic_field(self):
        lead = self.make_lead(owner=self.agent1, next_contact_note="Wycena")
        when = timezone.now() + timedelta(days=2)
        self.post(lead, "callback", next_contact_at=when.isoformat())
        lead.refresh_from_db()
        self.assertEqual(lead.next_contact_note, "Wycena")
        self.assertEqual(lead.next_contact_at, when)

    def test_empty_topic_clears_it_and_new_topic_replaces_it(self):
        lead = self.make_lead(owner=self.agent1, next_contact_note="Wycena")
        when = timezone.now() + timedelta(days=2)
        self.post(lead, "callback", next_contact_at=when.isoformat(), next_contact_note="")
        lead.refresh_from_db()
        self.assertEqual(lead.next_contact_note, "")
        self.post(lead, "interested", next_contact_at=when.isoformat(), next_contact_note="Oferta")
        lead.refresh_from_db()
        self.assertEqual(lead.next_contact_note, "Oferta")


class ActivityTimelineTests(CrmTestBase):
    """Historia pokazuje, na kiedy był umówiony kontakt i na kiedy ustawiono następny."""

    def post(self, lead, outcome, **extra):
        body = {"lead": lead.pk, "outcome": outcome}
        body.update(extra)
        return self.api(self.agent1).post("/api/activities/", body, format="json")

    def test_missed_call_records_planned_time_and_automatic_retry(self):
        planned = timezone.now() - timedelta(minutes=10)
        lead = self.make_lead(owner=self.agent1, status=Lead.Status.INTERESTED, next_contact_at=planned)
        r = self.post(lead, "no_answer")
        self.assertEqual(r.status_code, 201)
        activity = lead.activities.get()
        self.assertEqual(activity.planned_at, planned)
        lead.refresh_from_db()
        self.assertEqual(activity.rescheduled_to, lead.next_contact_at)
        # 1. próba wg ustawień (domyślnie za 15 min, przesunięta w godziny i dni pracy)
        self.assertGreaterEqual(activity.rescheduled_to, timezone.now() + timedelta(minutes=14))

    def test_explicit_new_term_is_recorded(self):
        planned = timezone.now() - timedelta(minutes=10)
        lead = self.make_lead(owner=self.agent1, next_contact_at=planned)
        when = timezone.now() + timedelta(days=1)
        self.post(lead, "no_answer", next_contact_at=when.isoformat())
        activity = lead.activities.get()
        self.assertEqual(activity.planned_at, planned)
        self.assertEqual(activity.rescheduled_to, when)

    def test_notes_and_leads_without_term_have_no_timeline(self):
        lead = self.make_lead(owner=self.agent1, next_contact_at=timezone.now() + timedelta(days=1))
        self.post(lead, "note", note="Tylko notatka")
        self.assertIsNone(lead.activities.get().planned_at)
        other = self.make_lead(owner=self.agent1)
        self.post(other, "no_answer")
        act = other.activities.get()
        self.assertIsNone(act.planned_at)
        self.assertIsNotNone(act.rescheduled_to)   # automatyczna ponowna próba

    def test_api_exposes_timeline_read_only(self):
        planned = timezone.now() - timedelta(minutes=10)
        lead = self.make_lead(owner=self.agent1, next_contact_at=planned)
        self.post(lead, "no_answer")
        r = self.api(self.agent1).get(f"/api/leads/{lead.pk}/")
        item = r.data["activities"][0]
        self.assertIsNotNone(item["planned_at"])
        self.assertIsNotNone(item["rescheduled_to"])
        r = self.post(lead, "no_answer", planned_at="2020-01-01T00:00:00Z")
        self.assertNotEqual(lead.activities.first().planned_at.year, 2020)


class WeakCallbackTests(MissedCallTests):
    """„Proszę zadzwonić później” bez rozmowy o ofercie, a potem nie odebrał: zwykła ponowna próba
    (inna pora, zwykle inny dzień), w kolejce razem z „Nie odebrali”, a nie co 15 minut / co godzinę."""

    def weak(self, minutes=-30, knows=False):
        lead = self.appointment(minutes, status=Lead.Status.CALLBACK)
        Lead.objects.filter(pk=lead.pk).update(knows_caller=knows)
        lead.refresh_from_db()
        return lead

    def test_weak_callback_is_retried_like_no_answer(self):
        from .work import segment_of, work_counts

        lead = self.weak()
        before = timezone.now()
        self.post(lead, "no_answer")
        lead.refresh_from_db()
        self.assertEqual((lead.status, lead.missed_calls), (Lead.Status.CALLBACK, 1))
        # nie za 15 minut jak umówiony kontakt
        self.assertGreater(lead.next_contact_at, callback_retry_at(get_rules(), 0, before) + timedelta(minutes=30))
        self.assertEqual(segment_of(lead), "retry")
        counts = work_counts(self.agent1)
        self.assertEqual((counts["callback"]["total"], counts["retry"]["total"]), (0, 1))

    def test_real_callback_keeps_short_retries(self):
        lead = self.weak(knows=True)
        before = timezone.now()
        self.post(lead, "no_answer")
        lead.refresh_from_db()
        expected = callback_retry_at(get_rules(), 0, before)
        self.assertLess(abs((lead.next_contact_at - expected).total_seconds()), 60)

    def test_real_callbacks_go_first_in_queue(self):
        from .work import next_work

        weak = self.weak(-60)
        Lead.objects.filter(pk=weak.pk).update(missed_calls=1, callback_weak=True, next_contact_at=timezone.now() - timedelta(minutes=50))
        real = self.weak(-10, knows=True)
        lead, reason = next_work(self.agent1)
        self.assertEqual((lead.pk, reason), (real.pk, "callback"))
        Lead.objects.filter(pk=real.pk).update(status=Lead.Status.LOST)
        lead, reason = next_work(self.agent1)
        self.assertEqual((lead.pk, reason), (weak.pk, "retry"))


class WeakCallbackByTalkTimeTests(MissedCallTests):
    """CRM sam ocenia „słabe” oddzwonienie po długości rozmowy, w której klient prosił o telefon później."""

    def callback_after_talk(self, seconds, knows):
        from .models import Activity
        lead = self.appointment(-30, status=Lead.Status.CALLBACK)
        Lead.objects.filter(pk=lead.pk).update(knows_caller=knows)
        Activity.objects.create(lead=lead, agent=self.agent1, outcome=Activity.Outcome.CALLBACK, call_seconds=seconds)
        self.post(lead, "no_answer")
        lead.refresh_from_db()
        return lead

    def test_short_talk_is_weak_even_with_checkbox(self):
        lead = self.callback_after_talk(40, knows=True)
        self.assertTrue(lead.callback_weak)
        self.assertGreater(lead.next_contact_at, timezone.now() + timedelta(hours=3))   # nie co godzinę

    def test_long_talk_is_a_real_callback(self):
        before = timezone.now()
        lead = self.callback_after_talk(300, knows=False)
        self.assertFalse(lead.callback_weak)
        expected = callback_retry_at(get_rules(), 0, before)                           # krótkie kroki jak dotąd
        self.assertLess(abs((lead.next_contact_at - expected).total_seconds()), 60)

    def test_real_conversation_clears_flag(self):
        lead = self.callback_after_talk(40, knows=True)
        self.post(lead, "callback", next_contact_at=(timezone.now() + timedelta(days=1)).isoformat())
        lead.refresh_from_db()
        self.assertFalse(lead.callback_weak)
