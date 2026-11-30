from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('listings', '0002_item_fit_details')]

    operations = [
        migrations.AlterField(
            model_name='item', name='rider_height_min_cm',
            field=models.PositiveSmallIntegerField(blank=True, help_text='Internal estimate, stored in centimeters; display to users in feet and inches.', null=True),
        ),
        migrations.AlterField(
            model_name='item', name='rider_height_max_cm',
            field=models.PositiveSmallIntegerField(blank=True, help_text='Internal estimate, stored in centimeters; display to users in feet and inches.', null=True),
        ),
    ]
