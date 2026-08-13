"""CircleTask: lesson (ForeignKey) → lessons (M2M).
Позволяет привязать один круг к нескольким урокам сразу."""
from django.db import migrations, models


def copy_lesson_to_lessons(apps, schema_editor):
    CircleTask = apps.get_model('core', 'CircleTask')
    for t in CircleTask.objects.all():
        if t.lesson_id:
            t.lessons.add(t.lesson_id)


def reverse_copy(apps, schema_editor):
    CircleTask = apps.get_model('core', 'CircleTask')
    for t in CircleTask.objects.all():
        first = t.lessons.first()
        if first:
            t.lesson_id = first.id
            t.save(update_fields=['lesson'])


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0014_circletask_is_landing_circle'),
    ]

    operations = [
        # 1) Добавляем M2M с временным related_name, чтобы не конфликтовать
        #    со старым FK `lesson` (у него related_name='circle_tasks').
        migrations.AddField(
            model_name='circletask',
            name='lessons',
            field=models.ManyToManyField(
                blank=True,
                related_name='circle_tasks_new',
                to='core.lesson',
                verbose_name='Уроки',
                help_text=('Отметьте один или несколько уроков — '
                           'круг будет доступен во всех выбранных уроках.'),
            ),
        ),
        # 2) Копируем данные lesson → lessons
        migrations.RunPython(copy_lesson_to_lessons, reverse_copy),
        # 3) Удаляем старый FK lesson (освобождаем related_name='circle_tasks')
        migrations.RemoveField(
            model_name='circletask',
            name='lesson',
        ),
        # 4) Переименовываем related_name M2M на 'circle_tasks'
        migrations.AlterField(
            model_name='circletask',
            name='lessons',
            field=models.ManyToManyField(
                blank=True,
                related_name='circle_tasks',
                to='core.lesson',
                verbose_name='Уроки',
                help_text=('Отметьте один или несколько уроков — '
                           'круг будет доступен во всех выбранных уроках.'),
            ),
        ),
    ]
