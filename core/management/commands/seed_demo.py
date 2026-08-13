"""Заполнить БД демо-данными для разработки.

Использование: python manage.py seed_demo
"""
from django.core.management.base import BaseCommand

from core.models import (
    Chapter,
    CircleSyllable,
    CircleTask,
    Course,
    Enrollment,
    FAQ,
    Founder,
    HonorBoardEntry,
    Landing,
    LandingBlock,
    Lesson,
    Product,
    SiteSettings,
    Testimonial,
    User,
)


class Command(BaseCommand):
    help = "Заполняет БД демо-данными"

    def handle(self, *args, **opts):
        SiteSettings.load()

        # суперюзер
        if not User.objects.filter(username="admin").exists():
            User.objects.create_superuser(
                "admin", "admin@example.com", "admin",
                first_name="Админ", last_name="Сайта", is_student=False,
            )

        # ученик
        student, created = User.objects.get_or_create(
            username="student",
            defaults={
                "first_name": "Александр",
                "last_name": "Новиков",
                "is_student": True,
                "golden_circles": 5,
                "level": 3,
            },
        )
        if created:
            student.set_password("student123")
            student.save()

        # лендинг главный
        landing, _ = Landing.objects.get_or_create(
            slug="home",
            defaults=dict(
                title="Главная",
                is_home=True,
                hero_title="В МУЗЫКУ — ЛЕГКО И ПРОСТО",
                hero_subtitle="Авторская методика Владислава Белецкого",
                hero_cta_text="Записаться",
            ),
        )
        landing.is_home = True
        landing.is_published = True
        landing.save()

        if not landing.blocks.exists():
            LandingBlock.objects.create(
                landing=landing, kind="circle", order=1,
                title="Матрицы Музыкального Мышления",
            )
            LandingBlock.objects.create(
                landing=landing, kind="text", order=2,
                title="Основы новой музыкальной грамоты",
                body=(
                    "Матрицы Музыки Белецкого — это уникальный методологический инструмент "
                    "для быстрого освоения музыкальной грамоты и развития музыкального мышления."
                ),
            )
            LandingBlock.objects.create(
                landing=landing, kind="author", order=3, title="Автор курса",
            )
            LandingBlock.objects.create(
                landing=landing, kind="testimonials", order=4, title="Мнения учеников",
            )
            LandingBlock.objects.create(
                landing=landing, kind="faq", order=5, title="Часто задаваемые вопросы",
            )
            LandingBlock.objects.create(
                landing=landing, kind="founders", order=6, title="Основатели",
            )

        # продукты + курсы
        titles = [
            ("Музыкальная метрика", "muz-metrika"),
            ("Курс обучения на гитаре", "guitar"),
            ("Основы музыкального слуха", "sluh"),
            ("Сольфеджио на матрицах", "solfeggio"),
            ("Игра на пианино", "piano"),
            ("Продвинутые техники", "advanced"),
        ]
        for t, slug in titles:
            p, _ = Product.objects.get_or_create(
                slug=slug,
                defaults=dict(
                    title=t,
                    short_description="Курс по авторской методике Матриц Музыки",
                    description="Полный курс с уроками, материалами и заданиями.",
                    price_rub=5990,
                    reward_circles=5,
                    is_active=True,
                ),
            )
            course, _ = Course.objects.get_or_create(
                product=p,
                defaults=dict(
                    author_name="Владислав Белецкий",
                    author_bio="Автор методики «Матрицы Музыки Белецкого».",
                    total_minutes=63 * 60 + 45,
                ),
            )
            if not course.chapters.exists():
                for ci, ctitle in enumerate(
                    ["Знакомство с программой", "Основы музыкального слуха", "Продвинутые техники", "Игра на гитаре"],
                    start=1,
                ):
                    ch = Chapter.objects.create(course=course, title=ctitle, order=ci)
                    for li in range(1, 4):
                        Lesson.objects.create(
                            chapter=ch,
                            title=f"{li:02d}  {ctitle}",
                            order=li,
                            video_url="",
                            duration_seconds=23 * 60 + 10,
                            text="Содержательная часть урока. Видео, аудио, текст и материалы.",
                            materials_size_gb=2.3,
                        )
            Enrollment.objects.get_or_create(user=student, course=course)

        # задание-круг
        task, _ = CircleTask.objects.get_or_create(
            title="В траве сидел кузнечик",
            defaults=dict(
                syllables_json="ДО,ТУ,РЭ,МО,МИ,ФА,ЗУ,СО",
                play_sounds=True,
            ),
        )
        if not task.sounds.exists():
            for i, s in enumerate(task.syllables):
                CircleSyllable.objects.create(task=task, syllable=s, order=i)

        # отзывы, основатели, FAQ
        if not Founder.objects.exists():
            for i, n in enumerate(["Михаил Романов", "Анатолий Петров", "Кирилл Иванов", "Дмитрий Смирнов"]):
                Founder.objects.create(name=n, role="Основатель", order=i)

        if not Testimonial.objects.exists():
            for i in range(2):
                Testimonial.objects.create(
                    author_name="И.И. Прохоров",
                    text="Прекрасный курс. Очень доволен подачей и результатом.",
                    order=i,
                )

        if not FAQ.objects.exists():
            for i, q in enumerate([
                "На каких инструментах можно учиться?",
                "Какие курсы доступны для продвинутых музыкантов?",
                "На каких курсах доступны для начинающих?",
                "Какие курсы по современной теории музыки вы предлагаете?",
            ]):
                FAQ.objects.create(question=q, answer="Подробнее по запросу.", order=i)

        if not HonorBoardEntry.objects.exists():
            for r, (score, note) in enumerate(
                [(13000, "Алексей Петров"), (12500, "Алексей Петров"), (12000, "Алексей Петров"), (12500, "Алексей Петров")],
                start=1,
            ):
                HonorBoardEntry.objects.create(user=student, rank=r, score=score, note=note)

        self.stdout.write(self.style.SUCCESS("Демо-данные созданы."))
        self.stdout.write("Логин админа:   admin / admin")
        self.stdout.write("Логин ученика:  student / student123")
