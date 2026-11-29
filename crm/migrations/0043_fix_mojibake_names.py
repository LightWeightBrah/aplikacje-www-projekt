"""Naprawa polskich liter zepsutych w zaimportowanych plikach („SKĹ\x81AD” → „SKŁAD”, „UsĹ‚ugi” → „Usługi”).

Plik z CEIDG przepisany przez Excel miał tekst UTF-8 odczytany jako Windows-1250. Import już to naprawia
(crm/excel.py → fix_mojibake); tu poprawiamy firmy i leady zaimportowane wcześniej. Tekst bez charakterystycznych
znaków (Ĺ, Ä, Ă, Â – nie ma ich w polskich nazwach) zostaje bez zmian."""

from django.db import migrations, models


def _fix_model(model):
    from crm.excel import fix_mojibake

    names = [f.name for f in model._meta.fields if isinstance(f, (models.CharField, models.TextField))]
    for obj in model.objects.only("pk", *names).iterator():
        changes = {}
        for name in names:
            value = getattr(obj, name)
            if value:
                fixed = fix_mojibake(value)
                if fixed != value:
                    changes[name] = fixed
        if changes:
            model.objects.filter(pk=obj.pk).update(**changes)


def forwards(apps, schema_editor):
    _fix_model(apps.get_model("crm", "Company"))
    _fix_model(apps.get_model("crm", "Lead"))


class Migration(migrations.Migration):
    dependencies = [("crm", "0042_sms_auto_kind")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
