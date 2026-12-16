"""Turn trip signals into a kit of over-the-counter essentials, each with a reason.

Rules:
- Nothing that needs a prescription. Medicines beyond ORS and first-aid basics are left to the
  traveller's doctor, and the kit says so.
- ORS means the WHO formula. Since FSSAI's order of 14 October 2025 only WHO-formula products may
  carry "ORS" in their name, so matching requires the word "ORS", screens out energy and juice
  drinks as a second check, and prefers sachets, which travel better.
- Quantities are packing suggestions the traveller can change, not medical doses.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from typing import Any

TripSignals = Any   # anything with .people, .days, .flags, .notes, .seniors

NEVER = [r'\btablets?\b', r'\bcapsules?\b', r'\bsyrup\b', r'\binjection\b', r'\bantibiotic']


@dataclass
class KitItem:
    key: str
    name: str
    why: str
    query: str
    group: str
    must: list[str]                       # regexes that must all match (case-insensitive)
    exclude: list[str] = field(default_factory=list)
    prefer: list[str] = field(default_factory=list)
    quantity: int = 1                     # packs of the chosen product
    litres_needed: float | None = None    # for water: litres to cover, quantity set at matching time
    caution: str | None = None
    default_on: bool = True               # sized items start unticked so the traveller picks a size

    def all_excludes(self) -> list[str]:
        return self.exclude + NEVER


@dataclass
class Kit:
    items: list[KitItem]
    notes: list[str]
    advice: list[str]


def _packs(people: int) -> int:
    return 1 if people <= 4 else 2


def build_kit(s: TripSignals) -> Kit:
    p = s.people
    items = [
        KitItem('ors', 'ORS sachets (WHO formula)', 'Replaces fluids lost to heat, vomiting or diarrhoea, the most '
                'common travel illnesses.', 'ORS', 'Health', must=[r'\bors\b'],
                exclude=[r'\benergy\b', r'\bjuice\b', r'\bfizz', r'\bsoda\b'],
                prefer=[r'\bsachets?\b', r'\bpowder\b', r'\bwho\b'],
                quantity=_packs(p) + (1 if 'heat' in s.flags else 0)),
        KitItem('bandage', 'Adhesive bandage strips', 'For cuts and blisters on walks and treks.',
                'bandage strips', 'Health', must=[r'\bbandage']),
        KitItem('antiseptic', 'Antiseptic liquid', 'To clean wounds before covering them.',
                'antiseptic liquid', 'Health', must=[r'\bantiseptic\b']),
        KitItem('sanitiser', 'Hand sanitiser', 'Clean hands where there is no soap and water.',
                'hand sanitizer', 'Basics', must=[r'saniti[sz]er']),
    ]
    if 'rain' in s.flags:
        items += [
            KitItem('poncho', 'Rain poncho or raincoat', 'Rain is common here in your travel week.',
                    'raincoat', 'Rain', must=[r'(rain\s?coat|poncho)'], prefer=[r'free\s?size', r'poncho'],
                    quantity=p, caution='Check the size before you order.'),
            KitItem('pouch', 'Waterproof phone pouch', 'Keeps your phone working for maps and alerts in rain.',
                    'waterproof phone pouch', 'Rain', must=[r'waterproof'], prefer=[r'\bpouch\b'],
                    quantity=min(p, 4)),
            KitItem('repellent', 'Mosquito repellent', 'Mosquito-borne illnesses such as dengue rise in the rainy season.',
                    'mosquito repellent cream', 'Rain', must=[r'(repellent|mosquito)']),
            KitItem('torch', 'Torch', 'Storms often bring power cuts, especially in the hills.',
                    'torch', 'Rain', must=[r'\btorch\b']),
            KitItem('powerbank', 'Power bank', 'Keeps your phone charged when power is out.',
                    'power bank', 'Rain', must=[r'power\s?bank']),
        ]
    if 'altitude' in s.flags or 'cold' in s.flags:
        items += [
            KitItem('sunscreen', 'Sunscreen, SPF 50', 'Sunlight is much stronger at high altitude.',
                    'sunscreen spf 50', 'Altitude', must=[r'\bsunscreen\b'], prefer=[r'spf\s?50']),
            KitItem('lipbalm', 'Lip balm', 'Dry, cold air cracks lips quickly up high.',
                    'lip balm', 'Altitude', must=[r'\blip\b']),
            KitItem('thermal', 'Thermal inner wear', 'Nights are cold at altitude, even in summer.',
                    'thermal inner wear', 'Altitude', must=[r'\bthermal\b'], quantity=1, default_on=False,
                    caution='Sizes vary. Pick the right size for each person, then tick to add.'),
        ]
    if 'cold' in s.flags and 'altitude' not in s.flags:   # cold plains nights: warm layers, not sun kit
        items = [i for i in items if i.key not in ('sunscreen',)]
        for i in items:
            if i.group == 'Altitude':
                i.group = 'Cold'
                if i.key == 'thermal':
                    i.why = 'Nights here often fall to 5 °C or below in your travel week.'
    if 'heat' in s.flags:
        items.append(KitItem('cap', 'Sun cap', 'Shade for your head in the hot months.', 'sun cap', 'Heat',
                             must=[r'\bcap\b'], exclude=[r'\bcapsules?\b'], quantity=p))
    if 'road' in s.flags:
        litres = 2.0 * p * s.days
        items.append(KitItem('water', 'Packaged drinking water', f'About {litres:.0f} litres for {p} '
                             f'{"person" if p == 1 else "people"} over {s.days} '
                             f'{"day" if s.days == 1 else "days"} on the road.',
                             'packaged drinking water', 'Road trip', must=[r'\bwater\b'],
                             exclude=[r'\bflavou?red\b', r'\bsparkling\b', r'\btonic\b', r'\bjar\b', r'\bcans?\b'],
                             prefer=[r'\bx\s?\d+', r'\bpack\b'], litres_needed=litres))
    if 'children' in s.flags:
        items.append(KitItem('wipes', 'Wet wipes', 'Quick clean-ups for children on the move.', 'wet wipes',
                             'Basics', must=[r'\bwipes\b']))

    advice = ['Medicines that need a prescription are not part of the kit. Ask your doctor what to carry.']
    if s.seniors:
        advice.append('Carry enough of any regular medicines for the whole trip, plus a few spare days, '
                      'in your hand luggage.')
    if 'altitude' in s.flags:
        advice.append('Altitude-sickness medicine needs a prescription. Ask your doctor before you go, '
                      'and plan rest days to acclimatise.')
    if 'children' in s.flags:
        advice.append("For children's medicines and ORS amounts, follow your paediatrician's advice.")
    return Kit(items=items, notes=list(s.notes), advice=advice)


def water_units(litres_needed: float, litres_per_unit: float | None, max_quantity: int | None) -> int:
    if not litres_per_unit:
        return 1
    n = max(1, math.ceil(litres_needed / litres_per_unit))
    return min(n, max_quantity) if max_quantity else n
