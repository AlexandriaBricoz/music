"""ModelForms для кастомной админ-панели (/panel/).

Все формы используют общий CSS-класс `input` (или `select`/`textarea`/`checkbox__box`)
из components/forms.css. Базовая форма прокидывает класс автоматически.
"""
from django import forms
from django.forms.models import ModelMultipleChoiceField

from .models import (
    Chapter,
    CircleRing,
    CircleRingSound,
    CircleSyllable,
    CircleTask,
    Course,
    FAQ,
    Founder,
    HonorBoardEntry,
    Landing,
    LandingBlock,
    LandingBlockItem,
    LandingSong,
    Lesson,
    LessonAsset,
    Product,
    SiteSettings,
    Syllable,
    Testimonial,
    User,
)


# ---------- Базовый класс ----------

IMAGE_HELP = "Форматы: JPEG, PNG, WebP, GIF. Рекомендуемый размер до 5 МБ."
AUDIO_HELP = "Форматы: MP3, WAV, M4A, OGG. Рекомендуемый размер до 50 МБ."
VIDEO_HELP = "Форматы: MP4, WebM, MOV. Рекомендуемый размер до 500 МБ."


def _append_help(field, note: str) -> None:
    if note in (field.help_text or ""):
        return
    field.help_text = f"{field.help_text} {note}".strip() if field.help_text else note


