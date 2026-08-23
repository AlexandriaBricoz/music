from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.urls import reverse
from django.utils.text import slugify


class User(AbstractUser):
    """Пользователь с балансом Золотых кругов ММБ."""
    patronymic = models.CharField("Отчество", max_length=64, blank=True)
    avatar = models.ImageField("Аватар", upload_to="avatars/", blank=True, null=True)
    phone = models.CharField("Телефон", max_length=32, blank=True)
    golden_circles = models.PositiveIntegerField("Золотые круги ММБ", default=0)
    level = models.PositiveIntegerField("Уровень ученика", default=1)
    is_student = models.BooleanField("Ученик", default=True)
    bio = models.TextField("О себе", blank=True)
    is_email_verified = models.BooleanField("E-mail подтверждён", default=False)
    email_verified_at = models.DateTimeField("Когда подтверждён e-mail", null=True, blank=True)

    class Meta:
        verbose_name = "Пользователь"
        verbose_name_plural = "Пользователи"

    @property
    def display_initials(self) -> str:
        a = (self.first_name[:1] if self.first_name else "").upper()
        b = (self.last_name[:1] if self.last_name else "").upper()
        return (a + b) or (self.username[:2].upper() if self.username else "??")

    @property
    def full_name(self) -> str:
        parts = [p for p in (self.last_name, self.first_name, self.patronymic) if p]
        return " ".join(parts) or self.username


# ---------- Конструктор лендингов ----------

