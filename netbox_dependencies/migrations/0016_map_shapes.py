import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('dcim', '0241_nullify_empty_cable_end'),
        ('netbox_dependencies', '0015_remove_redundancy_group'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='MapShape',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False)),
                ('scope', models.CharField(db_index=True, max_length=40)),
                ('kind', models.CharField(default='note', max_length=10)),
                ('text', models.CharField(help_text='What is written on the shape. A device: its name on the first line, details below.', max_length=500)),
                ('color', models.CharField(default='yellow', max_length=10)),
                ('icon', models.CharField(blank=True, help_text='Device shapes only: the icon (a key of the device icon set).', max_length=30)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('created_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'verbose_name': 'map shape',
                'verbose_name_plural': 'map shapes',
                'ordering': ('scope', 'id'),
            },
        ),
        migrations.CreateModel(
            name='ShapeLink',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False)),
                ('medium', models.CharField(default='unspecified', max_length=20)),
                ('label', models.CharField(blank=True, help_text='Written on the line, for example a frequency or a VLAN.', max_length=60)),
                ('device', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='shape_links', to='dcim.device')),
                ('other_shape', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='+', to='netbox_dependencies.mapshape')),
                ('shape', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='links', to='netbox_dependencies.mapshape')),
            ],
            options={
                'verbose_name': 'shape link',
                'verbose_name_plural': 'shape links',
                'ordering': ('id',),
                'constraints': [
                    models.CheckConstraint(condition=models.Q(models.Q(('device__isnull', False), ('other_shape__isnull', True)), models.Q(('device__isnull', True), ('other_shape__isnull', False)), _connector='OR'), name='netbox_dependencies_shapelink_one_other_end'),
                    models.CheckConstraint(condition=models.Q(('shape', models.F('other_shape')), _negated=True), name='netbox_dependencies_shapelink_no_self_link'),
                    models.UniqueConstraint(fields=('shape', 'device'), name='netbox_dependencies_shapelink_unique_device'),
                    models.UniqueConstraint(fields=('shape', 'other_shape'), name='netbox_dependencies_shapelink_unique_shape'),
                ],
            },
        ),
    ]
