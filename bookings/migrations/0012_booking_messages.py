from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('bookings', '0011_bookingalert_milestone_kinds'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='BookingMessage',
            fields=[
                ('id', models.BigAutoField(
                    auto_created=True,
                    primary_key=True,
                    serialize=False,
                    verbose_name='ID',
                )),
                ('body', models.TextField(max_length=2000)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('booking', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='messages',
                    to='bookings.booking',
                )),
                ('sender', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='sent_booking_messages',
                    to=settings.AUTH_USER_MODEL,
                )),
            ],
            options={
                'ordering': ['created_at', 'id'],
            },
        ),
        migrations.AlterField(
            model_name='bookingalert',
            name='kind',
            field=models.CharField(
                choices=[
                    ('message', 'New message'),
                    ('gear_requested', 'Gear requested'),
                    ('request_approved', 'Request approved'),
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