class Landing(models.Model):
    """Динамический лендинг, создаваемый администратором."""
    title = models.CharField("Заголовок", max_length=200)
    slug = models.SlugField("URL", unique=True)
    hero_title = models.CharField("Hero — заголовок", max_length=300, blank=True)
    hero_subtitle = models.CharField("Hero — подзаголовок", max_length=500, blank=True)
    hero_cta_text = models.CharField("CTA-кнопка", max_length=64, blank=True, default="Записаться")
    hero_video_url = models.URLField(
        "Видео в hero (Rutube / YouTube)", blank=True,
        help_text="Вставьте ссылку с Rutube или YouTube — встроится автоматически. Пусто = показывается фирменный блок «МАТРИЦЫ МУЗЫКИ».",
    )
    hero_video_file = models.FileField(
        "Файл видео в hero", upload_to="landing/hero_video/", blank=True, null=True,
        help_text="Загрузите mp4/webm, если хотите крутить своё видео вместо ссылки. Если указано — используется вместо ссылки.",
    )
    circle = models.ForeignKey(
        "CircleTask", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="landings", verbose_name="Круг на странице",
        help_text="Выберите задание-круг из каталога — он будет отображаться на этом лендинге. "
                  "Пусто — круг не показывается.",
    )
    product = models.ForeignKey(
        "Product", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="landings", verbose_name="Продвигаемый продукт",
        help_text="Если у лендинга есть продукт — CTA-кнопки автоматически ведут на его покупку. "
                  "Плюс с карточки продукта появляется ссылка «Открыть промо-страницу».",
    )
    is_home = models.BooleanField("Главная страница", default=False)
    is_published = models.BooleanField("Опубликован", default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Лендинг"
        verbose_name_plural = "Лендинги"
        ordering = ("-is_home", "title")

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        if self.is_home:
            return reverse("landing")
        return reverse("landing_page", args=[self.slug])

    @property
    def hero_video_embed_url(self) -> str:
        """Конвертирует ссылку в embed-формат для iframe (Rutube / YouTube)."""
        import re
        url = (self.hero_video_url or "").strip()
        if not url:
            return ""
        m = re.match(r"https?://rutube\.ru/video/([0-9a-f]+)/?", url, re.I)
        if m:
            return f"https://rutube.ru/play/embed/{m.group(1)}"
        m = re.match(r"https?://(?:www\.)?youtube\.com/watch\?[^ ]*v=([\w-]+)", url, re.I)
        if m:
            return f"https://www.youtube.com/embed/{m.group(1)}"
        m = re.match(r"https?://youtu\.be/([\w-]+)", url, re.I)
        if m:
            return f"https://www.youtube.com/embed/{m.group(1)}"
        return url


class LandingBlock(models.Model):
    """Блок лендинга — конструктор."""
    KIND_HERO = "hero"
    KIND_TEXT = "text"
    KIND_IMAGE = "image"
    KIND_VIDEO = "video"
    KIND_AUDIO = "audio"
    KIND_FEATURES = "features"
    KIND_BULLETS = "bullets"
    KIND_FAQ = "faq"
    KIND_AUTHOR = "author"
    KIND_TESTIMONIALS = "testimonials"
    KIND_FOUNDERS = "founders"
    KIND_COURSES = "courses"
    KIND_CTA = "cta"
    KIND_PRICING = "pricing"
    KIND_CIRCLE = "circle"

    KIND_CHOICES = [
        (KIND_HERO, "Hero (крупный заголовок + видео)"),
        (KIND_TEXT, "Текст"),
        (KIND_IMAGE, "Изображение"),
        (KIND_VIDEO, "Видео"),
        (KIND_AUDIO, "Аудио"),
        (KIND_FEATURES, "Преимущества (сетка карточек)"),
        (KIND_BULLETS, "Пункты «что вы получите»"),
        (KIND_COURSES, "Каталог курсов"),
        (KIND_TESTIMONIALS, "Отзывы"),
        (KIND_FAQ, "FAQ"),
        (KIND_FOUNDERS, "Основатели"),
        (KIND_AUTHOR, "Автор курса"),
        (KIND_CTA, "CTA — большая кнопка покупки"),
        (KIND_PRICING, "Цена продукта / оффер"),
        (KIND_CIRCLE, "Круг ММБ"),
    ]

    # Блоки, у которых есть собственные под-элементы (items).
    # Для testimonials/faq/founders items опциональны: если у блока нет ни одного
    # item, шаблон подставляет глобальный список (Testimonial/FAQ/Founder) — так
    # старые страницы продолжают работать, а на конкретном лендинге можно
    # переопределить содержимое своими элементами.
    KINDS_WITH_ITEMS = {KIND_FEATURES, KIND_BULLETS, KIND_TESTIMONIALS, KIND_FAQ, KIND_FOUNDERS, KIND_CTA}

    landing = models.ForeignKey(Landing, on_delete=models.CASCADE, related_name="blocks")
    kind = models.CharField("Тип блока", max_length=24, choices=KIND_CHOICES)
    title = models.CharField("Заголовок", max_length=200, blank=True)
    subtitle = models.CharField("Подзаголовок", max_length=500, blank=True)
    body = models.TextField(
        "Текст / описание", blank=True,
        help_text="Поддерживается перенос строк. Используется как основной контент для текстовых блоков и как описание для остальных.",
    )
    image = models.ImageField("Картинка", upload_to="landing_blocks/", blank=True, null=True)
    media_url = models.URLField("Внешний URL (видео/аудио)", blank=True)
    media_file = models.FileField(
        "Файл видео / аудио", upload_to="landing_blocks/media/", blank=True, null=True,
        help_text="Загрузите mp4/webm/mp3, если хотите использовать своё видео/аудио вместо ссылки. Если указано — используется вместо URL.",
    )
    button_text = models.CharField(
        "Текст на кнопке", max_length=100, blank=True,
        help_text="Например: «Купить курс», «Оставить заявку». Показывается в CTA и Hero-блоках.",
    )
    button_url = models.CharField(
        "Ссылка кнопки", max_length=500, blank=True,
        help_text="Куда ведёт кнопка. Пусто — если у лендинга привязан продукт, кнопка автоматически ведёт на покупку этого продукта.",
    )
    anchor = models.SlugField(
        "Якорь #", max_length=64, blank=True,
        help_text="Идентификатор для якоря (без #). Например: pricing — по нему можно ссылаться с других блоков.",
    )
    dark_theme = models.BooleanField(
        "Тёмная тема секции", default=False,
        help_text="Если включено — секция рисуется на тёмном фоне (визуально выделяется).",
    )
    order = models.PositiveIntegerField("Порядок", default=0)
    is_visible = models.BooleanField("Виден", default=True)

    class Meta:
        verbose_name = "Блок лендинга"
        verbose_name_plural = "Блоки лендинга"
        ordering = ("order", "id")

    def __str__(self):
        return f"{self.landing.title} · {self.get_kind_display()}"

    @property
    def media_embed_url(self) -> str:
        """Конвертирует media_url (Rutube/YouTube/VK) в embed-ссылку."""
        import re
        url = (self.media_url or "").strip()
        if not url:
            return ""
        m = re.match(r"https?://rutube\.ru/video/([0-9a-f]+)/?", url, re.I)
        if m:
            return f"https://rutube.ru/play/embed/{m.group(1)}"
        m = re.match(r"https?://(?:www\.)?youtube\.com/watch\?[^ ]*v=([\w-]+)", url, re.I)
        if m:
            return f"https://www.youtube.com/embed/{m.group(1)}"
        m = re.match(r"https?://youtu\.be/([\w-]+)", url, re.I)
        if m:
            return f"https://www.youtube.com/embed/{m.group(1)}"
        return url

    def resolved_button_url(self) -> str:
        """URL кнопки: явно указанный, либо checkout привязанного к лендингу продукта."""
        if self.button_url:
            return self.button_url
        product = getattr(self.landing, "product", None)
        if product:
            from django.urls import reverse
            return reverse("checkout", args=[product.slug])
        return ""


class LandingBlockItem(models.Model):
    """Под-элемент блока лендинга (карточка преимущества, пункт списка, слайд)."""
    block = models.ForeignKey(LandingBlock, on_delete=models.CASCADE, related_name="items")
    title = models.CharField("Заголовок", max_length=200, blank=True)
    subtitle = models.CharField("Подзаголовок", max_length=200, blank=True)
    text = models.TextField("Описание", blank=True)
    icon = models.CharField(
        "Иконка", max_length=16, blank=True,
        help_text="Одиночный emoji или знак: ✓, ★, 🎵, 🚀. Показывается перед заголовком.",
    )
    image = models.ImageField(
        "Картинка", upload_to="landing_items/", blank=True, null=True,
        help_text="Опционально — картинка для карточки/слайда.",
    )
    link_url = models.CharField(
        "Ссылка", max_length=500, blank=True,
        help_text="Куда ведёт клик по карточке (если нужно).",
    )
    order = models.PositiveSmallIntegerField("Порядок", default=0)

    class Meta:
        verbose_name = "Элемент блока"
        verbose_name_plural = "Элементы блока"
        ordering = ("order", "id")

    def __str__(self):
        return self.title or f"{self.block} · элемент #{self.pk}"


# ---------- Продукты, курсы, главы, уроки ----------

class Product(models.Model):
    """Любой продаваемый продукт: курс, доп материал, доступ."""
    title = models.CharField("Название", max_length=200)
    slug = models.SlugField("URL", unique=True, blank=True)
    short_description = models.CharField("Краткое описание", max_length=300, blank=True)
    description = models.TextField("Полное описание", blank=True)
    cover = models.ImageField("Обложка", upload_to="products/", blank=True, null=True)

    price_rub = models.DecimalField("Цена ₽", max_digits=10, decimal_places=2, default=0)
    price_circles = models.PositiveIntegerField("Цена в кругах ММБ", default=0)
    buyable_with_circles = models.BooleanField("Покупка за круги", default=False)

    reward_circles = models.PositiveIntegerField(
        "Кругов в награду за покупку", default=0,
        help_text="Сколько «Золотых кругов ММБ» начисляется ученику за покупку",
    )
    is_in_bonus_program = models.BooleanField("Входит в бонусную программу", default=True)
    is_active = models.BooleanField("Активен", default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Продукт"
        verbose_name_plural = "Продукты"
        ordering = ("-created_at",)

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title) or f"product-{self.pk or ''}"
        super().save(*args, **kwargs)


class Course(models.Model):
    """Курс — обёртка над Product с главами и уроками."""
    product = models.OneToOneField(
        Product, on_delete=models.CASCADE, related_name="course"
    )
    author_name = models.CharField("Автор курса", max_length=128, blank=True)
    author_photo = models.ImageField("Фото автора", upload_to="authors/", blank=True, null=True)
    author_bio = models.TextField("Био автора", blank=True)
    total_minutes = models.PositiveIntegerField("Длительность, мин.", default=0)

    class Meta:
        verbose_name = "Курс"
        verbose_name_plural = "Курсы"

    def __str__(self):
        return f"Курс: {self.product.title}"

    @property
    def title(self) -> str:
        return self.product.title

    @property
    def lessons_count(self) -> int:
        return Lesson.objects.filter(chapter__course=self).count()


class Chapter(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="chapters")
    title = models.CharField("Глава", max_length=200)
    order = models.PositiveIntegerField("Порядок", default=0)

    class Meta:
        verbose_name = "Глава"
        verbose_name_plural = "Главы"
        ordering = ("order", "id")

    def __str__(self):
        return self.title


class Lesson(models.Model):
    chapter = models.ForeignKey(Chapter, on_delete=models.CASCADE, related_name="lessons")
    title = models.CharField("Название урока", max_length=200)
    order = models.PositiveIntegerField("Порядок", default=0)
    video_url = models.URLField(
        "Ссылка на видео (Rutube / YouTube)", blank=True,
        help_text="Пример embed-ссылки Rutube: https://rutube.ru/play/embed/xxxxxxxx",
    )
    video_file = models.FileField("Файл видео", upload_to="lessons/video/", blank=True, null=True)
    audio_file = models.FileField(
        "Аудиофайл урока", upload_to="lessons/audio/", blank=True, null=True,
        help_text=".mp3 / .m4a / .ogg — будет проигрываться, если не задано видео.",
    )
    cover_image = models.ImageField(
        "Обложка / фото урока", upload_to="lessons/covers/", blank=True, null=True,
        help_text="Если не задано видео и не задано аудио — показывается эта картинка "
                  "в плеере. Например, скан партитуры, схема или иллюстрация.",
    )
    text = models.TextField(
        "Текст урока", blank=True,
        help_text="Основной текст урока (теория, инструкции, задания). "
                  "Показывается под плеером. Если ни видео/аудио/картинки нет — "
                  "плеер скрывается и остаётся только текст.",
    )
    duration_seconds = models.PositiveIntegerField("Длительность, сек.", default=0)
    materials_zip = models.FileField(
        "Материалы (.zip)", upload_to="lessons/materials/", blank=True, null=True
    )
    materials_size_gb = models.DecimalField(
        "Размер материалов (GB)", max_digits=5, decimal_places=2, default=0
    )

    class Meta:
        verbose_name = "Урок"
        verbose_name_plural = "Уроки"
        ordering = ("order", "id")

    def __str__(self):
        return self.title

    @property
    def duration_label(self) -> str:
        m, s = divmod(self.duration_seconds or 0, 60)
        return f"{m:02d}:{s:02d}"

    @property
    def video_embed_url(self) -> str:
        """Возвращает embed-URL независимо от того, какую ссылку вставили в админке.
        Поддерживает Rutube, YouTube, VK Video."""
        import re
        url = (self.video_url or "").strip()
        if not url:
            return ""
        # Rutube: страница «/video/<hash>/» → «/play/embed/<hash>»
        m = re.match(r"https?://rutube\.ru/video/([0-9a-f]+)/?", url, re.I)
        if m:
            return f"https://rutube.ru/play/embed/{m.group(1)}"
        # YouTube watch / youtu.be → /embed/
        m = re.match(r"https?://(?:www\.)?youtube\.com/watch\?[^ ]*v=([\w-]+)", url, re.I)
        if m:
            return f"https://www.youtube.com/embed/{m.group(1)}"
        m = re.match(r"https?://youtu\.be/([\w-]+)", url, re.I)
        if m:
            return f"https://www.youtube.com/embed/{m.group(1)}"
        # Уже embed-ссылка / другой провайдер — отдаём как есть
        return url


class LessonAsset(models.Model):
    """Доп. материалы урока: видео, аудио, текст, фото, круг ММБ."""
    KIND = [
        ("video",  "Видео"),
        ("audio",  "Аудио"),
        ("image",  "Изображение"),
        ("text",   "Текст"),
        ("file",   "Файл"),
        ("circle", "Круг ММБ"),
    ]
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="assets")
    kind = models.CharField(max_length=10, choices=KIND, default="text")
    title = models.CharField("Заголовок", max_length=200, blank=True)
    body = models.TextField("Описание / текст", blank=True)
    file = models.FileField(
        "Файл (видео / аудио / фото / документ)", upload_to="lessons/assets/",
        blank=True, null=True,
        help_text="Для видео можно загрузить mp4/webm сюда — тогда он будет проигрываться прямо на странице урока.",
    )
    video_url = models.URLField(
        "Ссылка на видео", blank=True,
        help_text="Rutube / YouTube / VK Video. Альтернатива загруженному файлу — если указана, используется вместо файла.",
    )
    circle = models.ForeignKey(
        "CircleTask", on_delete=models.SET_NULL, blank=True, null=True,
        related_name="lesson_assets", verbose_name="Круг ММБ",
        help_text="Выберите задание-круг из списка. Показывается только для типа «Круг ММБ».",
    )
    order = models.PositiveIntegerField("Порядок", default=0)

    class Meta:
        verbose_name = "Материал урока"
        verbose_name_plural = "Материалы урока"
        ordering = ("order", "id")

    def __str__(self):
        return self.title or f"{self.get_kind_display()} #{self.pk}"

    @property
    def video_embed_url(self) -> str:
        """Embed-URL из video_url (Rutube / YouTube / VK)."""
        import re
        url = (self.video_url or "").strip()
        if not url:
            return ""
        m = re.match(r"https?://rutube\.ru/video/([0-9a-f]+)/?", url, re.I)
        if m:
            return f"https://rutube.ru/play/embed/{m.group(1)}"
        m = re.match(r"https?://(?:www\.)?youtube\.com/watch\?[^ ]*v=([\w-]+)", url, re.I)
        if m:
            return f"https://www.youtube.com/embed/{m.group(1)}"
        m = re.match(r"https?://youtu\.be/([\w-]+)", url, re.I)
        if m:
            return f"https://www.youtube.com/embed/{m.group(1)}"
        return url


