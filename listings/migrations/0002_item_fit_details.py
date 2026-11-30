from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('listings', '0001_initial')]

    operations = [
        migrations.AddField(
            model_name='item', name='equipment_length_cm',
            field=models.PositiveSmallIntegerField(blank=True, help_text='Ski or snowboard length in centimeters.', null=True),
        ),
        migrations.AddField(
            model_name='item', name='boot_size_us',
            field=models.DecimalField(blank=True, decimal_places=1, help_text='US boot size, if boots are included.', max_digits=4, null=True),
        ),
        migrations.AddField(
            model_name='item', name='rider_height_min_cm',
            field=models.PositiveSmallIntegerField(blank=True, help_text='Optional recommended rider height range, in centimeters.', null=True),
        ),
        migrations.AddField(
            model_name='item', name='rider_height_max_cm',
            field=models.PositiveSmallIntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='item', name='rider_weight_min_lb',
            field=models.DecimalField(blank=True, decimal_places=1, help_text='Optional recommended rider weight range, in pounds.', max_digits=5, null=True),
        ),
        migrations.AddField(
            model_name='item', name='rider_weight_max_lb',
            field=models.DecimalField(blank=True, decimal_places=1, max_digits=5, null=True),
        ),
    ]
