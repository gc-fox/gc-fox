import json

from django.db import migrations

OLD, NEW = "notes_gcforge", "notes_gcfox"


def rename_key(apps, schema_editor):
    # UserPreference.value is JSON kept in a text column, the preset's settings a real JSONField.
    for pref in apps.get_model("preferences", "UserPreference").objects.filter(value__contains=f'"{OLD}"'):
        value = json.loads(pref.value)
        if isinstance(value, dict) and OLD in value:
            value[NEW] = value.pop(OLD)
            pref.value = json.dumps(value)
            pref.save(update_fields=["value"])
    for preset in apps.get_model("preferences", "GpxExportPreset").objects.all():
        if OLD in preset.settings:
            preset.settings[NEW] = preset.settings.pop(OLD)
            preset.save(update_fields=["settings"])


class Migration(migrations.Migration):

    dependencies = [("preferences", "0006_key_pq_web_imports_by_generation_date")]

    operations = [migrations.RunPython(rename_key, migrations.RunPython.noop)]
