from .models import SiteSettings


def site_globals(request):
    try:
        site = SiteSettings.load()
    except Exception:
        site = None
    return {"site": site}
