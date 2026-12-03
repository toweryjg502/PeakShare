from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('bookings', '0008_booking_renter_fit_details')]

    operations = [
        migrations.AddField(
            model_name='booking', name='refund_attempt_count',
            field=models.PositiveSmallIntegerField(default=0),
        ),
        migrations.AddField(
            model_name='booking', name='refund_last_attempt_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='booking', name='refund_last_error',
            field=models.CharField(blank=True, max_length=500),
        ),
    ]
