import json
import logging

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.views import LoginView, LogoutView
from django.core.paginator import Paginator
from django.db.models import Prefetch, Q
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

logger = logging.getLogger(__name__)

from .forms import (
    PasswordResetRequestForm,
    ProfileForm,
    SetNewPasswordForm,
    SignupForm,
    StyledLoginForm,
)
from .models import (
    Chapter,
    CircleSubmission,
    CircleTask,
    Course,
    EmailToken,
    Enrollment,
    FAQ,
    Founder,
    HonorBoardEntry,
    Landing,
    Lesson,
    LessonProgress,
    Order,
    Product,
    SiteSettings,
    Testimonial,
    User,
    UserConsent,
)


def _client_ip(request) -> str | None:
    """Возвращает IP клиента с учётом прокси (nginx X-Forwarded-For)."""
    xff = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if xff:
        return xff.split(",")[0].strip() or None
    return request.META.get("REMOTE_ADDR") or None


def record_consent(request, kind: str, *, context: str = "") -> UserConsent:
    """Фиксирует факт согласия пользователя (152-ФЗ ст. 9 ч. 4).
    Дедуплицирует по (user, kind, version) — второй раз не пишет.
    """
    version = SiteSettings.load().privacy_version or "1.0"
    user = request.user if request.user.is_authenticated else None
    if user:
        existing = UserConsent.objects.filter(user=user, kind=kind, document_version=version).first()
        if existing:
            return existing
    if not request.session.session_key:
        request.session.save()
    return UserConsent.objects.create(
        user=user,
        session_key=request.session.session_key or "",
        kind=kind,
        document_version=version,
        ip_address=_client_ip(request),
        user_agent=(request.META.get("HTTP_USER_AGENT") or "")[:400],
        context=context[:120],
    )


# ------- Cookie-баннер / согласия -------

@require_POST
def cookie_consent(request):
    """Фиксирует согласие с cookies (152-ФЗ, разъяснения РКН 2023)."""
    record_consent(request, "cookie", context="cookie_banner")
    return HttpResponse(status=204)


# ------- Public -------

def landing(request, slug=None):
    from django.templatetags.static import static
    from .models import LandingSong
    landing_obj = None
    if slug:
        landing_obj = get_object_or_404(Landing, slug=slug, is_published=True)
    else:
        landing_obj = Landing.objects.filter(is_home=True, is_published=True).first()

    products = Product.objects.filter(is_active=True)[:6]
    founders = Founder.objects.all()[:8]
    testimonials = Testimonial.objects.filter(is_visible=True)[:6]
    faqs = FAQ.objects.filter(is_visible=True)
    honors = HonorBoardEntry.objects.select_related("user")[:5]
    songs = LandingSong.objects.filter(is_active=True)
    # Автор для блока «Автор курса»: первый курс с загруженным фото,
    # либо первый курс с автором и био — даём редактору видеть свои данные.
    featured_author = (
        Course.objects.exclude(author_photo="").first()
        or Course.objects.exclude(author_name="").first()
    )

    # Видимые блоки конструктора (если есть) — определяют, показывать ли статичный fallback
    visible_blocks = []
    if landing_obj:
        visible_blocks = list(landing_obj.blocks.filter(is_visible=True))
    # Если пользователь уже добавил отдельный блок «Круг ММБ», не дублируем круг
    # из настроек лендинга (landing.circle).
    has_circle_block = any(b.kind == "circle" for b in visible_blocks)
    # Круг на лендинге берётся из настройки Landing.circle (единая настройка для всех лендингов).
    # Если её нет — падение на жёсткий дефолт (12 слогов + synth WAV из static).
    CANON_SYLLABLES = ["ТУ", "РЭ", "МО", "МИ", "ФА", "ЗУ",
                       "СО", "ЛО", "ЛЯ", "ЦУ", "СИ", "ДО"]
    landing_circle = landing_obj.circle if landing_obj else None
    if landing_circle:
        syllables_list = landing_circle.syllables
        sounds_by_syl = {s.syllable: (s.audio.url if s.audio else None)
                         for s in landing_circle.sounds.all()}
    else:
        syllables_list = CANON_SYLLABLES
        sounds_by_syl = {}
    syl_data = []
    for name in syllables_list:
        audio_url = sounds_by_syl.get(name)
        if not audio_url and name in CANON_SYLLABLES:
            # Fallback — ищем synth-WAV по каноническому индексу слога
            canon_idx = CANON_SYLLABLES.index(name)
            audio_url = static(f"audio/syllables/{canon_idx:02d}_{name}.wav")
        syl_data.append({"name": name, "audio_url": audio_url})

    return render(
        request,
        "landing.html",
        {
            "landing": landing_obj,
            "products": products,
            "founders": founders,
            "testimonials": testimonials,
            "faqs": faqs,
            "honors": honors,
            "songs": songs,
            "syllables_data": syl_data,
            "featured_author": featured_author,
            "landing_circle": landing_circle,
            "visible_blocks": visible_blocks,
            "has_visible_blocks": bool(visible_blocks),
            "has_circle_block": has_circle_block,
        },
    )


def all_courses(request):
    products = Product.objects.filter(is_active=True, course__isnull=False).select_related("course")
    faqs = FAQ.objects.filter(is_visible=True)
    founders = Founder.objects.all()[:4]
    owned_course_ids = set()
    if request.user.is_authenticated:
        owned_course_ids = set(
            Enrollment.objects.filter(user=request.user).values_list("course_id", flat=True)
        )
    # Карта product_id → URL первого опубликованного промо-лендинга (для кнопки «Купить»)
    promo_urls = {}
    for lp in Landing.objects.filter(is_published=True, product__isnull=False):
        promo_urls.setdefault(lp.product_id, lp.get_absolute_url())
    template = "all_courses_profile.html" if request.user.is_authenticated else "all_courses.html"
    return render(request, template, {
        "products": products,
        "faqs": faqs,
        "founders": founders,
        "owned_course_ids": owned_course_ids,
        "promo_urls": promo_urls,
    })


def product_detail(request, slug):
    product = get_object_or_404(Product, slug=slug, is_active=True)
    is_owned = False
    if request.user.is_authenticated and hasattr(product, "course"):
        is_owned = Enrollment.objects.filter(user=request.user, course=product.course).exists()
    # Первая опубликованная промо-страница продукта (если есть)
    promo_landing = product.landings.filter(is_published=True).first()
    return render(request, "product_detail.html", {
        "product": product,
        "is_owned": is_owned,
        "promo_landing": promo_landing,
    })


# ------- Auth -------

class StyledLoginView(LoginView):
    template_name = "login.html"
    authentication_form = StyledLoginForm
    redirect_authenticated_user = True

    def get_context_data(self, **kwargs):
        # Django LoginView кладёт в контекст переменную `site` (current_site
        # из django.contrib.sites) и перебивает наши настройки. Возвращаем свою.
        from .models import SiteSettings
        ctx = super().get_context_data(**kwargs)
        ctx["site"] = SiteSettings.load()
        return ctx


class StyledAdminLoginView(LoginView):
    """Логин админа: тот же логин-флоу, но редирект в /admin/ если staff."""
    template_name = "login_admin.html"
    authentication_form = StyledLoginForm

    def get_context_data(self, **kwargs):
        from .models import SiteSettings
        ctx = super().get_context_data(**kwargs)
        ctx["site"] = SiteSettings.load()
        return ctx

    def get_success_url(self):
        if self.request.user.is_staff:
            return "/admin/"
        return super().get_success_url()


class StyledLogoutView(LogoutView):
    next_page = reverse_lazy("landing")


# ------- E-mail verification & password reset (собственный flow) -------

def _send_mail(subject: str, template_txt: str, template_html: str | None,
               to_email: str, context: dict):
    """Обёртка над send_mail: рендерит текстовый и HTML-варианты."""
    from django.core.mail import EmailMultiAlternatives
    from django.template.loader import render_to_string
    txt_body = render_to_string(template_txt, context)
    msg = EmailMultiAlternatives(
        subject=subject,
        body=txt_body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[to_email],
    )
    if template_html:
        html_body = render_to_string(template_html, context)
        msg.attach_alternative(html_body, "text/html")
    msg.send(fail_silently=False)


def _send_verify_email(request, user, raw_token: str):
    site = SiteSettings.load()
    link = request.build_absolute_uri(
        reverse("verify_email", args=[raw_token])
    )
    _send_mail(
        subject="Подтверждение e-mail — Матрицы Музыки Белецкого",
        template_txt="emails/verify_email.txt",
        template_html="emails/verify_email.html",
        to_email=user.email,
        context={"user": user, "link": link, "site": site},
    )


