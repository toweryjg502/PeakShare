from django.db import migrations


def mark_existing_appstate_users_eligible(apps, schema_editor):
    User = apps.get_model('accounts', 'CustomUser')
    database = schema_editor.connection.alias
    User.objects.using(database).filter(
        email__iendswith='@appstate.edu'
    ).update(is_verified=True)


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0002_customuser_stripe_account_id_and_more'),
    ]

    operations = [
        migrations.RunPython(
            mark_existing_appstate_users_eligible,
            migrations.RunPython.noop,
        ),
    ]
