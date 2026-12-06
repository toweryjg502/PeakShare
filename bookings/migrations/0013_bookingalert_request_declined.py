from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('bookings', '0012_booking_messages'),
    ]

    operations = [
        migrations.AlterField(
            model_name='bookingalert',
            name='kind',
            field=models.CharField(
                choices=[
                    ('message', 'New message'),
                    ('gear_requested', 'Gear requested'),
                    ('request_approved', 'Request approved'),
                    ('request_declined', 'Request declined'),
                    ('pickup_confirmed', 'Pickup confirmed'),
                    ('dropoff_confirmed', 'Drop-off confirmed'),
                    ('pickup_photo', 'Pickup photo added'),
                    ('return_photo', 'Return photo added'),
                    ('dispute', 'Booking dispute filed'),
                    ('cancellation', 'Booking cancelled'),
                ],
                max_length=20,
            ),
        ),
    ]
