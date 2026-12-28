"""The migrations that carry stored data over to the gc-fox names."""

from datetime import date
from importlib import import_module

from django.apps import apps
from django.test import TestCase

from geocaches.models import CalendarEntry
from preferences.models import GpxExportPreset, UserPreference


class RenameMigrationsTest(TestCase):
    def test_calendar_uids_follow_and_replace_a_duplicate(self):
        for uid in ("evt-GC1@gcforge", "evt-GC1@gc-fox", "evt-GC2@gcforge"):
            CalendarEntry.objects.create(uid=uid, title=uid, kind="event", start_date=date(2026, 12, 23))
        import_module("geocaches.migrations.0055_calendar_uids_gc_fox").rename_uids(apps, None)
        self.assertEqual(
            sorted(CalendarEntry.objects.values_list("uid", "title")),
            [("evt-GC1@gc-fox", "evt-GC1@gcforge"), ("evt-GC2@gc-fox", "evt-GC2@gcforge")],
        )

    def test_gpx_notes_key_keeps_its_value(self):
        UserPreference.set("gpx_export", {"notes_gcforge": False, "logs_max": "5"})
        UserPreference.set("other", "notes_gcforge")
        preset = GpxExportPreset.objects.create(name="p", settings={"notes_gcforge": False})
        import_module("preferences.migrations.0007_gpx_notes_key_gc_fox").rename_key(apps, None)
        self.assertEqual(UserPreference.get("gpx_export"), {"notes_gcfox": False, "logs_max": "5"})
        self.assertEqual(UserPreference.get("other"), "notes_gcforge")
        preset.refresh_from_db()
        self.assertEqual(preset.settings, {"notes_gcfox": False})
