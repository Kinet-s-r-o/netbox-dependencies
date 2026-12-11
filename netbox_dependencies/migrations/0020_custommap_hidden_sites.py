from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('dcim', '0241_nullify_empty_cable_end'),
        ('netbox_dependencies', '0019_device_label'),
    ]

    operations = [
        migrations.AddField(
            model_name='custommap',
            name='hidden_sites',
            field=models.ManyToManyField(blank=True, related_name='+', to='dcim.site'),
        ),
    ]
