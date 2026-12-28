"""درخت دسته‌بندی ویترین. خروجی‌ها dict ساده‌اند تا در کش بمانند."""
from pathlib import PurePosixPath

from django.urls import reverse

from . import cache as catalog_cache
from .models import Item, ItemCategory


def _logo_url(pk, name):
    if not name or not name.lower().endswith(".webp"):
        return ""
    return f"{reverse('catalog:category_logo', args=[pk])}?v={PurePosixPath(name).stem}"


def subtree_ids(cat_id):
    """خودِ دسته و همه‌ی زیردسته‌هایش؛ در برابر حلقه امن است."""
    pairs = catalog_cache.remember("cat:pairs", lambda: list(ItemCategory.objects.values_list("id", "parent_id")))
    kids = {}
    for pk, parent in pairs:
        kids.setdefault(parent, []).append(pk)
    seen, stack = set(), [cat_id]
    while stack:
        pk = stack.pop()
        if pk not in seen:
            seen.add(pk)
            stack.extend(kids.get(pk, []))
    return seen


def _build(scope):
    rows = list(ItemCategory.objects.order_by("name", "pk").values("id", "name", "parent_id", "logo"))
    visible = Item.objects.filter(is_active=True, category__isnull=False)
    if scope != "all":
        visible = visible.filter(show_to_clients=True)
    stocked = set(visible.values_list("category_id", flat=True))
    nodes = {r["id"]: {"id": r["id"], "name": r["name"], "logo_url": _logo_url(r["id"], r["logo"]), "children": []}
             for r in rows}
    roots = []
    for r in rows:
        (roots if r["parent_id"] is None else nodes[r["parent_id"]]["children"]).append(nodes[r["id"]])

    def keep(node):
        node["children"] = [c for c in node["children"] if keep(c)]
        return scope == "all" or node["id"] in stocked or bool(node["children"])

    return [n for n in roots if keep(n)]


def _path(nodes, target):
    for n in nodes:
        if n["id"] == target:
            return [n]
        below = _path(n["children"], target)
        if below:
            return [n, *below]
    return []


def context(scope, selected_id):
    """درخت برای پنجره و ردیف دایره‌ای. برگ، هم‌سطح‌های خودش را نشان می‌دهد تا ردیف خالی نشود."""
    roots = catalog_cache.remember(f"cat:tree:{scope}", lambda: _build(scope))
    path = _path(roots, selected_id) if selected_id else []
    selected = path[-1] if path else None
    parent = path[-2] if len(path) > 1 else None
    if selected and selected["children"]:
        row = selected["children"]
    elif parent:
        row = parent["children"]
    else:
        row = roots
    return {"roots": roots, "path": path, "selected": selected, "row": row,
            "back_id": parent["id"] if parent else None,
            "open_ids": {node["id"] for node in path[:-1]}}