def _send_password_reset_email(request, user, raw_token: str):
    site = SiteSettings.load()
    link = request.build_absolute_uri(
        reverse("password_reset_confirm_token", args=[raw_token])
    )
    _send_mail(
        subject="Сброс пароля — Матрицы Музыки Белецкого",
        template_txt="emails/password_reset.txt",
        template_html="emails/password_reset.html",
        to_email=user.email,
        context={"user": user, "link": link, "site": site},
    )


def signup(request):
    """Регистрация с подтверждением e-mail."""
    if request.user.is_authenticated:
        return redirect("my_courses")

    if request.method == "POST":
        form = SignupForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data["email"]
            # Если уже был непдтверждённый юзер с этим e-mail — переиспользуем.
            user = User.objects.filter(email__iexact=email, is_email_verified=False).first()
            if user is None:
                # username = e-mail (уникален в БД).
                username = email
                base = username
                i = 0
                while User.objects.filter(username=username).exists():
                    i += 1
                    username = f"{base}.{i}"
                user = User(
                    username=username,
                    email=email,
                    first_name=form.cleaned_data["first_name"],
                    last_name=form.cleaned_data["last_name"],
                    is_email_verified=False,
                )
            else:
                user.first_name = form.cleaned_data["first_name"]
                user.last_name = form.cleaned_data["last_name"]
            user.set_password(form.cleaned_data["password1"])
            user.save()

            # Фиксируем согласия (152-ФЗ / оферта).
            record_consent(request, "privacy", context="signup")
            record_consent(request, "offer", context="signup")

            _, raw = EmailToken.issue(user, EmailToken.KIND_EMAIL_VERIFY,
                                      ttl_hours=24, ip=_client_ip(request))
            try:
                _send_verify_email(request, user, raw)
            except Exception as e:
                logger.exception("Не удалось отправить письмо подтверждения: %s", e)
                messages.error(request, "Не удалось отправить письмо. Попробуйте позже.")
                return redirect("signup")

            request.session["pending_verify_email"] = user.email
            return redirect("verify_email_sent")
    else:
        form = SignupForm()

    return render(request, "signup.html", {"form": form})


def verify_email_sent(request):
    email = request.session.get("pending_verify_email", "")
    return render(request, "verify_email_sent.html", {"email": email})


def verify_email(request, token):
    """Подтверждение e-mail по одноразовому токену."""
    from django.contrib.auth import login
    from django.utils import timezone

    obj = EmailToken.consume(token, EmailToken.KIND_EMAIL_VERIFY)
    if not obj:
        return render(request, "verify_email_failed.html", status=400)

    user = obj.user
    if not user.is_email_verified:
        user.is_email_verified = True
        user.email_verified_at = timezone.now()
        user.save(update_fields=["is_email_verified", "email_verified_at"])
    obj.mark_used()

    # Авто-логин после подтверждения.
    user.backend = "django.contrib.auth.backends.ModelBackend"
    login(request, user)
    messages.success(request, "E-mail подтверждён. Добро пожаловать!")
    return redirect("my_courses")


@require_POST
def resend_verification(request):
    """Повторная отправка письма подтверждения. Rate-limit: 1 в 60 сек."""
    import time
    email = (request.POST.get("email") or request.session.get("pending_verify_email") or "").strip().lower()
    if not email:
        messages.error(request, "Не указан e-mail")
        return redirect("login")

    now = time.time()
    last = request.session.get("resend_verify_ts", 0)
    if now - last < 60:
        messages.error(request, "Подождите минуту перед повторной отправкой.")
        return redirect("verify_email_sent")

    user = User.objects.filter(email__iexact=email).order_by("-id").first()
    if user and not user.is_email_verified:
        _, raw = EmailToken.issue(user, EmailToken.KIND_EMAIL_VERIFY,
                                  ttl_hours=24, ip=_client_ip(request))
        try:
            _send_verify_email(request, user, raw)
        except Exception as e:
            logger.exception("Не удалось повторно отправить письмо: %s", e)

    request.session["resend_verify_ts"] = now
    request.session["pending_verify_email"] = email
    messages.success(request, "Если аккаунт существует, письмо отправлено ещё раз.")
    return redirect("verify_email_sent")


def password_reset_request(request):
    """Форма «Забыли пароль» — принимает e-mail, шлёт письмо с токеном."""
    if request.method == "POST":
        form = PasswordResetRequestForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data["email"]
            user = User.objects.filter(email__iexact=email).order_by("-is_email_verified", "-id").first()
            if user:
                _, raw = EmailToken.issue(user, EmailToken.KIND_PASSWORD_RESET,
                                          ttl_hours=1, ip=_client_ip(request))
                try:
                    _send_password_reset_email(request, user, raw)
                except Exception as e:
                    logger.exception("Не удалось отправить письмо сброса пароля: %s", e)
            return redirect("password_reset_sent")
    else:
        form = PasswordResetRequestForm()
    return render(request, "password_reset_request.html", {"form": form})


def password_reset_sent(request):
    return render(request, "password_reset_sent.html")


def password_reset_confirm_token(request, token):
    """Форма ввода нового пароля по одноразовой ссылке."""
    from django.contrib.auth import login

    obj = EmailToken.consume(token, EmailToken.KIND_PASSWORD_RESET)
    if not obj:
        return render(request, "password_reset_invalid.html", status=400)

    user = obj.user
    if request.method == "POST":
        form = SetNewPasswordForm(user, request.POST)
        if form.is_valid():
            form.save()
            obj.mark_used()
            # Если e-mail ещё не подтверждён — подтверждаем: пользователь получил письмо.
            if not user.is_email_verified:
                from django.utils import timezone
                user.is_email_verified = True
                user.email_verified_at = timezone.now()
                user.save(update_fields=["is_email_verified", "email_verified_at"])
            user.backend = "django.contrib.auth.backends.ModelBackend"
            login(request, user)
            messages.success(request, "Пароль изменён. Вы вошли в аккаунт.")
            return redirect("my_courses")
    else:
        form = SetNewPasswordForm(user)
    return render(request, "password_reset_confirm.html", {"form": form})


@login_required
@require_POST
def profile_request_password_change(request):
    """Отправляет пользователю письмо со ссылкой для смены пароля."""
    user = request.user
    if not user.email:
        messages.error(request, "У аккаунта не указан e-mail — задайте его в профиле.")
        return redirect("profile")
    _, raw = EmailToken.issue(user, EmailToken.KIND_PASSWORD_RESET,
                              ttl_hours=1, ip=_client_ip(request))
    try:
        _send_password_reset_email(request, user, raw)
        messages.success(request, f"Ссылка для смены пароля отправлена на {user.email}.")
    except Exception as e:
        logger.exception("Не удалось отправить письмо смены пароля: %s", e)
        messages.error(request, "Не удалось отправить письмо. Попробуйте позже.")
    return redirect("profile")


# ------- Private (кабинет ученика) -------

@login_required
def my_courses(request):
    enrollments = list(
        Enrollment.objects.filter(user=request.user)
        .select_related("course__product")
    )
    # Ссылка на карточке ведёт сразу в первый урок первой главы.
    for e in enrollments:
        first_chapter = e.course.chapters.order_by("order", "id").first()
        e.first_lesson = (
            first_chapter.lessons.order_by("order", "id").first()
            if first_chapter else None
        )
    # «продолжить просмотр» — последний урок с прогрессом
    last_progress = (
        LessonProgress.objects.filter(user=request.user)
        .select_related("lesson__chapter__course__product")
        .order_by("-updated_at")
        .first()
    )
    lessons_left = 0
    if last_progress:
        course = last_progress.lesson.chapter.course
        total = course.lessons_count
        done = LessonProgress.objects.filter(
            user=request.user, lesson__chapter__course=course, is_completed=True
        ).count()
        lessons_left = max(total - done, 0)
    return render(request, "my_courses.html", {
        "enrollments": enrollments,
        "last_progress": last_progress,
        "lessons_left": lessons_left,
    })


@login_required
def shop(request):
    """Магазин (по Figma это пункт «Магазин» в шапке кабинета)."""
    owned_course_ids = set()
    if request.user.is_authenticated:
        owned_course_ids = set(
            Enrollment.objects.filter(user=request.user).values_list("course_id", flat=True)
        )
    products = Product.objects.filter(is_active=True, course__isnull=False).select_related("course")
    promo_urls = {}
    for lp in Landing.objects.filter(is_published=True, product__isnull=False):
        promo_urls.setdefault(lp.product_id, lp.get_absolute_url())
    return render(request, "shop.html", {
        "products": products,
        "owned_course_ids": owned_course_ids,
        "promo_urls": promo_urls,
    })


