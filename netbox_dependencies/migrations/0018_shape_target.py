from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('netbox_dependencies', '0017_shape_size_no_cloud'),
    ]

    operations = [
        migrations.AddField(
            model_name='mapshape',
            name='target',
            field=models.CharField(blank=True, help_text="Map shapes only: the map it opens ('all', 'site:<id>', 'region:<id>', 'map:<id>').", max_length=40),
        ),
    ]
