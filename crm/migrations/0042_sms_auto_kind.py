"""SMS-y: powiadomienia sieci z numeru klienta („użytkownik tego numeru próbował się do Ciebie dodzwonić”,
„jest już dostępny”) i automatyczne odpowiedzi telefonu klienta („nie mogę teraz odebrać”) nie są już „od klienta”.

Nowy rodzaj „auto” i poprawka zapisanych SMS-ów (rozpoznanie po treści, jak w crm/phone.py → sms_kind)."""

from django.db import migrations, models


def forwards(apps, schema_editor):
    from crm.phone import sms_kind

    IncomingSms = apps.get_model("crm", "IncomingSms")
    for sms in IncomingSms.objects.filter(kind="client"):
        kind = sms_kind(sms.text, True)
        if kind != "client":
            IncomingSms.objects.filter(pk=sms.pk).update(kind=kind)


class Migration(migrations.Migration):
    dependencies = [("crm", "0041_callback_weak")]
    operations = [
        migrations.AlterField(
            model_name="incomingsms",
            name="kind",
            field=models.CharField(
                choices=[("client", "Od klienta"), ("available", "Numer już dostępny"), ("info", "Informacja od sieci"),
                         ("auto", "Automatyczna odpowiedź")],
                default="client", max_length=10,
            ),
        ),
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
