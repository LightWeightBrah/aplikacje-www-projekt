"""Porządek w nagraniach na Dysku Google: foldery dni i wyrównana głośność starszych nagrań.

    python manage.py organize_recordings            # przenosi nagrania z folderów miesięcy do folderów dni
    python manage.py organize_recordings --level    # do tego wyrównuje głośność nagrań, które jej jeszcze nie mają
    python manage.py organize_recordings --dry-run  # tylko pokazuje, co by zrobił

Nowe nagrania od razu trafiają do folderu dnia z wyrównaną głośnością – komenda jest dla nagrań
wgranych wcześniej („Solid CRM – nagrania / Agent / 2026-11 / plik” → „… / 2026-11 / 2026-11-13 / plik”).
Można ją uruchamiać wiele razy: nagrań już przeniesionych i wyrównanych nie rusza.
"""

import json
import re
import urllib.parse

from django.core.management.base import BaseCommand, CommandError

from crm import recordings as R
from crm.audio_level import available, level_recording
from crm.models import CallRecording, RecordingConfig

MONTH = re.compile(r"^\d{4}-\d{2}$")
DAY_PREFIX = re.compile(r"^(\d{4}-\d{2}-\d{2})\s")


class Command(BaseCommand):
    help = "Przenosi nagrania z Dysku Google do folderów dni (i opcjonalnie wyrównuje ich głośność)."

    def add_arguments(self, parser):
        parser.add_argument("--level", action="store_true", help="wyrównaj też głośność starszych nagrań")
        parser.add_argument("--dry-run", action="store_true", help="nic nie zmieniaj, tylko pokaż")

    def _list(self, config, q, fields):
        out, token = [], None
        while True:
            params = {"q": q, "fields": f"nextPageToken,files({fields})", "pageSize": "1000"}
            if token:
                params["pageToken"] = token
            status, body = R._api(config, "GET", R.FILES_URL + "?" + urllib.parse.urlencode(params))
            if status != 200:
                raise CommandError(f"Dysk Google odpowiedział błędem {status}.")
            data = json.loads(body)
            out += data.get("files", [])
            token = data.get("nextPageToken")
            if not token:
                return out

    def handle(self, *args, **opts):
        config = RecordingConfig.get()
        if not config.drive_connected:
            raise CommandError("Dysk Google nie jest połączony (Ustawienia i oferty → Nagrywanie rozmów).")
        if opts["level"] and not available():
            raise CommandError("Brak bibliotek numpy/soundfile – najpierw: pip install -r requirements.txt")
        dry = opts["dry_run"]
        months = [f for f in self._list(config, f"mimeType = '{R.FOLDER_MIME}' and trashed = false", "id,name")
                  if MONTH.match(f["name"])]
        moved = leveled = 0
        for month in months:
            files = self._list(config, f"'{month['id']}' in parents and trashed = false and mimeType != '{R.FOLDER_MIME}'",
                               "id,name,mimeType,appProperties")
            for f in files:
                day = DAY_PREFIX.match(f["name"])
                if not day:
                    continue
                if opts["level"] and not (f.get("appProperties") or {}).get("solidLeveled"):
                    leveled += self._level(config, f, dry)
                if dry:
                    self.stdout.write(f"przeniósłbym: {month['name']}/{f['name']} → {day.group(1)}/")
                    moved += 1
                    continue
                target = R._child_folder(config, month["id"], day.group(1))
                status, _ = R._api(config, "PATCH", f"{R.FILES_URL}/{f['id']}?" + urllib.parse.urlencode(
                    {"addParents": target, "removeParents": month["id"], "fields": "id"}), b"{}", {"Content-Type": "application/json"})
                if status == 200:
                    moved += 1
                else:
                    self.stderr.write(f"Nie udało się przenieść {f['name']} ({status}).")
        if opts["level"]:   # nagrania już w folderach dni, ale jeszcze bez wyrównanej głośności
            days = [f for f in self._list(config, f"mimeType = '{R.FOLDER_MIME}' and trashed = false", "id,name")
                    if re.match(r"^\d{4}-\d{2}-\d{2}$", f["name"])]
            for day in days:
                for f in self._list(config, f"'{day['id']}' in parents and trashed = false and mimeType != '{R.FOLDER_MIME}'",
                                    "id,name,mimeType,appProperties"):
                    if not (f.get("appProperties") or {}).get("solidLeveled"):
                        leveled += self._level(config, f, dry)
        self.stdout.write(self.style.SUCCESS(
            f"{'Do zrobienia' if dry else 'Gotowe'}: przeniesione do folderów dni: {moved}"
            + (f", wyrównana głośność: {leveled}" if opts["level"] else "")))

    def _level(self, config, f, dry):
        if f.get("mimeType") != "audio/ogg":
            return 0
        if dry:
            self.stdout.write(f"wyrównałbym głośność: {f['name']}")
            return 1
        data = R.download_file(config, f["id"])
        new, _ = level_recording(data, "audio/ogg")
        if new is data:
            return 0
        upload = R.UPLOAD_URL.split("?")[0] + f"/{f['id']}?uploadType=media&fields=id"
        status, _ = R._api(config, "PATCH", upload, new, {"Content-Type": "audio/ogg"})
        if status != 200:
            self.stderr.write(f"Nie udało się wgrać {f['name']} ({status}).")
            return 0
        R._api(config, "PATCH", f"{R.FILES_URL}/{f['id']}?fields=id", json.dumps({"appProperties": R.LEVELED}).encode(),
               {"Content-Type": "application/json"})
        CallRecording.objects.filter(drive_file_id=f["id"]).update(size_bytes=len(new))
        return 1
