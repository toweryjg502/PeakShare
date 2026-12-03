from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ('bookings', '0009_booking_refund_recovery_fields'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='booking', name='dispute_review_status',
            field=models.CharField(
                blank=True,
                choices=[('open', 'Open'), ('in_review', 'In review'), ('resolved', 'Resolved')],
                max_length=12,
            ),
        ),
        migrations.AddField(
            model_name='booking', name='dispute_resolution_notes',
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name='booking', name='dispute_resolved_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='booking', name='dispute_resolved_by',
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                related_name='resolved_booking_disputes', to=settings.AUTH_USER_MODEL,
            ),
        ),
    ]
