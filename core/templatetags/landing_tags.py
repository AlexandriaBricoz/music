"""Template tags для рендера блоков лендинга через конструктор."""
from django import template
from django.template.loader import render_to_string

from ..models import (
    Course, FAQ, Founder, HonorBoardEntry, LandingSong,
    Product, Testimonial,
)

register = template.Library()


@register.simple_tag(takes_context=True)
def render_block(context, block):
    """Отрисовывает блок лендинга по его типу (kind).

    Подключает partial `landing_blocks/_<kind>.html` и передаёт туда
    и сам блок, и все необходимые данные (для «глобальных» блоков вроде
    отзывов/FAQ подгружает их автоматически).
    """
    tpl = f"landing_blocks/_{block.kind}.html"
    ctx = {
        "b": block,
        "landing": block.landing,
        "product": block.landing.product,
        "request": context.get("request"),
    }
    # Автоматические данные для «глобальных» блоков
    if block.kind == "courses":
        ctx["products"] = Product.objects.filter(
            is_active=True, course__isnull=False
        ).select_related("course")[:12]
    elif block.kind == "testimonials":
        ctx["testimonials"] = Testimonial.objects.filter(is_visible=True)[:9]
    elif block.kind == "faq":
        ctx["faqs"] = FAQ.objects.filter(is_visible=True)
    elif block.kind == "founders":
        ctx["founders"] = Founder.objects.all()[:8]
    elif block.kind == "author":
        ctx["featured_author"] = (
            Course.objects.exclude(author_photo="").first()
            or Course.objects.exclude(author_name="").first()
        )
    elif block.kind == "circle":
        # круг для блока = круг из landing (общая настройка)
        ctx["circle_task"] = block.landing.circle
        # песни: сначала привязанные к самому кругу, иначе — активные на лендинге
        if block.landing.circle:
            attached = list(block.landing.circle.songs.all())
            ctx["songs"] = attached if attached else list(LandingSong.objects.filter(is_active=True))
        else:
            ctx["songs"] = []
    try:
        return render_to_string(tpl, ctx)
    except template.TemplateDoesNotExist:
        return f"<!-- Missing partial: {tpl} -->"
