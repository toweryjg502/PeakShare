from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('bookings', '0007_alter_bookingalert_kind')]

    operations = [
        migrations.AddField(
            model_name='booking', name='renter_height_cm',
            field=models.PositiveSmallIntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='booking', name='renter_weight_lb',
            field=models.DecimalField(blank=True, decimal_places=1, max_digits=5, null=True),
        ),
        migrations.AddField(
            model_name='booking', name='renter_shoe_size_us',
            field=models.DecimalField(blank=True, decimal_places=1, max_digits=4, null=True),
        ),
    ]