@login_required
def course_detail(request, course_id):
    course = get_object_or_404(Course.objects.select_related("product"), pk=course_id)
    if not Enrollment.objects.filter(user=request.user, course=course).exists() and not request.user.is_staff:
        raise Http404("Нет доступа")
    chapters = course.chapters.prefetch_related(
        Prefetch("lessons", queryset=Lesson.objects.order_by("order"))
    )
    done_ids = set(
        LessonProgress.objects.filter(
            user=request.user, lesson__chapter__course=course, is_completed=True
        ).values_list("lesson_id", flat=True)
    )
    total = course.lessons_count
    done = len(done_ids)
    percent = int(done * 100 / total) if total else 0
    return render(request, "course_detail.html", {
        "course": course, "chapters": chapters,
        "done_ids": done_ids, "percent": percent,
    })


@login_required
def lesson_detail(request, lesson_id):
    lesson = get_object_or_404(
        Lesson.objects.select_related("chapter__course__product"), pk=lesson_id
    )
    course = lesson.chapter.course
    if not Enrollment.objects.filter(user=request.user, course=course).exists() and not request.user.is_staff:
        raise Http404("Нет доступа")
    progress, _ = LessonProgress.objects.get_or_create(user=request.user, lesson=lesson)
    chapters = course.chapters.prefetch_related("lessons")
    done_ids = set(
        LessonProgress.objects.filter(
            user=request.user, lesson__chapter__course=course, is_completed=True
        ).values_list("lesson_id", flat=True)
    )
    total = course.lessons_count
    percent = int(len(done_ids) * 100 / total) if total else 0
    from .models import LessonComment
    comments = (
        LessonComment.objects
        .filter(lesson=lesson)
        .select_related("user")
        .order_by("-created_at")[:50]
    )
    circle_tasks = lesson.circle_tasks.all()
    assets = lesson.assets.all()
    return render(request, "lesson.html", {
        "lesson": lesson, "course": course,
        "chapters": chapters, "done_ids": done_ids,
        "percent": percent, "progress": progress,
        "comments": comments,
        "circle_tasks": circle_tasks,
        "assets": assets,
    })


@login_required
@require_POST
def add_lesson_comment(request, lesson_id):
    lesson = get_object_or_404(Lesson, pk=lesson_id)
    course = lesson.chapter.course
    if not Enrollment.objects.filter(user=request.user, course=course).exists() and not request.user.is_staff:
        raise Http404
    from .models import LessonComment
    text = (request.POST.get("text") or "").strip()
    if text:
        LessonComment.objects.create(lesson=lesson, user=request.user, text=text[:2000])
        messages.success(request, "Комментарий опубликован")
    else:
        messages.error(request, "Сообщение пустое")
    return redirect("lesson_detail", lesson_id=lesson.id)


@login_required
@require_POST
def leave_course(request, course_id):
    course = get_object_or_404(Course, pk=course_id)
    n, _ = Enrollment.objects.filter(user=request.user, course=course).delete()
    if n:
        messages.success(request, f"Вы вышли из курса «{course.title}»")
    return redirect("my_courses")


@login_required
@require_POST
def mark_lesson_done(request, lesson_id):
    """Toggle completion: пройден ↔ не пройден.
    За переход в «пройден» начисляем 1 Золотой круг, за откат — списываем обратно."""
    lesson = get_object_or_404(Lesson, pk=lesson_id)
    course = lesson.chapter.course
    if not Enrollment.objects.filter(user=request.user, course=course).exists():
        return JsonResponse({"ok": False}, status=403)
    progress, _ = LessonProgress.objects.get_or_create(user=request.user, lesson=lesson)
    if progress.is_completed:
        progress.is_completed = False
        progress.save()
        # снимаем ранее начисленный круг (не даём уйти в минус)
        if request.user.golden_circles > 0:
            request.user.golden_circles -= 1
            request.user.save(update_fields=["golden_circles"])
    else:
        progress.is_completed = True
        progress.save()
        request.user.golden_circles += 1
        request.user.save(update_fields=["golden_circles"])
    return redirect("lesson_detail", lesson_id=lesson.pk)


# ------- Круг ММБ -------

@login_required
def homework_circle(request, task_id):
    task = get_object_or_404(
        CircleTask.objects.prefetch_related("lessons", "rings", "sounds", "comments__user"),
        pk=task_id,
    )
    # Первый привязанный урок → для «Назад к уроку»
    first_lesson = task.lessons.select_related("chapter__course__product").first()
    # Статус «выполнено» для текущего пользователя
    is_done = False
    if request.user.is_authenticated:
        is_done = CircleSubmission.objects.filter(
            user=request.user, task=task, is_done=True,
        ).exists()
    comments = task.comments.select_related("user").order_by("-created_at")[:50]
    return render(request, "homework_circle.html", {
        "task": task,
        "first_lesson": first_lesson,
        "is_done": is_done,
        "comments": comments,
    })


@login_required
@require_POST
def submit_circle(request, task_id):
    """Toggle: сдано ↔ не сдано."""
    task = get_object_or_404(CircleTask, pk=task_id)
    existing = CircleSubmission.objects.filter(user=request.user, task=task, is_done=True).first()
    if existing:
        existing.is_done = False
        existing.save()
        messages.info(request, "Отметка о сдаче снята.")
    else:
        CircleSubmission.objects.create(user=request.user, task=task, is_done=True)
        messages.success(request, "Задание отправлено!")
    return redirect("homework_circle", task_id=task.id)


@login_required
@require_POST
def add_circle_comment(request, task_id):
    from .models import CircleComment
    task = get_object_or_404(CircleTask, pk=task_id)
    text = (request.POST.get("text") or "").strip()
    if text:
        CircleComment.objects.create(task=task, user=request.user, text=text)
        messages.success(request, "Комментарий опубликован.")
    return redirect("homework_circle", task_id=task.id)


# ------- Бонусы -------

@login_required
def bonus(request):
    rewards = Product.objects.filter(is_active=True, is_in_bonus_program=True, buyable_with_circles=True)[:6]
    honors = HonorBoardEntry.objects.select_related("user")[:10]
    faqs = FAQ.objects.filter(is_visible=True)
    next_level_at = max(50, (request.user.level) * 50)
    percent = min(100, int(request.user.golden_circles * 100 / next_level_at))
    return render(request, "bonus.html", {
        "rewards": rewards, "honors": honors, "faqs": faqs,
        "percent": percent, "next_level_at": next_level_at,
    })


# ------- Профиль -------

@login_required
def profile(request):
    site = SiteSettings.load()
    privacy_version = site.privacy_version or "1.0"
    has_privacy_consent = UserConsent.objects.filter(
        user=request.user, kind="privacy", document_version=privacy_version
    ).exists()

    if request.method == "POST" and "save_profile" in request.POST:
        form = ProfileForm(request.POST, request.FILES, instance=request.user)
        # Если ещё не давал согласия под текущей версией политики — требуем чекбокс
        if not has_privacy_consent and not request.POST.get("agree_privacy"):
            messages.error(request, "Отметьте согласие на обработку персональных данных")
        elif form.is_valid():
            form.save()
            if not has_privacy_consent:
                record_consent(request, "privacy", context="profile_form")
            messages.success(request, "Профиль обновлён")
            return redirect("profile")
    else:
        form = ProfileForm(instance=request.user)

    return render(request, "profile.html", {
        "form": form,
        "has_privacy_consent": has_privacy_consent,
    })


# ------- Покупка (за круги) -------

@login_required
@require_POST
def buy_with_circles(request, product_id):
    product = get_object_or_404(Product, pk=product_id, is_active=True, buyable_with_circles=True)
    if request.user.golden_circles < product.price_circles:
        messages.error(request, "Недостаточно кругов ММБ")
        return redirect("bonus")
    request.user.golden_circles -= product.price_circles
    request.user.save(update_fields=["golden_circles"])
    Order.objects.create(
        user=request.user, product=product, payment="circles",
        amount_circles=product.price_circles, status="paid",
    )
    has_course = hasattr(product, "course")
    if has_course:
        Enrollment.objects.get_or_create(user=request.user, course=product.course)
    messages.success(request, f"Покупка совершена: {product.title}")
    return redirect("my_courses" if has_course else "bonus")


# ------- Покупка за деньги -------

@login_required
def checkout(request, slug):
    product = get_object_or_404(Product, slug=slug, is_active=True)
    return render(request, "checkout.html", {"product": product})


