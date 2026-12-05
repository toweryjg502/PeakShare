from django.db import migrations


DEFAULT_CATEGORIES = (
    ('Snowboards', 'snowboards'),
    ('Skis', 'skis'),
)


def seed_categories(apps, schema_editor):
    Category = apps.get_model('listings', 'Category')
    database = schema_editor.connection.alias

    for name, slug in DEFAULT_CATEGORIES:
        if not Category.objects.using(database).filter(slug=slug).exists():
            if not Category.objects.using(database).filter(name=name).exists():
                Category.objects.using(database).create(name=name, slug=slug)


class Migration(migrations.Migration):

    dependencies = [
        ('listings', '0003_item_height_display_help'),
    ]

    operations = [
        migrations.RunPython(seed_categories, migrations.RunPython.noop),
    ]
