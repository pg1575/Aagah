"""Pick an Instamart product variant for each kit item, without an AI model.

Rules, in order:
1. The variant must be in stock and available.
2. Every `must` pattern matches and no `exclude` pattern matches the product text.
3. More `prefer` matches win; then products without poor ratings; then the lower price, since smaller
   packs usually travel better. Water is different: the cheapest way to cover the litres needed wins.

The traveller always sees the pick and its alternatives and can change or untick any of them before
anything goes into the cart.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .kit_rules import KitItem, water_units


@dataclass
class Choice:
    spin_id: str
    sku_id: str
    product_name: str
    variant: str
    brand: str
    price: float
    mrp: float
    image_url: str | None
    rating: float | None
    rating_count: int
    max_quantity: int | None
    max_quantity_message: str | None
    eta: str | None
    text: str
    litres: float | None = None

    @property
    def label(self) -> str:
        return f'{self.product_name}, {self.variant}' if self.variant else self.product_name


@dataclass
class Match:
    item: KitItem
    choice: Choice | None
    quantity: int
    alternatives: list[Choice] = field(default_factory=list)
    note: str | None = None
    include: bool = True

    def options(self) -> list[Choice]:
        return ([self.choice] if self.choice else []) + self.alternatives


_VOL = re.compile(r'(\d+(?:\.\d+)?)\s*(ml|l|ltr|litres?|liters?)\b', re.I)
_MULT = re.compile(r'(?:\b(\d+)\s*[x×]|[x×]\s*(\d+)\b|pack\s+of\s+(\d+))', re.I)


def litres_in(text: str) -> float | None:
    """'1 L x 12' -> 12.0, '500 ml' -> 0.5, '20 L' -> 20.0."""
    vols = _VOL.findall(text)
    if not vols:
        return None
    amount, unit = vols[0]
    litres = float(amount) / (1000 if unit.lower() == 'ml' else 1)
    mult = 1
    for m in _MULT.finditer(text):
        n = next(g for g in m.groups() if g)
        mult = max(mult, int(n))
    return round(litres * mult, 3)


def _count(value) -> int:
    if value is None:
        return 0
    s = str(value).strip().lower().replace(',', '').strip('()')
    try:
        if s.endswith('k'):
            return int(float(s[:-1]) * 1000)
        if s.endswith('l'):  # lakh
            return int(float(s[:-1]) * 100000)
        return int(float(s))
    except ValueError:
        return 0


def _float(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def choices_from_search(data: dict, include_similar: bool = False) -> list[Choice]:
    products = list(data.get('products') or [])
    if include_similar:
        products += list(data.get('similarProducts') or [])
    out = []
    for p in products:
        if p.get('inStock') is False or p.get('isAvail') is False:
            continue
        for v in p.get('variations') or []:
            if not v.get('isInStockAndAvailable'):
                continue
            price = v.get('price') or {}
            rating = v.get('rating') or {}
            sla = v.get('sla') or {}
            name = v.get('displayName') or p.get('displayName') or ''
            qty = v.get('quantityDescription') or ''
            text = ' '.join([p.get('displayName') or '', name, qty, v.get('brandName') or p.get('brand') or ''])
            out.append(Choice(
                spin_id=v['spinId'], sku_id=v['skuId'], product_name=name, variant=qty,
                brand=v.get('brandName') or p.get('brand') or '',
                price=float(price.get('offerPrice') or price.get('mrp') or 0), mrp=float(price.get('mrp') or 0),
                image_url=v.get('imageUrl'), rating=_float(rating.get('value')), rating_count=_count(rating.get('count')),
                max_quantity=v.get('maxQuantity'), max_quantity_message=v.get('maxQuantityMessage'),
                eta=f"{sla.get('value')} {sla.get('unit')}".strip() if sla.get('value') else None,
                text=text, litres=litres_in(qty) or litres_in(name)))
    return out


def _ok(c: Choice, item: KitItem) -> bool:
    return (all(re.search(p, c.text, re.I) for p in item.must)
            and not any(re.search(p, c.text, re.I) for p in item.all_excludes()))


def _prefer_hits(c: Choice, item: KitItem) -> int:
    return sum(bool(re.search(p, c.text, re.I)) for p in item.prefer)


def _poorly_rated(c: Choice) -> bool:
    return c.rating is not None and c.rating < 3.5 and c.rating_count >= 50


def _units(c: Choice, item: KitItem) -> int:
    if item.litres_needed is not None:
        return water_units(item.litres_needed, c.litres, c.max_quantity)
    return min(item.quantity, c.max_quantity) if c.max_quantity else item.quantity


def pick(item: KitItem, data: dict, n_alternatives: int = 3) -> Match:
    cands = [c for c in choices_from_search(data) if _ok(c, item)]
    if not cands:  # similar products only when the main results have nothing usable
        cands = [c for c in choices_from_search(data, include_similar=True) if _ok(c, item)]
    if item.litres_needed is not None:
        cands = [c for c in cands if c.litres]
        cands.sort(key=lambda c: (_units(c, item) * c.litres < item.litres_needed, _units(c, item) * c.price,
                                  c.price))
    else:
        cands.sort(key=lambda c: (-_prefer_hits(c, item), _poorly_rated(c), c.price, -(c.rating or 0)))
    if not cands:
        return Match(item=item, choice=None, quantity=0, include=False,
                     note='Not available for delivery here right now.')
    best = cands[0]
    qty = _units(best, item)
    note = None
    wanted = (water_units(item.litres_needed, best.litres, None) if item.litres_needed is not None
              else item.quantity)
    if qty < wanted:
        note = best.max_quantity_message or f'Instamart allows up to {qty} of this item per order.'
    if item.litres_needed is not None and best.litres:
        covered = qty * best.litres
        note = (note + ' ' if note else '') + f'Covers {covered:g} litres.'
    return Match(item=item, choice=best, quantity=qty, alternatives=cands[1:1 + n_alternatives], note=note,
                 include=item.default_on)