@login_required
@require_POST
def checkout_pay(request, slug):
    """Создаёт заказ и уводит на форму оплаты T-Kassa."""
    from .payments import TBankClient, TBankError, build_receipt

    product = get_object_or_404(Product, slug=slug, is_active=True)

    # Валидация 54-ФЗ и оферты: email/phone обязательны для чека, акцепт оферты обязателен
    buyer_email = (request.POST.get("buyer_email") or "").strip()
    buyer_phone = (request.POST.get("buyer_phone") or "").strip()
    if not buyer_email or "@" not in buyer_email:
        messages.error(request, "Укажите корректный e-mail для отправки фискального чека")
        return redirect("checkout", slug=product.slug)
    if not buyer_phone:
        messages.error(request, "Укажите телефон для фискального чека")
        return redirect("checkout", slug=product.slug)
    if not request.POST.get("agree_offer"):
        messages.error(request, "Примите условия публичной оферты")
        return redirect("checkout", slug=product.slug)
    if not request.POST.get("agree_personal_data"):
        messages.error(request, "Подтвердите согласие на обработку персональных данных")
        return redirect("checkout", slug=product.slug)

    order = Order.objects.create(
        user=request.user, product=product, payment="money",
        amount_rub=product.price_rub, status="pending",
        buyer_email=buyer_email, buyer_phone=buyer_phone,
    )
    # Фиксируем факт акцепта оферты + согласия на ПД (152-ФЗ ст. 9 ч. 4)
    record_consent(request, "offer", context=f"checkout:order#{order.id}")
    record_consent(request, "privacy", context=f"checkout:order#{order.id}")

    if not settings.TBANK_TERMINAL_KEY or not settings.TBANK_PASSWORD:
        order.status = "cancelled"
        order.save(update_fields=["status"])
        messages.error(request, "Приём оплаты пока не настроен. Обратитесь к администратору.")
        return redirect("checkout", slug=product.slug)

    client = TBankClient()
    receipt = build_receipt(order, order.buyer_email, order.buyer_phone) if order.buyer_email else None
    try:
        resp = client.init(
            order_id=str(order.id),
            amount_rub=order.amount_rub,
            description=f"Оплата: {product.title}",
            notification_url=request.build_absolute_uri(reverse("tbank_notify")),
            success_url=request.build_absolute_uri(reverse("checkout_success", args=[order.id])),
            fail_url=request.build_absolute_uri(reverse("checkout_fail", args=[order.id])),
            receipt=receipt,
        )
    except TBankError as e:
        order.status = "cancelled"
        order.save(update_fields=["status"])
        logger.warning("T-Kassa Init failed for order %s: %s", order.id, e)
        messages.error(request, f"Не удалось создать платёж: {e}")
        return redirect("checkout", slug=product.slug)

    order.external_id = str(resp.get("PaymentId", ""))
    order.payment_url = resp.get("PaymentURL", "")
    order.save(update_fields=["external_id", "payment_url"])
    return redirect(order.payment_url)


@csrf_exempt
@require_POST
def tbank_notify(request):
    """Webhook от T-Kassa. Проверяем токен и обновляем статус заказа."""
    from .payments import TBankClient

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return HttpResponse("BAD REQUEST", status=400)

    client = TBankClient()
    if not client.verify_notification(payload):
        logger.warning("T-Kassa notify: bad token for OrderId=%s", payload.get("OrderId"))
        return HttpResponse("BAD TOKEN", status=400)

    order_id = payload.get("OrderId")
    status = (payload.get("Status") or "").upper()
    try:
        order = Order.objects.select_related("product", "user").get(id=order_id)
    except (Order.DoesNotExist, ValueError, TypeError):
        return HttpResponse("OK")  # молча — заказа нет, но токен корректный

    if payload.get("PaymentId") and not order.external_id:
        order.external_id = str(payload["PaymentId"])
        order.save(update_fields=["external_id"])

    if status in ("CONFIRMED", "AUTHORIZED"):
        if order.status != "paid":
            order.status = "paid"
            order.save(update_fields=["status"])
            product = order.product
            if hasattr(product, "course"):
                Enrollment.objects.get_or_create(user=order.user, course=product.course)
            if product.reward_circles:
                u = order.user
                u.golden_circles = (u.golden_circles or 0) + product.reward_circles
                u.save(update_fields=["golden_circles"])
    elif status in ("REJECTED", "REVERSED", "REFUNDED", "PARTIAL_REFUNDED", "CANCELED"):
        if order.status == "pending":
            order.status = "cancelled"
            order.save(update_fields=["status"])
    return HttpResponse("OK")


