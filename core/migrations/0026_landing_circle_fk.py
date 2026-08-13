# Landing.circle FK + миграция данных из CircleTask.is_landing_circle
import django.db.models.deletion
from django.db import migrations, models


def move_landing_circle(apps, schema_editor):
    """Переносим существующий CircleTask.is_landing_circle → Landing.circle
    для главной страницы. Если главной ещё нет — берём первый попавшийся Landing.
    """
    CircleTask = apps.get_model("core", "CircleTask")
    Landing = apps.get_model("core", "Landing")
    marked = CircleTask.objects.filter(is_landing_circle=True).first()
    if not marked:
        return
    target = Landing.objects.filter(is_home=True).first() or Landing.objects.first()
    if not target:
        return
    target.circle = marked
    target.save(update_fields=["circle"])


def unmove_landing_circle(apps, schema_editor):
    """Обратная миграция: возвращаем флаг is_landing_circle на круг главной."""
    CircleTask = apps.get_model("core", "CircleTask")
    Landing = apps.get_model("core", "Landing")
    home = Landing.objects.filter(is_home=True).first()
    if home and home.circle_id:
        CircleTask.objects.filter(pk=home.circle_id).update(is_landing_circle=True)


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0025_circletask_songs_m2m'),
    ]

    operations = [
        # 1) Сначала добавляем новое поле Landing.circle
        migrations.AddField(
            model_name='landing',
            name='circle',
            field=models.ForeignKey(
                blank=True,
                help_text='Выберите задание-круг из каталога — он будет отображаться на этом лендинге. Пусто — круг не показывается.',
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='landings',
                to='core.circletask',
                verbose_name='Круг на странице',
            ),
        ),
        # 2) Переносим данные
        migrations.RunPython(move_landing_circle, unmove_landing_circle),
        # 3) Удаляем устаревший флаг
        migrations.RemoveField(
            model_name='circletask',
            name='is_landing_circle',
        ),
    ]
