from importlib import import_module
from pathlib import Path

from django.apps import apps
from django.test import TestCase

from geocaches.models import SavedFilter, SouvenirTag

SQUASHED = {
    "preferences": "0001_squashed_0007_gpx_notes_key_gc_fox",
    "accounts": "0001_squashed_0002_alter_useraccount_platform",
    "geocaches": "0001_squashed_0055_calendar_uids_gc_fox",
}


class SquashedMigrationTests(TestCase):
    def test_every_replaced_migration_still_exists(self):
        """Databases that are not up to date run the replaced files one by one."""
        for app, name in SQUASHED.items():
            with self.subTest(app):
                folder = Path(apps.get_app_config(app).path) / "migrations"
                last = int(name.split("_")[2])
                files = {p.stem for p in folder.glob("0*.py")
                         if "_squashed_" not in p.stem and int(p.stem[:4]) <= last}
                replaces = import_module(f"{app}.migrations.{name}").Migration.replaces
                self.assertEqual({n for _, n in replaces}, files)

    def test_new_database_has_the_builtins(self):
        self.assertEqual(SavedFilter.objects.filter(is_builtin=True).count(), 6)
        self.assertTrue(SouvenirTag.objects.filter(name="Countries").exists())
