from django.db import migrations


def clouds_become_devices(apps, schema_editor):
    """The cloud shape is gone: a device shape with the cloud icon replaces it."""
    apps.get_model('netbox_dependencies', 'MapShape').objects.filter(kind='cloud').update(kind='device', icon='cloud')


class Migration(migrations.Migration):

    dependencies = [
        ('netbox_dependencies', '0016_map_shapes'),
    ]

    operations = [
        migrations.RunPython(clouds_become_devices, migrations.RunPython.noop),
    ]
