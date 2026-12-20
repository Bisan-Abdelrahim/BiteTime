from django.db import migrations, models

from restaurant.models import generate_join_code


def populate_codes(apps, schema_editor):
    sessions = apps.get_model("restaurant", "TableSession").objects.using(
        schema_editor.connection.alias
    )
    used = set()
    for session in sessions.only("pk").iterator():
        code = generate_join_code()
        while code in used:
            code = generate_join_code()
        used.add(code)
        session.join_code = code
        session.save(update_fields=["join_code"], using=schema_editor.connection.alias)


class Migration(migrations.Migration):
    dependencies = [("restaurant", "0004_waitercall")]

    operations = [
        migrations.AddField(
            model_name="tablesession",
            name="join_code",
            field=models.CharField(max_length=10, null=True, editable=False),
        ),
        migrations.RunPython(populate_codes, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="tablesession",
            name="join_code",
            field=models.CharField(
                max_length=10, unique=True, default=generate_join_code, editable=False
            ),
        ),
    ]
