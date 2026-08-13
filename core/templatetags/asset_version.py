"""Шаблонный тег `static_v` — отдаёт URL статики с ?v=<mtime>,
чтобы браузер автоматически подгружал свежую версию после правок CSS/JS."""
import os
from django import template
from django.contrib.staticfiles.finders import find
from django.templatetags.static import static

register = template.Library()


@register.simple_tag
def static_v(path):
    url = static(path)
    try:
        absolute = find(path)
        if absolute and os.path.exists(absolute):
            return f"{url}?v={int(os.path.getmtime(absolute))}"
    except Exception:
        pass
    return url
