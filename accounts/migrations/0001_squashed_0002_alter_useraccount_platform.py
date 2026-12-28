"""All accounts migrations up to 0002 in one step, for new databases.

Older databases still run the replaced files, so those have to stay
(docs/database-maintenance.md).
"""
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    replaces = [
        ('accounts', '0001_initial'),
        ('accounts', '0002_alter_useraccount_platform'),
    ]

    dependencies = [
    ]

    operations = [
        migrations.CreateModel(
            name='UserAccount',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('platform', models.CharField(choices=[('gc', 'geocaching.com'), ('oc_de', 'opencaching.de'), ('oc_pl', 'opencaching.pl'), ('oc_uk', 'opencache.uk'), ('oc_nl', 'opencaching.nl'), ('oc_us', 'opencaching.us')], max_length=20)),
                ('user_id', models.CharField(blank=True, help_text='Stable platform-assigned numeric/UUID identifier (preferred for ownership matching)', max_length=50)),
                ('username', models.CharField(help_text='Login name at time of entry — informational, may change', max_length=100)),
                ('label', models.CharField(blank=True, help_text='Display label; defaults to username@platform if empty', max_length=100)),
                ('profile_url', models.URLField(blank=True)),
                ('is_default', models.BooleanField(default=False, help_text='Pre-selected in per-account filters; does not restrict ownership detection')),
                ('notes', models.CharField(blank=True, max_length=255)),
                ('consumer_key', models.CharField(blank=True, help_text='OKAPI consumer key (public, register at <node>/okapi/signup.html)', max_length=200)),
                ('membership_level', models.IntegerField(default=0, help_text='GC membership level: 0=Unknown, 1=Basic, 2=Charter, 3=Premium')),
            ],
            options={
                'ordering': ['platform', 'username'],
                'unique_together': {('platform', 'user_id')},
            },
        ),
    ]