# ---------- Заказы и прогресс ----------

class Order(models.Model):
    STATUS = [
        ("pending", "Ожидает оплаты"),
        ("paid", "Оплачен"),
        ("cancelled", "Отменён"),
    ]
    PAYMENT = [
        ("money", "Деньги"),
        ("circles", "Круги ММБ"),
    ]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="orders")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="orders")
    payment = models.CharField("Способ оплаты", max_length=10, choices=PAYMENT, default="money")
    amount_rub = models.DecimalField("Сумма ₽", max_digits=10, decimal_places=2, default=0)
    amount_circles = models.PositiveIntegerField("Сумма кругов", default=0)
    status = models.CharField("Статус", max_length=12, choices=STATUS, default="pending")
    external_id = models.CharField("ID платежа у провайдера", max_length=64, blank=True, db_index=True)
    payment_url = models.URLField("Ссылка на форму оплаты", max_length=500, blank=True)
    buyer_email = models.EmailField("E-mail плательщика (для чека)", blank=True)
    buyer_phone = models.CharField("Телефон плательщика", max_length=32, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Заказ"
        verbose_name_plural = "Заказы"
        ordering = ("-created_at",)

    def __str__(self):
        return f"#{self.pk} {self.product} → {self.user}"


class Enrollment(models.Model):
    """Доступ ученика к курсу. Создаётся после оплаты."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="enrollments")
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="enrollments")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Доступ к курсу"
        verbose_name_plural = "Доступы к курсам"
        unique_together = (("user", "course"),)

    def __str__(self):
        return f"{self.user} ⇒ {self.course}"

    @property
    def progress_percent(self) -> int:
        total = self.course.lessons_count
        if not total:
            return 0
        done = LessonProgress.objects.filter(
            user=self.user, lesson__chapter__course=self.course, is_completed=True
        ).count()
        return int(done * 100 / total)


class LessonProgress(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE)
    is_completed = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = (("user", "lesson"),)
        verbose_name = "Прогресс по уроку"
        verbose_name_plural = "Прогресс по урокам"

    def __str__(self):
        return f"{self.user} · {self.lesson} · {'✓' if self.is_completed else '·'}"


# ---------- Круг ММБ ----------

class CircleTask(models.Model):
    """Домашнее задание-круг (8 слогов + центр).

    Может быть привязан к нескольким урокам сразу (через M2M `lessons`).
    """
    title = models.CharField("Название задания", max_length=200)
    description = models.TextField(
        "Описание задания", blank=True,
        help_text="Инструкции для ученика: что нужно сделать, "
                  "на что обратить внимание. Показывается под медиа/кругом "
                  "на странице домашнего задания.",
    )
    # ===== Media для задания (аналогично уроку) =====
    hw_video_url = models.URLField(
        "Ссылка на видео (Rutube / YouTube)", blank=True,
        help_text="Например: https://rutube.ru/video/xxxxxxxx/ — если задание в формате «посмотрите видео».",
    )
    hw_video_file = models.FileField(
        "Файл видео", upload_to="hw/video/", blank=True, null=True,
    )
    hw_audio_file = models.FileField(
        "Аудиофайл задания", upload_to="hw/audio/", blank=True, null=True,
        help_text=".mp3 / .m4a / .ogg",
    )
    hw_image = models.ImageField(
        "Обложка / фото задания", upload_to="hw/images/", blank=True, null=True,
        help_text="Показывается в плеере, если видео и аудио не заданы.",
    )
    show_circle = models.BooleanField(
        "Показывать круг ММБ на странице задания", default=True,
        help_text="Если выключить — на странице будет только медиа/текст без круга. "
                  "Полезно для текстовых или видео-заданий без интерактива.",
    )
    lessons = models.ManyToManyField(
        Lesson, blank=True,
        related_name="circle_tasks", verbose_name="Уроки",
        help_text="Отметьте один или несколько уроков — круг будет доступен во всех выбранных уроках.",
    )
    songs = models.ManyToManyField(
        "LandingSong", blank=True,
        related_name="circle_tasks", verbose_name="Мелодии",
        help_text="Отметьте любые мелодии из каталога — они появятся под кругом с кнопкой «Играть».",
    )
    syllables_json = models.CharField(
        "Слоги (через запятую)",
        max_length=500,
        default="ДО,ТУ,РЭ,МО,МИ,ФА,ЗУ,СО",
        help_text="Слоги по часовой стрелке с верха круга. "
                  "Количество не ограничено — сектор будет столько, сколько вы перечислите. "
                  "Чем больше слогов, тем уже сектора. Оптимально 4-16.",
    )
    center_image = models.ImageField(
        "Картинка в центре", upload_to="circles/", blank=True, null=True
    )
    accent_color = models.CharField("Цвет акцента", max_length=16, default="#D9B601")
    font_size = models.PositiveSmallIntegerField("Размер шрифта слогов", default=36)
    play_sounds = models.BooleanField("Озвучивать слоги", default=True)
    tempo_bpm = models.PositiveSmallIntegerField(
        "Темп круга (BPM)", default=100,
        help_text="Задаёт длительность одной доли: 60 000 / BPM миллисекунд. "
                  "Используется для длительности «затухания» звуков слогов.",
    )
    show_main_syllables = models.BooleanField(
        "Показывать слоги основного круга", default=True,
        help_text="Если выключить, основной круг будет без слогов — полезно, когда вся работа в кастомных кольцах.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Задание-круг"
        verbose_name_plural = "Задания-круги"

    def __str__(self):
        return self.title

    @property
    def syllables(self) -> list[str]:
        return [s.strip() for s in self.syllables_json.split(",") if s.strip()]

    @property
    def hw_video_embed_url(self) -> str:
        """Embed-URL для Rutube / YouTube (аналогично Lesson.video_embed_url)."""
        import re
        url = (self.hw_video_url or "").strip()
        if not url:
            return ""
        m = re.match(r"https?://rutube\.ru/video/([0-9a-f]+)/?", url, re.I)
        if m:
            return f"https://rutube.ru/play/embed/{m.group(1)}"
        m = re.match(r"https?://(?:www\.)?youtube\.com/watch\?[^ ]*v=([\w-]+)", url, re.I)
        if m:
            return f"https://www.youtube.com/embed/{m.group(1)}"
        m = re.match(r"https?://youtu\.be/([\w-]+)", url, re.I)
        if m:
            return f"https://www.youtube.com/embed/{m.group(1)}"
        return url

    @property
    def has_media(self) -> bool:
        return bool(self.hw_video_file or self.hw_video_url
                    or self.hw_audio_file or self.hw_image)


class CircleSyllable(models.Model):
    """Слог в круге со звуком."""
    task = models.ForeignKey(CircleTask, on_delete=models.CASCADE, related_name="sounds")
    syllable = models.CharField("Слог", max_length=8)
    audio = models.FileField("Аудиофайл", upload_to="circles/audio/", blank=True, null=True)
    color = models.CharField(
        "Цвет сектора", max_length=16, blank=True,
        help_text="Индивидуальный цвет клетки на основном кольце. "
                  "Если пусто — используется стандартная шахматка.",
    )
    fade_beats = models.FloatField(
        "Затухание (в долях)", default=0,
        help_text="Сколько долей темпа звук плавно угасает до тишины. "
                  "0 — без затухания (проигрывается полностью). "
                  "0.25 = шестнадцатая, 0.5 = восьмая, 1 = четверть, 2 = половинная.",
    )
    enabled = models.BooleanField("Включён", default=True)
    order = models.PositiveSmallIntegerField("Порядок", default=0)

    class Meta:
        verbose_name = "Слог круга"
        verbose_name_plural = "Слоги круга"
        ordering = ("order",)

    def __str__(self):
        return f"{self.task} · {self.syllable}"


class CircleRing(models.Model):
    """Дополнительное кольцо вокруг или внутри основного круга."""
    POSITION = [
        ("outer", "Снаружи"),
        ("inner", "Внутри"),
    ]
    task = models.ForeignKey(
        CircleTask, on_delete=models.CASCADE, related_name="rings",
        verbose_name="Задание-круг",
    )
    title = models.CharField("Название", max_length=80, blank=True,
        help_text="Например «Высокий регистр» — для удобства в админке")
    position = models.CharField("Положение", max_length=8, choices=POSITION, default="outer")
    distance = models.PositiveSmallIntegerField(
        "Номер уровня", default=1,
        help_text="1 = ближе к основному кольцу, 2/3/4 = дальше",
    )
    syllables_text = models.CharField(
        "Слоги (через запятую)", max_length=200,
        default="ДО,РЭ,МИ,ФА,СО,ЛЯ,СИ,ДО",
        help_text="По часовой с верха. Можно использовать любые слоги — не обязательно из основного списка.",
    )
    color = models.CharField("Цвет", max_length=16, default="#838383")
    opacity = models.PositiveSmallIntegerField(
        "Прозрачность %", default=60, help_text="0–100",
    )
    is_active = models.BooleanField("Показывать на круге", default=True)
    show_ticks = models.BooleanField(
        "Декоративные чёрточки между секторами", default=True,
        help_text="Тонкие штрихи внутри секторов кольца — как у мандалы из Figma. Выключите, если не нужно.",
    )
    order = models.PositiveSmallIntegerField("Порядок (по умолчанию = distance)", default=0)

    class Meta:
        verbose_name = "Кольцо круга ММБ"
        verbose_name_plural = "Кольца круга ММБ"
        ordering = ("position", "distance", "order", "id")

    def __str__(self):
        return f"{self.task.title} · {self.display_name}"

    @property
    def syllables(self) -> list[str]:
        return [s.strip() for s in self.syllables_text.split(",") if s.strip()]

    @property
    def suffix(self) -> str:
        """Суффикс слогов кольца. Наружу: "1","2","3". Внутрь: "-1","-2","-3"."""
        n = int(self.distance or 1)
        return f"-{n}" if self.position == "inner" else f"{n}"

    @property
    def display_name(self) -> str:
        return f"Кольцо{self.suffix}"

    def sounds_by_main_position(self) -> list[tuple[str, str]]:
        # Мелодия пишется в терминах слогов главного круга: токен «ЗУ-1» = звук
        # в кольце с суффиксом «-1» на той же позиции, где в главном стоит «ЗУ».
        # Так имена на кольце могут быть любыми, а мелодия остаётся читаемой.
        main = self.task.syllables
        ring_syls = self.syllables
        by_ring_syl = {s.syllable: s for s in self.sounds.all()}
        pairs: list[tuple[str, str]] = []
        for i, main_syl in enumerate(main):
            if i >= len(ring_syls):
                break
            rs = by_ring_syl.get(ring_syls[i])
            if rs and rs.audio:
                pairs.append((main_syl, rs.audio.url))
        return pairs


class CircleRingSound(models.Model):
    """Настройки клетки кольца: звук и цвет для конкретного слога."""
    ring = models.ForeignKey(
        CircleRing, on_delete=models.CASCADE, related_name="sounds",
        verbose_name="Кольцо",
    )
    syllable = models.CharField("Слог", max_length=8)
    audio = models.FileField("Аудио", upload_to="circles/audio_rings/", blank=True, null=True)
    color = models.CharField(
        "Цвет клетки", max_length=16, blank=True,
        help_text="Индивидуальный цвет сектора (например #FF3355). "
                  "Если пусто — используется общий цвет кольца.",
    )
    fade_beats = models.FloatField(
        "Затухание (в долях)", default=0,
        help_text="Сколько долей темпа звук плавно угасает до тишины. "
                  "0 — без затухания. 0.5 = восьмая, 1 = четверть, 2 = половинная.",
    )

    class Meta:
        verbose_name = "Клетка кольца (звук + цвет)"
        verbose_name_plural = "Клетки кольца (звуки и цвета)"
        unique_together = (("ring", "syllable"),)

    def __str__(self):
        return f"{self.ring} · {self.syllable}"


class CircleSubmission(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    task = models.ForeignKey(CircleTask, on_delete=models.CASCADE, related_name="submissions")
    is_done = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Сдача задания-круга"
        verbose_name_plural = "Сдачи задания-круга"


class CircleComment(models.Model):
    """Комментарий ученика к домашнему заданию (кругу)."""
    task = models.ForeignKey(CircleTask, on_delete=models.CASCADE, related_name="comments")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="circle_comments")
    text = models.TextField("Текст")
    created_at = models.DateTimeField(auto_now_add=True)
    likes = models.PositiveIntegerField("Лайков", default=0)

    class Meta:
        verbose_name = "Комментарий к заданию-кругу"
        verbose_name_plural = "Комментарии к заданиям-кругам"
        ordering = ("-created_at",)


# ---------- Доска почёта, FAQ, отзывы, основатели ----------

class HonorBoardEntry(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="honors")
    rank = models.PositiveIntegerField("Место", default=0)
    score = models.PositiveIntegerField("Очки", default=0)
    note = models.CharField("Курс/комментарий", max_length=200, blank=True)

    class Meta:
        verbose_name = "Место в Доске почёта"
        verbose_name_plural = "Доска почёта"
        ordering = ("rank",)

    def __str__(self):
        return f"#{self.rank} {self.user}"


class FAQ(models.Model):
    question = models.CharField("Вопрос", max_length=300)
    answer = models.TextField("Ответ")
    order = models.PositiveIntegerField("Порядок", default=0)
    is_visible = models.BooleanField("Показывать", default=True)

    class Meta:
        verbose_name = "Вопрос FAQ"
        verbose_name_plural = "FAQ"
        ordering = ("order", "id")

    def __str__(self):
        return self.question


class Testimonial(models.Model):
    author_name = models.CharField("Имя", max_length=128)
    author_photo = models.ImageField("Фото", upload_to="testimonials/", blank=True, null=True)
    text = models.TextField("Отзыв")
    order = models.PositiveIntegerField("Порядок", default=0)
    is_visible = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Отзыв"
        verbose_name_plural = "Отзывы"
        ordering = ("order", "id")

    def __str__(self):
        return self.author_name


class Founder(models.Model):
    name = models.CharField("ФИО", max_length=128)
    role = models.CharField("Роль", max_length=128, blank=True)
    photo = models.ImageField("Фото", upload_to="founders/", blank=True, null=True)
    bio = models.TextField("Био", blank=True)
    order = models.PositiveIntegerField("Порядок", default=0)

    class Meta:
        verbose_name = "Основатель"
        verbose_name_plural = "Основатели"
        ordering = ("order", "id")

    def __str__(self):
        return self.name


class LessonComment(models.Model):
    """Комментарий ученика к уроку."""
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="comments")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="lesson_comments")
    text = models.TextField("Текст")
    created_at = models.DateTimeField(auto_now_add=True)
    likes = models.PositiveIntegerField("Лайков", default=0)

    class Meta:
        verbose_name = "Комментарий к уроку"
        verbose_name_plural = "Комментарии к урокам"
        ordering = ("-created_at",)

    def __str__(self):
        return f"#{self.pk} {self.user} → {self.lesson}"


class Syllable(models.Model):
    """Глобальный список слогов для круга ММБ (12 по умолчанию, переименуемые)."""
    name = models.CharField("Название слога", max_length=8, unique=True)
    order = models.PositiveSmallIntegerField("Порядок", default=0)
    audio = models.FileField(
        "Аудио", upload_to="syllables/", blank=True, null=True,
        help_text="Если пусто — берётся синтезированный WAV из static/audio/syllables/",
    )

    class Meta:
        verbose_name = "Слог круга"
        verbose_name_plural = "Слоги круга (глобальный список)"
        ordering = ("order", "id")

    def __str__(self):
        return self.name


class LandingSong(models.Model):
    """Мелодия для круга. Используется на лендинге и на страницах заданий-кругов.

    Мелодия задаётся строкой слогов через пробел: «ТУ ТУ РЭ МО ТУ».
    Поддерживается «|» как пауза. Темп — BPM.
    """
    name = models.CharField("Название", max_length=100)
    slug = models.SlugField("URL", unique=True, blank=True)
    melody = models.TextField(
        "Мелодия",
        default="ТУ ТУ РЭ МО ТУ",
        help_text="Слоги через пробел. «|» = пауза. Пример: «ТУ РЭ МО | ФА СО»",
    )
    tempo = models.PositiveSmallIntegerField(
        "Темп (BPM)", default=100,
        help_text="Темп в ударах в минуту (BPM). Стандартные значения: 60–180. "
                  "Например, 120 BPM = умеренный темп марша, 60 BPM = пульс в покое.",
    )
    order = models.PositiveSmallIntegerField("Порядок", default=0)
    is_active = models.BooleanField(
        "Показывать на лендинге", default=True,
        help_text="Если включено — мелодия появится в блоке под кругом на лендинге. "
                  "На страницах заданий-кругов мелодия показывается по её привязке к конкретному кругу и не зависит от этого флага.",
    )

    class Meta:
        verbose_name = "Мелодия"
        verbose_name_plural = "Мелодии"
        ordering = ("order", "id")

    def __str__(self):
        return self.name

    def syllables_list(self):
        """Возвращает список слогов (пауза = пустая строка)."""
        out = []
        for token in self.melody.split():
            out.append("" if token == "|" else token.upper())
        return out


class SiteSettings(models.Model):
    """Глобальные настройки сайта (один экземпляр)."""
    AGE_RATINGS = [("0+", "0+"), ("6+", "6+"), ("12+", "12+"), ("16+", "16+"), ("18+", "18+")]

    phone = models.CharField("Телефон", max_length=32, default="8 999 989-71-55")
    email = models.EmailField("E-mail", default="matricimuziki@mail.ru")
    ip_name = models.CharField("ИП", max_length=200, default="САВВОВ ВЛАДИСЛАВ АЛЕКСАНДРОВИЧ")
    inn = models.CharField("ИНН", max_length=20, default="511501220400")
    ogrnip = models.CharField("ОГРНИП", max_length=20, default="318774600141629")
    legal_address = models.CharField("Юр. адрес ИП", max_length=300, blank=True,
        help_text="Обязателен по ст. 26.1 ЗоЗПП для дистанционной продажи")
    age_rating = models.CharField("Возрастная маркировка", max_length=4,
        choices=AGE_RATINGS, default="6+",
        help_text="436-ФЗ. Обязательно показывать в футере сайта.")
    rkn_notification_number = models.CharField("Номер уведомления РКН об обработке ПД",
        max_length=64, blank=True,
        help_text="Оформляется через pd.rkn.gov.ru; впишите номер после регистрации оператора.")
    privacy_version = models.CharField("Версия политики обработки ПД",
        max_length=16, default="1.0",
        help_text="Меняйте при существенных правках политики — потребуется собрать согласия заново.")

    class Meta:
        verbose_name = "Настройки сайта"
        verbose_name_plural = "Настройки сайта"

    def __str__(self):
        return "Настройки сайта"

    @classmethod
    def load(cls):
        obj = cls.objects.first()
        if obj is None:
            obj = cls.objects.create()
        return obj


class UserConsent(models.Model):
    """Факт согласия пользователя с юр. документом. Обязательно по 152-ФЗ ст. 9 ч. 4:
    оператор должен иметь возможность доказать факт получения согласия субъекта ПД.
    """
    KINDS = [
        ("privacy", "Согласие на обработку персональных данных"),
        ("offer", "Акцепт публичной оферты"),
        ("cookie", "Согласие на использование cookie"),
    ]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="consents")
    session_key = models.CharField("Ключ сессии", max_length=64, blank=True, db_index=True,
        help_text="Для анонимных согласий (cookie-баннер до логина).")
    kind = models.CharField("Тип согласия", max_length=16, choices=KINDS)
    document_version = models.CharField("Версия документа", max_length=16, default="1.0")
    ip_address = models.GenericIPAddressField("IP", null=True, blank=True)
    user_agent = models.CharField("User-Agent", max_length=400, blank=True)
    context = models.CharField("Контекст (форма/URL)", max_length=120, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Согласие пользователя"
        verbose_name_plural = "Согласия пользователей"
        ordering = ("-created_at",)
        indexes = [models.Index(fields=("user", "kind")), models.Index(fields=("kind", "created_at"))]

    def __str__(self):
        who = self.user or f"session:{self.session_key[:8]}"
        return f"{who} — {self.get_kind_display()} v{self.document_version} @ {self.created_at:%Y-%m-%d %H:%M}"


class EmailToken(models.Model):
    """Одноразовый токен по e-mail: подтверждение почты, сброс/смена пароля.

    Храним только SHA-256 хеш токена. Ссылка содержит raw-токен;
    сравнение — по хешу, поэтому дамп БД не даёт возможности подделать ссылку.
    """
    KIND_EMAIL_VERIFY = "email_verify"
    KIND_PASSWORD_RESET = "password_reset"
    KIND_EMAIL_CHANGE = "email_change"
    KIND_CHOICES = [
        (KIND_EMAIL_VERIFY, "Подтверждение e-mail"),
        (KIND_PASSWORD_RESET, "Сброс пароля"),
        (KIND_EMAIL_CHANGE, "Смена e-mail"),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="email_tokens")
    kind = models.CharField("Тип", max_length=20, choices=KIND_CHOICES)
    token_hash = models.CharField("SHA-256(token)", max_length=64, db_index=True)
    payload = models.CharField("Доп. данные (новый e-mail и т.п.)", max_length=254, blank=True)
    expires_at = models.DateTimeField("Действует до")
    used_at = models.DateTimeField("Использован", null=True, blank=True)
    created_ip = models.GenericIPAddressField("IP", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "E-mail токен"
        verbose_name_plural = "E-mail токены"
        indexes = [
            models.Index(fields=("user", "kind")),
            models.Index(fields=("kind", "expires_at")),
        ]

    def __str__(self):
        return f"{self.user_id}: {self.kind} ({self.expires_at:%Y-%m-%d %H:%M})"

    @staticmethod
    def hash_token(raw: str) -> str:
        import hashlib
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def is_valid(self) -> bool:
        from django.utils import timezone
        return self.used_at is None and self.expires_at > timezone.now()

    def mark_used(self):
        from django.utils import timezone
        self.used_at = timezone.now()
        self.save(update_fields=["used_at"])

    @classmethod
    def issue(cls, user, kind: str, *, ttl_hours: int = 24,
              payload: str = "", ip: str | None = None) -> tuple["EmailToken", str]:
        """Выпускает токен и возвращает (объект, raw-токен). Raw — только здесь;
        в БД сохраняется хеш."""
        import secrets
        from datetime import timedelta
        from django.utils import timezone
        # Инвалидируем прошлые непрочитанные токены того же типа для user.
        cls.objects.filter(user=user, kind=kind, used_at__isnull=True).update(
            used_at=timezone.now()
        )
        raw = secrets.token_urlsafe(32)
        obj = cls.objects.create(
            user=user, kind=kind,
            token_hash=cls.hash_token(raw),
            payload=payload[:254],
            expires_at=timezone.now() + timedelta(hours=ttl_hours),
            created_ip=ip,
        )
        return obj, raw

    @classmethod
    def consume(cls, raw: str, kind: str) -> "EmailToken | None":
        """Находит валидный токен по raw-значению и типу. НЕ помечает used."""
        h = cls.hash_token(raw)
        obj = cls.objects.filter(token_hash=h, kind=kind).select_related("user").first()
        if obj and obj.is_valid():
            return obj
        return None