@login_required
def checkout_success(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    return render(request, "checkout_result.html", {"order": order, "ok": True})


@login_required
def checkout_fail(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    return render(request, "checkout_result.html", {"order": order, "ok": False})


# ------- Страница пользователей (для staff) -------

def _is_staff(u):
    return u.is_authenticated and u.is_staff


@user_passes_test(_is_staff, login_url="login")
def users_list(request):
    qs = User.objects.filter(is_student=True).order_by("id")
    q = (request.GET.get("q") or "").strip()
    if q:
        qs = qs.filter(
            Q(username__icontains=q) | Q(first_name__icontains=q)
            | Q(last_name__icontains=q) | Q(email__icontains=q)
            | Q(phone__icontains=q)
        )
    paginator = Paginator(qs, 20)
    page = paginator.get_page(request.GET.get("page"))
    return render(request, "users_list.html", {"page": page, "q": q})


# ------- Кастомная админ-панель (/panel/) -------

@user_passes_test(_is_staff, login_url="login_admin")
def panel_dashboard(request):
    from django.db.models import Sum, Count
    stats = {
        "users_total":     User.objects.count(),
        "students_total":  User.objects.filter(is_student=True).count(),
        "courses_total":   Course.objects.count(),
        "lessons_total":   Lesson.objects.count(),
        "circles_total":   CircleTask.objects.count(),
        "circles_minted":  User.objects.aggregate(s=Sum("golden_circles"))["s"] or 0,
    }
    return render(request, "panel/dashboard.html", {
        "active_section": "dashboard",
        "stats": stats,
    })


@user_passes_test(_is_staff, login_url="login_admin")
def panel_users(request):
    qs = User.objects.filter(is_student=True).order_by("id")
    q = (request.GET.get("q") or "").strip()
    if q:
        qs = qs.filter(
            Q(username__icontains=q) | Q(first_name__icontains=q)
            | Q(last_name__icontains=q) | Q(email__icontains=q)
            | Q(phone__icontains=q)
        )
    paginator = Paginator(qs, 20)
    page = paginator.get_page(request.GET.get("page"))
    return render(request, "panel/users.html", {
        "active_section": "users",
        "page": page,
        "q": q,
    })


@user_passes_test(_is_staff, login_url="login_admin")
def panel_circles(request):
    tasks_qs = CircleTask.objects.prefetch_related(
        "lessons__chapter__course__product",
        "landings__product",
    ).order_by("id")
    tasks = []
    for t in tasks_qs:
        lessons_list = list(t.lessons.all())
        landings_list = list(t.landings.all())
        # Собираем уникальные продукты — куда круг доходит через уроки и лендинги
        products_set = {}
        for l in lessons_list:
            p = getattr(getattr(getattr(l.chapter, "course", None), "product", None), "title", None)
            if p:
                products_set.setdefault(p, l.chapter.course.product)
        for lp in landings_list:
            if lp.product:
                products_set.setdefault(lp.product.title, lp.product)
        tasks.append({
            "id": t.id,
            "title": t.title,
            "lessons": ", ".join(l.title for l in lessons_list) if lessons_list else None,
            "lessons_count": len(lessons_list),
            "syllables_count": len(t.syllables),
            "rings_count": t.rings.count(),
            "landings": landings_list,
            "products": list(products_set.values()),
        })
    return render(request, "panel/circles.html", {
        "active_section": "circles",
        "tasks": tasks,
    })


# ===== Универсальные CRUD-helpers =====

from django.urls import reverse

from .models import LessonAsset
from .models import (
    CircleRing,
    CircleRingSound,
    CircleSyllable,
    HonorBoardEntry,
    LandingBlock,
    LandingBlockItem,
    LandingSong,
    SiteSettings,
    Syllable,
)
from .panel_forms import (
    AdminUserForm,
    ChapterForm,
    CircleRingForm,
    CircleRingSoundForm,
    CircleSyllableForm,
    CircleTaskForm,
    CourseForm,
    FAQForm,
    FounderForm,
    HonorBoardForm,
    LandingBlockForm,
    LandingBlockItemForm,
    LandingForm,
    LandingSongForm,
    LessonAssetForm,
    LessonForm,
    ProductForm,
    SiteSettingsForm,
    SyllableForm,
    TestimonialForm,
)


def _save_form(request, form_class, instance=None):
    if request.method == "POST":
        form = form_class(request.POST, request.FILES, instance=instance)
        if form.is_valid():
            obj = form.save()
            return form, obj, True
        return form, None, False
    return form_class(instance=instance), None, False


@user_passes_test(_is_staff, login_url="login_admin")
@require_POST
def panel_delete(request, model_name, pk):
    """Универсальное удаление: POST → удаляет объект и редиректит."""
    models_map = {
        "chapter":  (Chapter,      None),       # после удаления → к продукту
        "lesson":   (Lesson,       None),       # → к продукту
        "asset":    (LessonAsset,  None),
        "circle":   (CircleTask,   "panel_circles"),
        "faq":      (FAQ,          "panel_content_faq"),
        "review":   (Testimonial,  "panel_content_testimonials"),
        "founder":  (Founder,      "panel_content_founders"),
        "user":     (User,         "panel_users"),
        "page":     (Landing,      "panel_pages"),
        "block":    (LandingBlock, None),       # после удаления → к лендингу
        "blockitem": (LandingBlockItem, None),  # после удаления → к блоку
        "product":  (Product,      "panel_products"),
        "honor":    (HonorBoardEntry, "panel_honors"),
        "syllable": (CircleSyllable, None),     # → к заданию-кругу
        "song":     (LandingSong,    "panel_songs"),
        "syl":      (Syllable,       "panel_syllables_global"),
        "ring":     (CircleRing,     None),  # после удаления → к заданию
        "ringsnd":  (CircleRingSound, None), # после удаления → к кольцу
    }
    if model_name not in models_map:
        raise Http404
    Model, redirect_name = models_map[model_name]
    obj = get_object_or_404(Model, pk=pk)

    # Спец-редиректы:
    redirect_url = None
    if model_name == "chapter":
        redirect_url = reverse("panel_product_edit", args=[obj.course.product_id])
    elif model_name == "lesson":
        redirect_url = reverse("panel_product_edit", args=[obj.chapter.course.product_id])
    elif model_name == "asset":
        lesson_id = obj.lesson_id
        redirect_url = reverse("panel_lesson_edit", args=[lesson_id])
    elif model_name == "block":
        redirect_url = reverse("panel_page_detail", args=[obj.landing_id])
    elif model_name == "blockitem":
        redirect_url = reverse("panel_block_edit", args=[obj.block_id])
    elif model_name == "syllable":
        redirect_url = reverse("panel_circle_edit", args=[obj.task_id])
    elif model_name == "ring":
        redirect_url = reverse("panel_circle_edit", args=[obj.task_id])
    elif model_name == "ringsnd":
        redirect_url = reverse("panel_ring_edit", args=[obj.ring_id])

    label = str(obj)
    obj.delete()
    messages.success(request, f"Удалено: {label}")
    if redirect_url:
        return redirect(redirect_url)
    return redirect(redirect_name)


# ===== Главы и уроки (управление через страницу продукта) =====

@user_passes_test(_is_staff, login_url="login_admin")
def panel_chapter_form(request, course_id=None, chapter_id=None):
    if chapter_id:
        chapter = get_object_or_404(Chapter.objects.select_related("course"), pk=chapter_id)
        course = chapter.course
    else:
        chapter = None
        course = get_object_or_404(Course.objects.select_related("product"), pk=course_id)
    product_edit_url = reverse("panel_product_edit", args=[course.product_id])
    if request.method == "POST":
        form = ChapterForm(request.POST, instance=chapter)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.course = course
            obj.save()
            messages.success(request, "Сохранено")
            return redirect(product_edit_url)
    else:
        form = ChapterForm(instance=chapter)
    return render(request, "panel/form.html", {
        "active_section": "products",
        "form": form,
        "object": chapter,
        "page_title": "Редактировать главу" if chapter else f"Новая глава · {course.title}",
        "back_url": product_edit_url,
        "delete_url": reverse("panel_delete", args=["chapter", chapter.id]) if chapter else None,
    })


@user_passes_test(_is_staff, login_url="login_admin")
def panel_lesson_form(request, chapter_id=None, lesson_id=None):
    if lesson_id:
        lesson = get_object_or_404(
            Lesson.objects.select_related("chapter__course__product"), pk=lesson_id
        )
        chapter = lesson.chapter
    else:
        lesson = None
        chapter = get_object_or_404(
            Chapter.objects.select_related("course__product"), pk=chapter_id
        )
    course = chapter.course
    product_edit_url = reverse("panel_product_edit", args=[course.product_id])
    if request.method == "POST":
        form = LessonForm(request.POST, request.FILES, instance=lesson)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.chapter = chapter
            obj.save()
            messages.success(request, "Сохранено")
            return redirect(product_edit_url)
    else:
        form = LessonForm(instance=lesson)
    # Также список ассетов и кругов, если редактируем существующий урок
    assets = lesson.assets.all() if lesson else []
    circles = lesson.circle_tasks.all() if lesson else []
    return render(request, "panel/lesson_form.html", {
        "active_section": "products",
        "form": form,
        "object": lesson,
        "lesson": lesson,
        "chapter": chapter,
        "course": course,
        "assets": assets,
        "circles": circles,
        "page_title": f"Урок · {lesson.title}" if lesson else f"Новый урок · {chapter.title}",
        "back_url": product_edit_url,
        "delete_url": reverse("panel_delete", args=["lesson", lesson.id]) if lesson else None,
    })


@user_passes_test(_is_staff, login_url="login_admin")
def panel_asset_form(request, lesson_id=None, asset_id=None):
    if asset_id:
        asset = get_object_or_404(LessonAsset, pk=asset_id)
        lesson = asset.lesson
    else:
        asset = None
        lesson = get_object_or_404(Lesson, pk=lesson_id)
    if request.method == "POST":
        form = LessonAssetForm(request.POST, request.FILES, instance=asset)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.lesson = lesson
            obj.save()
            messages.success(request, "Сохранено")
            return redirect("panel_lesson_edit", lesson_id=lesson.id)
    else:
        form = LessonAssetForm(instance=asset)
    return render(request, "panel/form.html", {
        "active_section": "courses",
        "form": form,
        "object": asset,
        "page_title": "Материал" if asset else f"Новый материал · {lesson.title}",
        "back_url": reverse("panel_lesson_edit", args=[lesson.id]),
        "delete_url": reverse("panel_delete", args=["asset", asset.id]) if asset else None,
    })


# ===== Круги =====

@user_passes_test(_is_staff, login_url="login_admin")
def panel_circle_form(request, circle_id=None, lesson_id=None):
    obj = get_object_or_404(CircleTask, pk=circle_id) if circle_id else None
    initial = {}
    if lesson_id and not obj:
        initial["lessons"] = [lesson_id]
    if request.method == "POST":
        form = CircleTaskForm(request.POST, request.FILES, instance=obj)
        if form.is_valid():
            saved = form.save()
            messages.success(request, "Сохранено")
            return redirect("panel_circle_edit", circle_id=saved.id)
    else:
        form = CircleTaskForm(instance=obj, initial=initial)
    syllables = obj.sounds.all() if obj else []
    # Строим таблицу «слог главного круга → его настройка»
    main_cells = []
    orphan_syllables = []
    if obj:
        sounds_by_syl = {s.syllable: s for s in syllables}
        for syl in obj.syllables:
            main_cells.append({"syllable": syl, "sound": sounds_by_syl.get(syl)})
        orphan_syllables = [s for s in syllables if s.syllable not in obj.syllables]
    # Back-URL: если круг привязан к уроку — назад к карточке продукта этого урока.
    back_url = reverse("panel_circles")
    if lesson_id and not obj:
        lesson = Lesson.objects.select_related("chapter__course__product").filter(pk=lesson_id).first()
        if lesson:
            back_url = reverse("panel_product_edit", args=[lesson.chapter.course.product_id])
    elif obj:
        first_lesson = obj.lessons.select_related("chapter__course__product").first()
        if first_lesson:
            back_url = reverse("panel_product_edit", args=[first_lesson.chapter.course.product_id])
    return render(request, "panel/circle_form.html", {
        "active_section": "circles",
        "form": form,
        "object": obj,
        "task": obj,
        "syllables": syllables,
        "main_cells": main_cells,
        "orphan_syllables": orphan_syllables,
        "page_title": f"Задание-круг · {obj.title}" if obj else "Новое задание-круг",
        "back_url": back_url,
        "delete_url": reverse("panel_delete", args=["circle", obj.id]) if obj else None,
    })


# ===== Контент: FAQ / Отзывы / Основатели =====

def _content_list(request, section, qs, page_title, columns, form_url_name, new_url):
    return render(request, "panel/content_list.html", {
        "active_section": "content",
        "section": section,
        "items": qs,
        "page_title": page_title,
        "columns": columns,
        "form_url_name": form_url_name,
        "new_url": new_url,
    })


@user_passes_test(_is_staff, login_url="login_admin")
def panel_content_faq(request):
    return _content_list(
        request, "faq", FAQ.objects.all(),
        "FAQ",
        [("question", "Вопрос"), ("is_visible", "Показывается"), ("order", "Порядок")],
        "panel_faq_edit",
        reverse("panel_faq_new"),
    )


@user_passes_test(_is_staff, login_url="login_admin")
def panel_faq_form(request, item_id=None):
    obj = get_object_or_404(FAQ, pk=item_id) if item_id else None
    form, saved, ok = _save_form(request, FAQForm, instance=obj)
    if ok:
        messages.success(request, "Сохранено")
        return redirect("panel_content_faq")
    return render(request, "panel/form.html", {
        "active_section": "content",
        "form": form,
        "object": obj,
        "page_title": "Вопрос FAQ" if obj else "Новый вопрос",
        "back_url": reverse("panel_content_faq"),
        "delete_url": reverse("panel_delete", args=["faq", obj.id]) if obj else None,
    })


@user_passes_test(_is_staff, login_url="login_admin")
def panel_content_testimonials(request):
    return _content_list(
        request, "testimonials", Testimonial.objects.all(),
        "Отзывы",
        [("author_name", "Автор"), ("is_visible", "Показывается"), ("order", "Порядок")],
        "panel_review_edit",
        reverse("panel_review_new"),
    )


@user_passes_test(_is_staff, login_url="login_admin")
def panel_review_form(request, item_id=None):
    obj = get_object_or_404(Testimonial, pk=item_id) if item_id else None
    form, saved, ok = _save_form(request, TestimonialForm, instance=obj)
    if ok:
        messages.success(request, "Сохранено")
        return redirect("panel_content_testimonials")
    return render(request, "panel/form.html", {
        "active_section": "content",
        "form": form,
        "object": obj,
        "page_title": "Отзыв" if obj else "Новый отзыв",
        "back_url": reverse("panel_content_testimonials"),
        "delete_url": reverse("panel_delete", args=["review", obj.id]) if obj else None,
    })


@user_passes_test(_is_staff, login_url="login_admin")
def panel_content_founders(request):
    return _content_list(
        request, "founders", Founder.objects.all(),
        "Основатели",
        [("name", "Имя"), ("role", "Роль"), ("order", "Порядок")],
        "panel_founder_edit",
        reverse("panel_founder_new"),
    )


@user_passes_test(_is_staff, login_url="login_admin")
def panel_founder_form(request, item_id=None):
    obj = get_object_or_404(Founder, pk=item_id) if item_id else None
    form, saved, ok = _save_form(request, FounderForm, instance=obj)
    if ok:
        messages.success(request, "Сохранено")
        return redirect("panel_content_founders")
    return render(request, "panel/form.html", {
        "active_section": "content",
        "form": form,
        "object": obj,
        "page_title": "Основатель" if obj else "Новый основатель",
        "back_url": reverse("panel_content_founders"),
        "delete_url": reverse("panel_delete", args=["founder", obj.id]) if obj else None,
    })


# ===== Пользователь =====

# ===== Продукты =====

@user_passes_test(_is_staff, login_url="login_admin")
def panel_products(request):
    products = Product.objects.prefetch_related("landings").order_by("-is_active", "title")
    return render(request, "panel/products.html", {
        "active_section": "products",
        "products": products,
    })


@user_passes_test(_is_staff, login_url="login_admin")
def panel_product_form(request, product_id=None):
    obj = get_object_or_404(Product, pk=product_id) if product_id else None
    course = getattr(obj, "course", None) if obj else None
    action = request.POST.get("action", "product") if request.method == "POST" else ""

    product_form = ProductForm(instance=obj)
    course_form = CourseForm(instance=course) if obj else None

    if request.method == "POST" and action == "product":
        product_form = ProductForm(request.POST, request.FILES, instance=obj)
        if product_form.is_valid():
            saved = product_form.save()
            messages.success(request, "Продукт сохранён")
            return redirect("panel_product_edit", product_id=saved.id)
    elif request.method == "POST" and action == "course" and obj is not None:
        course_form = CourseForm(request.POST, request.FILES, instance=course)
        if course_form.is_valid():
            saved_course = course_form.save(commit=False)
            saved_course.product = obj
            saved_course.save()
            messages.success(request, "Курс сохранён")
            return redirect("panel_product_edit", product_id=obj.id)

    chapters = []
    if course:
        chapters = list(
            course.chapters
            .prefetch_related("lessons__circle_tasks")
            .order_by("order", "id")
        )

    landings = list(obj.landings.all()) if obj else []
    # Кандидаты на привязку: лендинги без привязки к продукту
    available_landings = list(
        Landing.objects.filter(product__isnull=True).order_by("title")
    ) if obj else []
    return render(request, "panel/product_form.html", {
        "active_section": "products",
        "form": product_form,
        "course_form": course_form,
        "course": course,
        "chapters": chapters,
        "object": obj,
        "landings": landings,
        "available_landings": available_landings,
        "page_title": f"Продукт · {obj.title}" if obj else "Новый продукт",
        "back_url": reverse("panel_products"),
        "delete_url": reverse("panel_delete", args=["product", obj.id]) if obj else None,
    })


@user_passes_test(_is_staff, login_url="login_admin")
@require_POST
def panel_product_attach_landing(request, product_id):
    """Привязать существующий лендинг к продукту (или отвязать)."""
    product = get_object_or_404(Product, pk=product_id)
    action = request.POST.get("action", "attach")
    landing_id = request.POST.get("landing_id")
    if action == "detach" and landing_id:
        Landing.objects.filter(pk=landing_id, product=product).update(product=None)
        messages.success(request, "Лендинг отвязан от продукта")
    elif action == "attach" and landing_id:
        landing = get_object_or_404(Landing, pk=landing_id)
        landing.product = product
        landing.save(update_fields=["product"])
        messages.success(request, f"Лендинг «{landing.title}» привязан к продукту")
    return redirect("panel_product_edit", product_id=product.id)


# ===== Заказы (просмотр-только) =====

@user_passes_test(_is_staff, login_url="login_admin")
def panel_orders(request):
    qs = (
        Order.objects
        .select_related("user", "product")
        .order_by("-created_at")
    )
    status = request.GET.get("status")
    if status in ("pending", "paid", "cancelled"):
        qs = qs.filter(status=status)
    paginator = Paginator(qs, 30)
    page = paginator.get_page(request.GET.get("page"))
    return render(request, "panel/orders.html", {
        "active_section": "orders",
        "page": page,
        "status": status or "",
    })


# ===== Реквизиты ИП (один объект) =====

@user_passes_test(_is_staff, login_url="login_admin")
def panel_site_settings(request):
    obj = SiteSettings.load()
    if request.method == "POST":
        form = SiteSettingsForm(request.POST, instance=obj)
        if form.is_valid():
            form.save()
            messages.success(request, "Реквизиты сохранены")
            return redirect("panel_site_settings")
    else:
        form = SiteSettingsForm(instance=obj)
    return render(request, "panel/form.html", {
        "active_section": "settings",
        "form": form,
        "object": obj,
        "page_title": "Реквизиты ИП",
        "back_url": reverse("panel_dashboard"),
        "delete_url": None,
    })


# ===== Доска почёта =====

@user_passes_test(_is_staff, login_url="login_admin")
def panel_honors(request):
    entries = HonorBoardEntry.objects.select_related("user").order_by("rank")
    return render(request, "panel/honors.html", {
        "active_section": "content",
        "entries": entries,
    })


@user_passes_test(_is_staff, login_url="login_admin")
def panel_honor_form(request, entry_id=None):
    obj = get_object_or_404(HonorBoardEntry, pk=entry_id) if entry_id else None
    form, saved, ok = _save_form(request, HonorBoardForm, instance=obj)
    if ok:
        messages.success(request, "Сохранено")
        return redirect("panel_honors")
    return render(request, "panel/form.html", {
        "active_section": "content",
        "form": form,
        "object": obj,
        "page_title": "Место" if obj else "Новое место",
        "back_url": reverse("panel_honors"),
        "delete_url": reverse("panel_delete", args=["honor", obj.id]) if obj else None,
    })


# ===== Слоги для задания-круга =====

@user_passes_test(_is_staff, login_url="login_admin")
def panel_syllable_form(request, task_id=None, syllable_id=None):
    if syllable_id:
        syllable = get_object_or_404(CircleSyllable, pk=syllable_id)
        task = syllable.task
    else:
        syllable = None
        task = get_object_or_404(CircleTask, pk=task_id)
    if request.method == "POST":
        form = CircleSyllableForm(request.POST, request.FILES, instance=syllable)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.task = task
            obj.save()
            messages.success(request, "Сохранено")
            return redirect("panel_circle_edit", circle_id=task.id)
    else:
        initial = {}
        if not syllable and request.GET.get("syllable"):
            initial["syllable"] = request.GET["syllable"]
        form = CircleSyllableForm(instance=syllable, initial=initial)
    return render(request, "panel/form.html", {
        "active_section": "circles",
        "form": form,
        "object": syllable,
        "page_title": f"Слог круга «{syllable.syllable}»" if syllable else f"Новый слог · {task.title}",
        "back_url": reverse("panel_circle_edit", args=[task.id]),
        "delete_url": reverse("panel_delete", args=["syllable", syllable.id]) if syllable else None,
    })


# ===== Кольца задания-круга =====

@user_passes_test(_is_staff, login_url="login_admin")
def panel_ring_form(request, task_id=None, ring_id=None):
    if ring_id:
        ring = get_object_or_404(CircleRing, pk=ring_id)
        task = ring.task
    else:
        ring = None
        task = get_object_or_404(CircleTask, pk=task_id)
    if request.method == "POST":
        is_new = ring is None
        form = CircleRingForm(request.POST, instance=ring)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.task = task
            obj.save()
            if is_new:
                # На каждое кольцо — пустые CircleRingSound для всех слогов,
                # чтобы редактор сразу мог грузить аудио, не создавая их вручную.
                for syl in obj.syllables:
                    CircleRingSound.objects.get_or_create(ring=obj, syllable=syl)
            messages.success(request, "Кольцо сохранено")
            return redirect("panel_ring_edit", ring_id=obj.id)
    else:
        # Префилл с разумными дефолтами для нового кольца
        if not ring:
            position = request.GET.get("position") or "outer"
            # Авто-инкремент distance — берём первый свободный (1, 2, 3, 4)
            used = set(
                task.rings.filter(position=position).values_list("distance", flat=True)
            )
            next_dist = 1
            while next_dist in used and next_dist <= 8:
                next_dist += 1
            # Слоги нового кольца копируем из главного круга — по идее «Кольцо-1» = 12 слогов
            # главного с суффиксом -1, «Кольцо2» = с суффиксом 2 и т.д. Суффикс применяется
            # автоматически при выдаче звуков в плеер (см. CircleRing.suffix).
            main_syls = task.syllables_json.strip() or "ТУ,РЭ,МО,МИ,ФА,ЗУ,СО,ЛО,ЛЯ,ЦУ,СИ,ДО"
            initial = {"position": position, "distance": next_dist, "syllables_text": main_syls}
            form = CircleRingForm(initial=initial)
        else:
            form = CircleRingForm(instance=ring)
    # Собираем таблицу «слог → его настройка (если есть)» для удобного редактирования
    cells = []
    if ring:
        sounds_by_syl = {s.syllable: s for s in ring.sounds.all()}
        for syl in ring.syllables:
            cells.append({"syllable": syl, "sound": sounds_by_syl.get(syl)})
        # Плюс «осиротевшие» звуки (слог был в списке когда-то, потом убрали) — показываем отдельно
        orphan = [s for s in ring.sounds.all() if s.syllable not in ring.syllables]
    else:
        orphan = []
    return render(request, "panel/ring_form.html", {
        "active_section": "circles",
        "form": form,
        "object": ring,
        "ring": ring,
        "task": task,
        "cells": cells,
        "orphan_sounds": orphan,
        "page_title": (f"Кольцо · {ring}") if ring else f"Новое кольцо · {task.title}",
        "back_url": reverse("panel_circle_edit", args=[task.id]),
        "delete_url": reverse("panel_delete", args=["ring", ring.id]) if ring else None,
    })


@user_passes_test(_is_staff, login_url="login_admin")
def panel_ring_sound_form(request, ring_id=None, sound_id=None):
    if sound_id:
        snd = get_object_or_404(CircleRingSound, pk=sound_id)
        ring = snd.ring
    else:
        snd = None
        ring = get_object_or_404(CircleRing, pk=ring_id)
    if request.method == "POST":
        form = CircleRingSoundForm(request.POST, request.FILES, instance=snd)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.ring = ring
            obj.save()
            messages.success(request, "Сохранено")
            return redirect("panel_ring_edit", ring_id=ring.id)
    else:
        initial = {}
        if not snd and request.GET.get("syllable"):
            initial["syllable"] = request.GET["syllable"]
        form = CircleRingSoundForm(instance=snd, initial=initial)
    return render(request, "panel/form.html", {
        "active_section": "circles",
        "form": form,
        "object": snd,
        "page_title": f"Звук слога «{snd.syllable}»" if snd else f"Новый звук · {ring}",
        "back_url": reverse("panel_ring_edit", args=[ring.id]),
        "delete_url": reverse("panel_delete", args=["ringsnd", snd.id]) if snd else None,
    })


# ===== Глобальные слоги круга =====

@user_passes_test(_is_staff, login_url="login_admin")
def panel_syllables_global(request):
    items = Syllable.objects.all()
    return render(request, "panel/syllables_global.html", {
        "active_section": "syllables_global",
        "items": items,
    })


@user_passes_test(_is_staff, login_url="login_admin")
def panel_syllable_global_form(request, item_id=None):
    obj = get_object_or_404(Syllable, pk=item_id) if item_id else None
    form, saved, ok = _save_form(request, SyllableForm, instance=obj)
    if ok:
        messages.success(request, "Сохранено")
        return redirect("panel_syllables_global")
    return render(request, "panel/form.html", {
        "active_section": "syllables_global",
        "form": form,
        "object": obj,
        "page_title": f"Слог · {obj.name}" if obj else "Новый слог",
        "back_url": reverse("panel_syllables_global"),
        "delete_url": reverse("panel_delete", args=["syl", obj.id]) if obj else None,
    })


# ===== Мелодии для круга на лендинге =====

@user_passes_test(_is_staff, login_url="login_admin")
def panel_songs(request):
    songs = LandingSong.objects.all()
    return render(request, "panel/songs.html", {
        "active_section": "songs",
        "songs": songs,
    })


@user_passes_test(_is_staff, login_url="login_admin")
def panel_song_form(request, song_id=None):
    obj = get_object_or_404(LandingSong, pk=song_id) if song_id else None
    form, saved, ok = _save_form(request, LandingSongForm, instance=obj)
    if ok:
        messages.success(request, "Сохранено")
        return redirect("panel_songs")
    used_by = obj.circle_tasks.all() if obj else []
    return render(request, "panel/song_form.html", {
        "active_section": "songs",
        "form": form,
        "object": obj,
        "used_by": used_by,
        "page_title": f"Мелодия · {obj.name}" if obj else "Новая мелодия",
        "back_url": reverse("panel_songs"),
        "delete_url": reverse("panel_delete", args=["song", obj.id]) if obj else None,
    })


# ===== Конструктор лендинга =====

@user_passes_test(_is_staff, login_url="login_admin")
def panel_pages(request):
    from django.db.models import Count
    pages = Landing.objects.annotate(
        blocks_count=Count("blocks"),
    ).order_by("-is_home", "title")
    return render(request, "panel/pages.html", {
        "active_section": "pages",
        "pages": pages,
    })


@user_passes_test(_is_staff, login_url="login_admin")
def panel_page_form(request, page_id=None):
    obj = get_object_or_404(Landing, pk=page_id) if page_id else None
    form, saved, ok = _save_form(request, LandingForm, instance=obj)
    if ok:
        messages.success(request, "Сохранено")
        return redirect("panel_page_detail", page_id=saved.id)
    return render(request, "panel/form.html", {
        "active_section": "pages",
        "form": form,
        "object": obj,
        "page_title": f"Лендинг · {obj.title}" if obj else "Новый лендинг",
        "back_url": reverse("panel_pages"),
        "delete_url": reverse("panel_delete", args=["page", obj.id]) if obj else None,
    })


@user_passes_test(_is_staff, login_url="login_admin")
def panel_page_detail(request, page_id):
    page = get_object_or_404(
        Landing.objects.prefetch_related("blocks"),
        pk=page_id,
    )
    return render(request, "panel/page_detail.html", {
        "active_section": "pages",
        "page": page,
        "block_kinds": LandingBlock.KIND_CHOICES,
    })


@user_passes_test(_is_staff, login_url="login_admin")
def panel_block_form(request, page_id=None, block_id=None):
    if block_id:
        block = get_object_or_404(LandingBlock, pk=block_id)
        page = block.landing
    else:
        block = None
        page = get_object_or_404(Landing, pk=page_id)
    initial = {}
    if not block and request.GET.get("kind"):
        initial["kind"] = request.GET["kind"]
        # HERO традиционно на тёмном фоне — сразу проставляем чекбокс,
        # чтобы новый блок сразу отрисовался в правильной схеме.
        if initial["kind"] == "hero":
            initial["dark_theme"] = True
    if request.method == "POST":
        form = LandingBlockForm(request.POST, request.FILES, instance=block)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.landing = page
            if not block and not obj.order:
                last = page.blocks.order_by("-order").first()
                obj.order = (last.order + 10) if last else 10
            obj.save()
            messages.success(request, "Сохранено")
            return redirect("panel_page_detail", page_id=page.id)
    else:
        form = LandingBlockForm(instance=block, initial=initial)
    items = list(block.items.all()) if block else []
    has_items_ui = bool(block and block.kind in LandingBlock.KINDS_WITH_ITEMS)
    return render(request, "panel/block_form.html", {
        "active_section": "pages",
        "form": form,
        "object": block,
        "blk": block,
        "page": page,
        "items": items,
        "has_items_ui": has_items_ui,
        "page_title": f"Блок · {block.get_kind_display()}" if block else f"Новый блок · {page.title}",
        "back_url": reverse("panel_page_detail", args=[page.id]),
        "delete_url": reverse("panel_delete", args=["block", block.id]) if block else None,
    })


@user_passes_test(_is_staff, login_url="login_admin")
def panel_block_item_form(request, block_id=None, item_id=None):
    if item_id:
        item = get_object_or_404(LandingBlockItem, pk=item_id)
        block = item.block
    else:
        item = None
        block = get_object_or_404(LandingBlock, pk=block_id)
    if request.method == "POST":
        form = LandingBlockItemForm(request.POST, request.FILES, instance=item, initial={"_block_kind": block.kind})
        if form.is_valid():
            obj = form.save(commit=False)
            obj.block = block
            if not item and not obj.order:
                last = block.items.order_by("-order").first()
                obj.order = (last.order + 10) if last else 10
            obj.save()
            messages.success(request, "Сохранено")
            return redirect("panel_block_edit", block_id=block.id)
    else:
        form = LandingBlockItemForm(instance=item, initial={"_block_kind": block.kind})
    return render(request, "panel/form.html", {
        "active_section": "pages",
        "form": form,
        "object": item,
        "page_title": (
            f"Элемент блока «{block.title|default_if_none:block.get_kind_display()}»"
            if item else f"Новый элемент · {block.get_kind_display()}"
        ) if False else (f"Элемент · {block.get_kind_display()}" if item else f"Новый элемент · {block.get_kind_display()}"),
        "back_url": reverse("panel_block_edit", args=[block.id]),
        "delete_url": reverse("panel_delete", args=["blockitem", item.id]) if item else None,
    })


def _seed_landing_blocks(page):
    """Создаёт типовой набор продающих блоков для лендинга. Возвращает количество.

    Hero-часть (заголовок, подзаголовок, кнопка, видео) не создаётся отдельным
    блоком — она берётся из полей самого лендинга (hero_title / hero_subtitle
    / hero_cta_text / hero_video_*), которые ведут себя ровно как на главной.
    Мастер лишь заполняет эти поля дефолтами, если они пустые.
    """
    if page.blocks.exists():
        return 0
    product = page.product

    # Дозаполним hero_* дефолтами, если админ их не заполнил
    changed = False
    if not page.hero_title and product:
        page.hero_title = product.title
        changed = True
    if not page.hero_subtitle:
        page.hero_subtitle = (
            product.short_description if (product and product.short_description)
            else "Уникальная авторская методика Российского учёного"
        )
        changed = True
    if not page.hero_cta_text:
        page.hero_cta_text = "Купить курс" if product else "Начать учиться"
        changed = True
    if changed:
        page.save(update_fields=["hero_title", "hero_subtitle", "hero_cta_text"])

    order = 10

    def make(kind, **kw):
        nonlocal order
        LandingBlock.objects.create(landing=page, kind=kind, order=order, **kw)
        order += 10

    # Hero не создаётся отдельным блоком — берётся из полей landing.hero_* выше.

    # 1. Что вы получите
    b = LandingBlock.objects.create(
        landing=page, kind="bullets", order=order,
        title="Что вы получите",
        subtitle="Практические навыки, которыми сможете пользоваться сразу",
    )
    order += 10
    for i, (icon, t, d) in enumerate([
        ("🎵", "Понимание музыкального языка", "Прочитаете любую партитуру и услышите гармонию"),
        ("🎹", "Практика с первого урока", "Играете и учитесь, а не просто смотрите видео"),
        ("♾", "Пожизненный доступ", "Возвращайтесь к материалам когда захотите"),
    ]):
        LandingBlockItem.objects.create(block=b, order=(i + 1) * 10, icon=icon, title=t, text=d)

    # 3. Преимущества — карточки
    b = LandingBlock.objects.create(
        landing=page, kind="features", order=order,
        title="Почему методика Белецкого работает",
        dark_theme=True,
    )
    order += 10
    for i, (icon, t, d) in enumerate([
        ("🧠", "Матрица музыкального мышления", "Учитесь понимать музыку целиком, а не по кусочкам"),
        ("🎼", "Собственная нотация", "Слоги вместо нот — легко запомнить и произнести"),
        ("🎯", "Проверено на тысячах учеников", "Методика применяется с 1990-х годов"),
    ]):
        LandingBlockItem.objects.create(block=b, order=(i + 1) * 10, icon=icon, title=t, text=d)

    # 4. Круг ММБ — интерактив
    if page.circle:
        make("circle",
             title="Попробуйте прямо сейчас",
             subtitle="Кликните на любой слог — услышите звук")

    # 5. Отзывы
    make("testimonials", title="Что говорят ученики")

    # 6. Автор — заполняем реквизиты, чтобы карточка была консистентной сразу после мастера
    make("author",
         title="Белецкий Сергей Владимирович",
         subtitle="Заслуженный работник культуры РФ",
         body="Эксперт по развитию музыкальных способностей. Автор 5 патентов, "
              "47 учебно-игровых методических пособий. Обладатель 7-ми золотых медалей "
              "международных Салонов изобретений. Основоположник новой общедоступной "
              "музыкальной системы «Матрицы музыки».")

    # 7. Цена / CTA
    if product:
        make("pricing",
             title="Стоимость обучения",
             subtitle="Оплатите один раз — учитесь в удобном темпе",
             button_text="Купить курс")
    make("cta",
         title=("МАТРИЦЫ МУЗЫКАЛЬНОГО МЫШЛЕНИЯ" if not product else product.title.upper()),
         subtitle="СТАРТ В БЛИЖАЙШИЙ ПОТОК",
         body="Уникальная авторская методика открывает возможности лёгкого вхождения в музыкальное пространство и формирует умение говорить и думать на музыкальном языке.",
         button_text=("Купить курс" if product else "Начать обучение"))

    # 8. FAQ
    make("faq", title="Частые вопросы")

    return page.blocks.count()


@user_passes_test(_is_staff, login_url="login_admin")
@require_POST
def panel_page_seed_blocks(request, page_id):
    """Мастер: создаёт типовой набор продающих блоков для лендинга."""
    page = get_object_or_404(Landing, pk=page_id)
    if page.blocks.exists():
        messages.warning(request, "На лендинге уже есть блоки — мастер пропускает.")
        return redirect("panel_page_detail", page_id=page.id)
    n = _seed_landing_blocks(page)
    messages.success(request, f"Создано {n} типовых блоков — редактируйте под себя.")
    return redirect("panel_page_detail", page_id=page.id)


@user_passes_test(_is_staff, login_url="login_admin")
@require_POST
def panel_block_move(request, block_id):
    """Сдвинуть блок вверх/вниз — POST с ?dir=up|down."""
    block = get_object_or_404(LandingBlock, pk=block_id)
    direction = request.POST.get("dir") or request.GET.get("dir")
    siblings = list(block.landing.blocks.order_by("order", "id"))
    idx = next((i for i, b in enumerate(siblings) if b.id == block.id), None)
    if idx is None:
        return redirect("panel_page_detail", page_id=block.landing_id)
    target = None
    if direction == "up" and idx > 0:
        target = siblings[idx - 1]
    elif direction == "down" and idx < len(siblings) - 1:
        target = siblings[idx + 1]
    if target is not None:
        block.order, target.order = target.order or (idx * 10), block.order or ((idx + 1) * 10)
        if block.order == target.order:  # развести по позициям
            target.order = block.order + 1
        block.save(update_fields=["order"])
        target.save(update_fields=["order"])
    return redirect("panel_page_detail", page_id=block.landing_id)


@user_passes_test(_is_staff, login_url="login_admin")
def panel_user_detail(request, user_id):
    target = get_object_or_404(User, pk=user_id)
    if request.method == "POST":
        form = AdminUserForm(request.POST, request.FILES, instance=target)
        if form.is_valid():
            form.save()
            messages.success(request, "Профиль сохранён")
            return redirect("panel_user_detail", user_id=target.id)
    else:
        form = AdminUserForm(instance=target)
    enrollments = (
        Enrollment.objects
        .filter(user=target)
        .select_related("course__product")
        .order_by("-created_at")
    )
    orders = Order.objects.filter(user=target).order_by("-created_at")[:30]
    return render(request, "panel/user_detail.html", {
        "active_section": "users",
        "target": target,
        "form": form,
        "enrollments": enrollments,
        "orders": orders,
    })


