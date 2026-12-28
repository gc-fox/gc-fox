"""All preferences migrations up to 0007 in one step, for new databases.

Older databases still run the replaced files, so those have to stay
(docs/database-maintenance.md).
"""
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    replaces = [
        ('preferences', '0001_initial'),
        ('preferences', '0002_alc_column_preset_update'),
        ('preferences', '0003_offlinemaparea'),
        ('preferences', '0004_logtemplate'),
        ('preferences', '0005_alter_logtemplate_scope'),
        ('preferences', '0006_key_pq_web_imports_by_generation_date'),
        ('preferences', '0007_gpx_notes_key_gc_fox'),
    ]

    dependencies = [
    ]

    operations = [
        migrations.CreateModel(
            name='ColumnPreset',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=100, unique=True)),
                ('columns', models.JSONField()),
                ('is_builtin', models.BooleanField(default=False)),
            ],
            options={
                'ordering': ['name'],
            },
        ),
        migrations.CreateModel(
            name='GpxExportPreset',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=100, unique=True)),
                ('settings', models.JSONField()),
            ],
            options={
                'ordering': ['name'],
            },
        ),
        migrations.CreateModel(
            name='LogTemplate',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=100, unique=True)),
                ('body', models.TextField()),
                ('scope', models.CharField(choices=[('any', 'Any log type'), ('Found it', 'Found it'), ("Didn't find it", "Didn't find it"), ('Write note', 'Write note'), ('Needs Maintenance', 'Needs Maintenance'), ('Will Attend', 'Will Attend'), ('Attended', 'Attended'), ('Webcam Photo Taken', 'Webcam Photo Taken'), ('tb_discover', 'Trackable: Discovered'), ('tb_retrieve', 'Trackable: Retrieved'), ('tb_drop', 'Trackable: Dropped off'), ('tb_grab', 'Trackable: Grabbed'), ('tb_visit', 'Trackable: Visited'), ('tb_note', 'Trackable: Note')], default='any', max_length=32)),
                ('is_default', models.BooleanField(default=False)),
            ],
            options={
                'ordering': ['scope', 'name'],
            },
        ),
        migrations.CreateModel(
            name='OfflineMapArea',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=200)),
                ('bbox_min_lon', models.FloatField()),
                ('bbox_min_lat', models.FloatField()),
                ('bbox_max_lon', models.FloatField()),
                ('bbox_max_lat', models.FloatField()),
                ('min_zoom', models.IntegerField(default=8)),
                ('max_zoom', models.IntegerField(default=16)),
                ('source_url', models.CharField(max_length=500)),
                ('filename', models.CharField(blank=True, max_length=500)),
                ('file_size_bytes', models.BigIntegerField(blank=True, null=True)),
                ('tile_count', models.IntegerField(blank=True, null=True)),
                ('status', models.CharField(choices=[('pending', 'Pending'), ('downloading', 'Downloading'), ('ready', 'Ready'), ('error', 'Error'), ('updating', 'Updating')], default='pending', max_length=20)),
                ('progress', models.IntegerField(default=0)),
                ('error_message', models.TextField(blank=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('last_downloaded_at', models.DateTimeField(blank=True, null=True)),
            ],
        ),
        migrations.CreateModel(
            name='ReferencePoint',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=100)),
                ('latitude', models.FloatField()),
                ('longitude', models.FloatField()),
                ('is_default', models.BooleanField(default=False)),
                ('is_home', models.BooleanField(default=False)),
                ('valid_from', models.DateField(blank=True, null=True)),
                ('note', models.CharField(blank=True, max_length=255)),
            ],
            options={
                'ordering': ['name', '-valid_from'],
            },
        ),
        migrations.CreateModel(
            name='UserPreference',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('key', models.CharField(max_length=100, unique=True)),
                ('value', models.TextField()),
            ],
        ),
    ]
