from django.db import migrations
from django.utils import timezone


def forwards(apps, schema_editor):
    User = apps.get_model("core", "User")
    now = timezone.now()
    User.objects.filter(is_email_verified=False).update(
        is_email_verified=True, email_verified_at=now
    )


def backwards(apps, schema_editor):
    # Не откатываем: обратной операции нет.
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0030_email_verification_and_tokens"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
