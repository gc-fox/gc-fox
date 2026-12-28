from django.db import migrations


def rename_uids(apps, schema_editor):
    """The calendar service finds its entries by UID, so stored ones must follow the new suffix."""
    CalendarEntry = apps.get_model("geocaches", "CalendarEntry")
    for entry in CalendarEntry.objects.filter(uid__endswith="@gcforge"):
        uid = entry.uid.removesuffix("@gcforge") + "@gc-fox"
        CalendarEntry.objects.filter(uid=uid).delete()
        CalendarEntry.objects.filter(pk=entry.pk).update(uid=uid)


class Migration(migrations.Migration):

    dependencies = [("geocaches", "0054_log_ordering")]

    operations = [migrations.RunPython(rename_uids, migrations.RunPython.noop)]