class PanelMixin:
    """Подмешивает CSS-классы из components/forms.css каждому полю."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            widget = field.widget
            css = widget.attrs.get("class", "")
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs["class"] = (css + " panel-checkbox").strip()
            elif isinstance(widget, forms.CheckboxSelectMultiple):
                widget.attrs["class"] = (css + " panel-checkboxes").strip()
            elif isinstance(widget, forms.Select):
                widget.attrs["class"] = (css + " select").strip()
            elif isinstance(widget, forms.Textarea):
                widget.attrs.setdefault("rows", 4)
                widget.attrs["class"] = (css + " textarea").strip()
            elif isinstance(widget, (forms.FileInput, forms.ClearableFileInput)):
                widget.attrs["class"] = (css + " input file-input").strip()
                # Фильтр системного диалога + подсказка про форматы. Явный accept
                # выше в конкретной форме перекрывает; тут — общие дефолты по имени поля.
                explicit_accept = widget.attrs.get("accept")
                is_image = isinstance(field, forms.ImageField)
                lname = name.lower()
                if is_image:
                    widget.attrs.setdefault("accept", "image/*")
                    _append_help(field, IMAGE_HELP)
                elif not explicit_accept and "audio" in lname:
                    widget.attrs["accept"] = "audio/*"
                    _append_help(field, AUDIO_HELP)
                elif not explicit_accept and "video" in lname:
                    widget.attrs["accept"] = "video/*"
                    _append_help(field, VIDEO_HELP)
                elif explicit_accept == "image/*":
                    _append_help(field, IMAGE_HELP)
                elif explicit_accept == "audio/*":
                    _append_help(field, AUDIO_HELP)
                elif explicit_accept == "video/*":
                    _append_help(field, VIDEO_HELP)
            else:
                widget.attrs["class"] = (css + " input").strip()


# ---------- Продукт / Курс ----------

class ProductForm(PanelMixin, forms.ModelForm):
    class Meta:
        model = Product
        fields = [
            "title", "slug", "short_description", "description", "cover",
            "price_rub", "price_circles", "buyable_with_circles",
            "reward_circles", "is_active",
        ]


class CourseForm(PanelMixin, forms.ModelForm):
    """Inline-форма курса на странице продукта — поле `product` задаётся в view."""

    class Meta:
        model = Course
        fields = ["author_name", "author_photo", "author_bio", "total_minutes"]


class ChapterForm(PanelMixin, forms.ModelForm):
    class Meta:
        model = Chapter
        fields = ["title", "order"]


class LessonForm(PanelMixin, forms.ModelForm):
    class Meta:
        model = Lesson
        fields = [
            "title", "order",
            "video_url", "video_file", "audio_file", "cover_image", "text",
            "duration_seconds", "materials_zip", "materials_size_gb",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Материалы урока — только ZIP-архив.
        if "materials_zip" in self.fields:
            w = self.fields["materials_zip"].widget
            w.attrs.setdefault("accept", ".zip,application/zip,application/x-zip-compressed")
            _append_help(self.fields["materials_zip"],
                         "Только ZIP-архив. Рекомендуемый размер до 1 ГБ.")


class LessonAssetForm(PanelMixin, forms.ModelForm):
    class Meta:
        model = LessonAsset
        fields = ["kind", "title", "body", "circle", "video_url", "file", "order"]

    def clean(self):
        cleaned = super().clean()
        kind = cleaned.get("kind")
        # Круг ММБ имеет смысл только при типе «Круг» — иначе сбрасываем связь
        if kind != "circle":
            cleaned["circle"] = None
        # Для видео нужен либо URL, либо загруженный файл — что-то одно
        if kind == "video":
            has_url = bool(cleaned.get("video_url"))
            # Файл: либо новый залит в POST, либо уже прикреплён к записи
            has_file = bool(cleaned.get("file")) or bool(
                self.instance and self.instance.pk and self.instance.file
            )
            if not has_url and not has_file:
                self.add_error(
                    "video_url",
                    "Укажите ссылку на видео (Rutube / YouTube / VK) "
                    "или загрузите файл видео в поле «Файл».",
                )
        # Для круга — нужен выбранный CircleTask
        if kind == "circle" and not cleaned.get("circle"):
            self.add_error("circle", "Выберите задание-круг из списка.")
        return cleaned


# ---------- Круги ----------

class _LessonPickerField(ModelMultipleChoiceField):
    def label_from_instance(self, obj):
        return obj.title


class LessonTreeWidget(forms.CheckboxSelectMultiple):
    """Виджет-дерево: Курс → Глава → Уроки с раскрытием и групповым выбором."""
    template_name = "panel/_lesson_tree_widget.html"

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        # Собираем множество выбранных ID
        selected_ids = set()
        if value:
            for v in value:
                try:
                    selected_ids.add(int(v))
                except (ValueError, TypeError):
                    pass
        # Собираем структуру: courses → chapters → lessons
        qs = Lesson.objects.select_related(
            "chapter__course__product"
        ).order_by(
            "chapter__course_id", "chapter__order", "order", "id"
        )
        tree = {}
        total = 0
        for lesson in qs:
            total += 1
            course_id = lesson.chapter.course_id
            chapter_id = lesson.chapter_id
            course_title = lesson.chapter.course.product.title
            if course_id not in tree:
                tree[course_id] = {
                    "id": course_id,
                    "title": course_title,
                    "chapters": {},
                }
            chapters = tree[course_id]["chapters"]
            if chapter_id not in chapters:
                chapters[chapter_id] = {
                    "id": chapter_id,
                    "title": lesson.chapter.title,
                    "order": lesson.chapter.order,
                    "lessons": [],
                    "selected_in_chapter": 0,
                }
            chapters[chapter_id]["lessons"].append(lesson)
            if lesson.id in selected_ids:
                chapters[chapter_id]["selected_in_chapter"] += 1
        # dict → отсортированные списки
        courses = []
        for course_id in sorted(tree.keys()):
            course = tree[course_id]
            course["chapters"] = sorted(
                course["chapters"].values(),
                key=lambda ch: (ch["order"], ch["id"]),
            )
            course["selected_in_course"] = sum(
                ch["selected_in_chapter"] for ch in course["chapters"]
            )
            course["total_in_course"] = sum(
                len(ch["lessons"]) for ch in course["chapters"]
            )
            courses.append(course)
        context["widget"]["tree_courses"] = courses
        context["widget"]["selected_ids"] = selected_ids
        context["widget"]["total_lessons"] = total
        context["widget"]["selected_count"] = len(selected_ids)
        return context


class CircleTaskForm(PanelMixin, forms.ModelForm):
    lessons = _LessonPickerField(
        queryset=Lesson.objects.select_related(
            "chapter__course__product"
        ).order_by(
            "chapter__course_id", "chapter__order", "order", "id"
        ),
        widget=LessonTreeWidget(),
        required=False,
        label="Уроки",
        help_text="Разверните курс → главу и отметьте нужные уроки. "
                  "Кнопка «Выбрать все» отмечает всю главу или весь курс.",
    )
    songs = forms.ModelMultipleChoiceField(
        queryset=LandingSong.objects.all().order_by("order", "name"),
        widget=forms.CheckboxSelectMultiple,
        required=False,
        label="Мелодии",
        help_text="Отметьте любые мелодии из общего каталога — "
                  "они появятся под кругом на странице задания с кнопкой «Играть». "
                  "Можно добавить сколько угодно.",
    )
    landings = forms.ModelMultipleChoiceField(
        queryset=Landing.objects.order_by("-is_home", "title"),
        widget=forms.CheckboxSelectMultiple,
        required=False,
        label="Лендинги / главная",
        help_text="Отметьте страницы, на которых этот круг будет показан "
                  "(главная и/или обычные лендинги). "
                  "Один лендинг = один круг: при выборе круга у лендинга он подменит предыдущий.",
    )

    class Meta:
        model = CircleTask
        fields = [
            "title", "lessons", "landings", "description",
            # media задания (можно без круга)
            "hw_video_url", "hw_video_file", "hw_audio_file", "hw_image", "show_circle",
            # круг
            "syllables_json",
            "center_image",
            "accent_color", "font_size",
            "show_main_syllables", "play_sounds", "tempo_bpm",
            "songs",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Префилл: показываем в поле landings текущие привязки (через Landing.circle FK)
        if self.instance and self.instance.pk:
            self.fields["landings"].initial = self.instance.landings.all()

    def clean(self):
        cleaned = super().clean()
        # Круг должен быть где-то привязан — либо к урокам, либо к лендингам
        lessons = cleaned.get("lessons")
        landings = cleaned.get("landings")
        show_circle = cleaned.get("show_circle", True)
        if show_circle and not (lessons or landings):
            raise forms.ValidationError(
                "Укажите хотя бы одну привязку: уроки или лендинги — "
                "иначе круг нигде не будет отображаться."
            )
        return cleaned

    def save(self, commit=True):
        instance = super().save(commit=commit)
        # Синхронизируем Landing.circle FK: убираем себя с прежних лендингов, ставим на новые
        selected = self.cleaned_data.get("landings")
        if selected is not None:
            selected_ids = {l.id for l in selected}
            # Снимаем с тех, где раньше стоял, но сейчас не выбран
            Landing.objects.filter(circle=instance).exclude(id__in=selected_ids).update(circle=None)
            # Ставим на выбранные
            Landing.objects.filter(id__in=selected_ids).update(circle=instance)
        return instance


# ---------- Контент ----------

class FAQForm(PanelMixin, forms.ModelForm):
    class Meta:
        model = FAQ
        fields = ["question", "answer", "order", "is_visible"]


class TestimonialForm(PanelMixin, forms.ModelForm):
    class Meta:
        model = Testimonial
        fields = ["author_name", "author_photo", "text", "order", "is_visible"]


class FounderForm(PanelMixin, forms.ModelForm):
    class Meta:
        model = Founder
        fields = ["name", "role", "photo", "bio", "order"]


# ---------- Пользователь (карточка ученика) ----------

class AdminUserForm(PanelMixin, forms.ModelForm):
    class Meta:
        model = User
        fields = [
            "username", "first_name", "last_name", "patronymic", "email",
            "phone", "bio", "avatar", "golden_circles",
            "is_active", "is_student", "is_staff",
        ]


# ---------- Лендинг ----------

class LandingForm(PanelMixin, forms.ModelForm):
    class Meta:
        model = Landing
        fields = [
            "title", "slug",
            "hero_title", "hero_subtitle", "hero_cta_text",
            "hero_video_url", "hero_video_file",
            "circle", "product",
            "is_home", "is_published",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Помогаем браузеру предложить только видеофайлы в диалоге выбора.
        self.fields["hero_video_file"].widget.attrs["accept"] = "video/*"


class LandingBlockForm(PanelMixin, forms.ModelForm):
    class Meta:
        model = LandingBlock
        fields = [
            "kind", "title", "subtitle", "body",
            "image", "media_url", "media_file",
            "button_text", "button_url",
            "anchor", "dark_theme",
            "order", "is_visible",
        ]

    # Какие из опциональных полей блок реально использует в рендере.
    # Поля, которых нет в наборе, скрываются из формы — чтобы админ не
    # заполнял их впустую (текстовый блок не отрисует картинку и кнопку и т.п.).
    KIND_OPTIONAL_FIELDS = {
        "hero":         {"body", "image", "media_url", "media_file", "button_text", "button_url"},
        "text":         {"body"},
        "image":        {"body", "image"},
        "video":        {"body", "media_url", "media_file"},
        "audio":        {"body", "media_url", "media_file"},
        "features":     {"body", "image", "media_url", "media_file", "button_text", "button_url"},  # карточки задаются через items
        "bullets":      {"body", "image", "media_url", "media_file", "button_text", "button_url"},  # пункты задаются через items
        "courses":      set(),              # каталог показывает только title/subtitle + карточки
        "testimonials": set(),
        "faq":          set(),
        "founders":     set(),
        "author":       {"body", "image"},
        "cta":          {"body", "button_text", "button_url"},
        "pricing":      {"body", "button_text", "button_url"},
        "circle":       {"body"},
    }
    _OPTIONAL_FIELD_NAMES = {"body", "image", "media_url", "media_file",
                             "button_text", "button_url"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Подсказки по-разному для разных типов блоков
        kind = None
        if self.instance and self.instance.pk:
            kind = self.instance.kind
        elif "kind" in self.initial:
            kind = self.initial["kind"]
        # Скрываем из формы поля, которые данный тип блока не рендерит.
        # Если у блока уже есть значение в «лишнем» поле — оставляем поле
        # видимым, чтобы админ мог это значение осмысленно снять.
        allowed = self.KIND_OPTIONAL_FIELDS.get(kind)
        if allowed is not None:
            for name in self._OPTIONAL_FIELD_NAMES - allowed:
                if name not in self.fields:
                    continue
                existing = getattr(self.instance, name, None) if self.instance else None
                if existing:
                    continue
                self.fields.pop(name, None)
        # Для видео/аудио блока фильтруем диалог выбора файла по нужному MIME
        # и подкручиваем метки, чтобы админ не путал одно с другим.
        if kind == "video":
            self.fields["media_file"].widget.attrs["accept"] = "video/*"
            self.fields["media_file"].label = "Видео-файл"
            self.fields["media_file"].help_text = (
                f"Только видео. Аудио сюда грузить нельзя — если нужен аудио-блок, создайте его отдельно. {VIDEO_HELP}"
            )
            self.fields["media_url"].label = "Видео по ссылке (Rutube / YouTube)"
            self.fields["media_url"].help_text = "Если файл не загружен — берётся ссылка."
        elif kind == "audio":
            self.fields["media_file"].widget.attrs["accept"] = "audio/*"
            self.fields["media_file"].label = "Аудио-файл"
            self.fields["media_file"].help_text = f"Только аудио. Видео сюда грузить нельзя. {AUDIO_HELP}"
            self.fields["media_url"].label = "Аудио по ссылке"
            self.fields["media_url"].help_text = "Прямая ссылка на аудио, если файл не загружен."
        if kind == "hero":
            self.fields["title"].label = "Заголовок (H1)"
            self.fields["title"].help_text = "Крупный текст сверху. Пусто — покажется дефолт «В МУЗЫКУ — ЛЕГКО И ПРОСТО»."
            self.fields["subtitle"].label = "Подзаголовок"
            self.fields["subtitle"].help_text = "Строка под заголовком. Пусто — «Запатентованный метод…»."
            self.fields["body"].label = "Описание под подзаголовком (опционально)"
            self.fields["body"].help_text = "Показывается небольшим текстом между подзаголовком и картинкой/кнопкой."
            self.fields["image"].label = "Картинка в HERO (под текстом, над кнопкой)"
            self.fields["image"].help_text = "Загрузите обложку курса или иллюстрацию. Если пусто и у лендинга привязан продукт с обложкой — покажется обложка продукта."
            self.fields["media_url"].label = "Видео под HERO — ссылка (Rutube / YouTube)"
            self.fields["media_url"].help_text = "Отдельная секция с видео, показывается сразу под HERO."
            self.fields["media_file"].label = "Видео под HERO — файл"
            self.fields["media_file"].help_text = "MP4/WebM. Если указан — используется вместо ссылки."
            self.fields["media_file"].widget.attrs["accept"] = "video/*"
            self.fields["button_text"].label = "Текст кнопки CTA"
            self.fields["button_text"].help_text = "Например: «Купить курс». Пусто — «Купить курс» или «Начать учиться»."
            self.fields["button_url"].help_text = "Куда ведёт кнопка. Пусто — на checkout привязанного продукта."
            self.fields["dark_theme"].label = "Тёмная секция"
            self.fields["dark_theme"].help_text = "Включено — фон HERO чёрный (по-умолчанию). Выключено — светлый фон."
        if kind == "author":
            self.fields["title"].label = "Имя автора"
            self.fields["title"].help_text = "Например: «Белецкий Сергей Владимирович»"
            self.fields["subtitle"].label = "Роль / регалии"
            self.fields["subtitle"].help_text = "Одна строка. Например: «Заслуженный работник культуры РФ»"
            self.fields["body"].label = "Биография"
            self.fields["body"].help_text = "Свободный текст или список достижений. Пусто — используется дефолт."
            self.fields["image"].label = "Фото автора"
            self.fields["image"].help_text = "Загрузите портрет — иначе фото не показывается, карточка сжимается по ширине."

    def clean_media_file(self):
        """Не даём загрузить аудио в видео-блок и наоборот — иначе они
        рендерятся не в том проигрывателе (аудио оказывается внутри <video>)."""
        f = self.cleaned_data.get("media_file")
        if not f:
            return f
        kind = self.cleaned_data.get("kind") or (self.instance.kind if self.instance else "")
        # UploadedFile → content_type; для существующих FieldFile его нет —
        # тогда пропускаем (файл уже прошёл проверку при первой загрузке).
        ctype = (getattr(f, "content_type", "") or "").lower()
        if not ctype:
            return f
        if kind == "video" and not ctype.startswith("video/"):
            raise forms.ValidationError(
                f"В видео-блок можно загружать только видео (mp4/webm). Вы загрузили: {ctype or 'файл неизвестного типа'}."
            )
        if kind == "audio" and not ctype.startswith("audio/"):
            raise forms.ValidationError(
                f"В аудио-блок можно загружать только аудио (mp3/m4a/ogg). Вы загрузили: {ctype or 'файл неизвестного типа'}."
            )
        return f


class LandingBlockItemForm(PanelMixin, forms.ModelForm):
    class Meta:
        model = LandingBlockItem
        fields = ["title", "subtitle", "text", "icon", "image", "link_url", "order"]

    # Какие поля item реально осмысленны для данного типа блока.
    # None = показываем все поля (fallback).
    KIND_ITEM_FIELDS = {
        "features":     {"title", "subtitle", "text", "icon", "image", "link_url", "order"},
        "bullets":      {"title", "subtitle", "text", "icon", "image", "link_url", "order"},
        "testimonials": {"title", "subtitle", "text", "image", "order"},
        "faq":          {"title", "text", "order"},
        "founders":     {"title", "subtitle", "text", "image", "order"},
        "cta":          {"title", "link_url", "order"},
    }

    # Кастомные подписи полей в зависимости от типа блока.
    KIND_ITEM_LABELS = {
        "testimonials": {
            "title":    ("Имя автора", "Например: «Иванов Иван» или «И. Иванов»."),
            "subtitle": ("Роль / регалии", "Например: «Профессор МГУ»."),
            "text":     ("Текст отзыва", ""),
            "image":    ("Фото автора", "Загрузите портрет — иначе покажутся первые буквы имени."),
        },
        "faq": {
            "title": ("Вопрос", ""),
            "text":  ("Ответ", "Поддерживается перенос строк."),
        },
        "founders": {
            "title":    ("ФИО", ""),
            "subtitle": ("Роль", "Например: «Со-основатель», «CTO»."),
            "text":     ("Био", "Опционально — короткая биография."),
            "image":    ("Фото", ""),
        },
        "cta": {
            "title":    ("Текст второй кнопки", "Например: «Подробнее о курсе». Пусто — вторая кнопка не появится."),
            "link_url": ("Ссылка второй кнопки", "Куда ведёт вторая кнопка. Пусто — второй кнопки не будет."),
        },
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Определяем kind родительского блока
        instance = kwargs.get("instance")
        kind = None
        if instance and instance.pk and instance.block_id:
            kind = instance.block.kind
        else:
            # для новых элементов kind прокидывается через initial
            kind = self.initial.get("_block_kind")
        allowed = self.KIND_ITEM_FIELDS.get(kind)
        if allowed is not None:
            for name in list(self.fields.keys()):
                if name in allowed:
                    continue
                # Не скрываем поле, если у элемента уже есть значение
                existing = getattr(instance, name, None) if instance else None
                if existing:
                    continue
                self.fields.pop(name, None)
        labels = self.KIND_ITEM_LABELS.get(kind, {})
        for name, (label, help_text) in labels.items():
            if name in self.fields:
                self.fields[name].label = label
                if help_text:
                    self.fields[name].help_text = help_text


class LandingSongForm(PanelMixin, forms.ModelForm):
    class Meta:
        model = LandingSong
        fields = ["name", "slug", "melody", "tempo", "order", "is_active"]


class SyllableForm(PanelMixin, forms.ModelForm):
    class Meta:
        model = Syllable
        fields = ["name", "order", "audio"]


# ---------- Сайт ----------

class SiteSettingsForm(PanelMixin, forms.ModelForm):
    class Meta:
        model = SiteSettings
        fields = ["phone", "email", "ip_name", "inn", "ogrnip",
                  "legal_address", "age_rating",
                  "rkn_notification_number", "privacy_version"]


class HonorBoardForm(PanelMixin, forms.ModelForm):
    class Meta:
        model = HonorBoardEntry
        fields = ["user", "rank", "score", "note"]


class CircleSyllableForm(PanelMixin, forms.ModelForm):
    clear_color = forms.BooleanField(
        required=False, label="Сбросить цвет (использовать стандартный)",
        help_text="Если включено — при сохранении цвет удалится, сектор снова будет в стандартной шахматке.",
    )
    fade_beats = forms.FloatField(
        required=False, min_value=0, label="Затухание (в долях)",
        help_text="Сколько долей темпа звук плавно угасает до тишины. "
                  "Пусто или 0 — без затухания. 0.5 = восьмая, 1 = четверть, 2 = половинная.",
        widget=forms.NumberInput(attrs={"step": "0.25", "min": "0", "placeholder": "0"}),
    )

    class Meta:
        model = CircleSyllable
        fields = ["syllable", "color", "clear_color", "audio",
                  "fade_beats", "enabled", "order"]
        widgets = {
            "color": forms.TextInput(attrs={"type": "color"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Если у записи цвет не задан — покажем стандартный, чтобы picker не был чёрным.
        # Пользователь просто выбирает и сохраняет — цвет применится.
        if not self.initial.get("color"):
            self.initial["color"] = self.instance.color or "#5B5B5B"

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("clear_color"):
            cleaned["color"] = ""
        if cleaned.get("fade_beats") is None:
            cleaned["fade_beats"] = 0
        return cleaned


class CircleRingForm(PanelMixin, forms.ModelForm):
    class Meta:
        model = CircleRing
        fields = ["title", "position", "distance", "syllables_text",
                  "color", "opacity", "is_active", "show_ticks", "order"]
        widgets = {
            "color": forms.TextInput(attrs={"type": "color"}),
        }


class CircleRingSoundForm(PanelMixin, forms.ModelForm):
    clear_color = forms.BooleanField(
        required=False, label="Сбросить цвет (использовать общий цвет кольца)",
        help_text="Если включено — при сохранении цвет удалится, сектор снова окрасится общим цветом кольца.",
    )
    fade_beats = forms.FloatField(
        required=False, min_value=0, label="Затухание (в долях)",
        help_text="Сколько долей темпа звук плавно угасает до тишины. "
                  "Пусто или 0 — без затухания. 0.5 = восьмая, 1 = четверть, 2 = половинная.",
        widget=forms.NumberInput(attrs={"step": "0.25", "min": "0", "placeholder": "0"}),
    )

    class Meta:
        model = CircleRingSound
        fields = ["syllable", "color", "clear_color", "audio", "fade_beats"]
        widgets = {
            "color": forms.TextInput(attrs={"type": "color"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Показываем текущий цвет либо дефолт, чтобы picker не рендерился как #000000
        if not self.initial.get("color"):
            self.initial["color"] = self.instance.color or "#838383"

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("clear_color"):
            cleaned["color"] = ""
        if cleaned.get("fade_beats") is None:
            cleaned["fade_beats"] = 0
        return cleaned
