from django import template

from core.capabilities import can
from finance.bank_cards import logo_url
from finance.models import BankCard

register = template.Library()


@register.inclusion_tag("finance/partials/bank_cards_slider.html", takes_context=True)
def bank_cards_slider(context, category=None):
    """کارت‌های فعال تبِ فعال. CVV2 و تاریخ انقضا فقط برای دارندگان bank_cards.manage؛
    مشتری همیشه فقط کارت‌های تبِ ثابتِ «فرابخش» را با شماره و شبا می‌بیند."""
    from finance.bank_cards import resolve_tab, visible_tabs
    user = getattr(context.get("request"), "user", None)
    manage = bool(user is not None and user.is_authenticated and can(user, "bank_cards.manage"))
    tabs = visible_tabs(user)
    target = resolve_tab(tabs, category) or (tabs[0] if tabs else None)
    cards = [] if target is None else list(BankCard.objects.filter(is_active=True, category=target))
    for c in cards:
        c.logo = logo_url(c.bank)
    return {"cards": cards, "show_secrets": manage}
