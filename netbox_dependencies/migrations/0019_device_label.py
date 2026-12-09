import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('dcim', '0241_nullify_empty_cable_end'),
        ('netbox_dependencies', '0018_shape_target'),
    ]

    operations = [
        migrations.CreateModel(
            name='DeviceLabel',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False)),
                ('name', models.CharField(max_length=60)),
                ('device', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='dependency_label', to='dcim.device')),
            ],
        ),
    ]
