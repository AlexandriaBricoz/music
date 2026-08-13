from django import template

register = template.Library()


@register.filter
def fieldwidget(field):
    """Возвращает имя класса виджета BoundField, чтобы шаблон мог отличить
    checkbox от input и подобрать оформление."""
    try:
        return field.field.widget.__class__.__name__
    except AttributeError:
        return ""


@register.filter
def get_item(d, key):
    """Доступ к словарю по ключу из шаблона."""
    if d is None:
        return None
    return d.get(key) if hasattr(d, "get") else None


@register.filter(name="getattr")
def getattr_filter(obj, name):
    """Динамический доступ к атрибуту объекта по строковому имени."""
    if obj is None:
        return ""
    return getattr(obj, name, "")
