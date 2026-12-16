"""A small, made-up catalogue for the local Instamart stand-in.

Every brand here is invented ("Demo..."). Prices are rough Indian retail prices so the demo looks
realistic. A few items are deliberately out of stock or quantity-capped, and one electrolyte drink
shows up in ORS searches without being ORS, so the matching rules can be seen working.
"""

# (productId, brand, displayName, keywords, [(variant, mrp, offer, in_stock, max_qty, rating, count)])
PRODUCTS = [
    ('p_ors_sachet', 'DemoCare', 'DemoCare ORS Powder, WHO formula, Orange', 'ors oral rehydration salts electrolyte',
     [('21 g x 10 sachets', 220, 199, True, 5, '4.5', '2.1k'), ('21 g x 25 sachets', 520, 465, True, 3, '4.6', '860')]),
    ('p_ors_tetra', 'DemoCare', 'DemoCare ORS Ready to Use, WHO formula, Apple', 'ors oral rehydration electrolyte',
     [('200 ml x 4', 160, 152, True, 6, '4.2', '540')]),
    ('p_electro_drink', 'DemoFizz', 'DemoFizz Electrolyte Energy Drink, Lemon', 'ors rehydration electrolyte',
     [('500 ml', 60, 55, True, 10, '4.0', '3.4k')]),
    ('p_bandage', 'DemoCare', 'DemoCare Adhesive Bandage Strips, Washproof', 'bandage strips first aid plaster',
     [('Pack of 100', 120, 99, True, 5, '4.4', '1.2k'), ('Pack of 20', 35, 32, True, 10, '4.3', '700')]),
    ('p_antiseptic', 'DemoCare', 'DemoCare Antiseptic Liquid', 'antiseptic liquid first aid wound',
     [('125 ml', 95, 89, True, 5, '4.5', '2.9k'), ('250 ml', 170, 155, True, 5, '4.5', '1.1k')]),
    ('p_sanitizer', 'DemoCare', 'DemoCare Hand Sanitizer, 70% Alcohol', 'hand sanitizer sanitiser',
     [('100 ml', 60, 55, True, 10, '4.3', '5.0k'), ('500 ml', 210, 189, True, 4, '4.4', '1.6k')]),
    ('p_poncho', 'DemoOutdoor', 'DemoOutdoor Rain Poncho, Free Size', 'raincoat rain poncho monsoon',
     [('1 unit', 499, 349, True, 5, '4.1', '410')]),
    ('p_raincoat', 'DemoOutdoor', 'DemoOutdoor Raincoat with Pants', 'raincoat rain suit monsoon',
     [('Size L', 1299, 999, True, 3, '4.2', '220'), ('Size XL', 1299, 999, False, 3, '4.2', '220')]),
    ('p_pouch', 'DemoOutdoor', 'DemoOutdoor Waterproof Phone Pouch', 'waterproof phone pouch mobile cover',
     [('1 unit', 249, 199, True, 4, '4.0', '1.3k')]),
    ('p_drybag', 'DemoOutdoor', 'DemoOutdoor Waterproof Dry Bag', 'waterproof dry bag',
     [('10 L', 599, 449, True, 3, '4.3', '300')]),
    ('p_repellent_cream', 'DemoHome', 'DemoHome Mosquito Repellent Cream', 'mosquito repellent cream',
     [('50 g', 85, 80, True, 6, '4.4', '4.4k')]),
    ('p_repellent_rollon', 'DemoHome', 'DemoHome Mosquito Repellent Roll-on', 'mosquito repellent roll on',
     [('8 ml', 99, 95, True, 6, '4.1', '900')]),
    ('p_torch', 'DemoPower', 'DemoPower LED Torch, Rechargeable', 'torch flashlight led',
     [('1 unit', 399, 329, True, 3, '4.2', '760')]),
    ('p_minitorch', 'DemoPower', 'DemoPower Mini Torch', 'torch flashlight',
     [('1 unit', 199, 179, False, 3, '3.9', '310')]),
    ('p_powerbank', 'DemoPower', 'DemoPower Power Bank 10000 mAh', 'power bank charger',
     [('1 unit', 1299, 899, True, 2, '4.3', '2.2k')]),
    ('p_powerbank20', 'DemoPower', 'DemoPower Power Bank 20000 mAh', 'power bank charger',
     [('1 unit', 1999, 1399, True, 2, '4.4', '1.0k')]),
    ('p_sunscreen50', 'DemoCare', 'DemoCare Sunscreen SPF 50 PA++++', 'sunscreen sun cream spf',
     [('50 g', 399, 349, True, 4, '4.4', '3.0k')]),
    ('p_sunscreen30', 'DemoCare', 'DemoCare Sunscreen SPF 30', 'sunscreen sun cream spf',
     [('50 g', 299, 269, True, 4, '4.2', '1.4k')]),
    ('p_lipbalm', 'DemoCare', 'DemoCare Lip Balm SPF 15', 'lip balm',
     [('4.5 g', 150, 135, True, 6, '4.3', '2.5k')]),
    ('p_thermal', 'DemoWear', 'DemoWear Thermal Inner Wear Set, Unisex', 'thermal inner wear winter',
     [('Size S', 799, 599, True, 3, '4.0', '380'), ('Size M', 799, 599, True, 3, '4.0', '380'),
      ('Size L', 799, 599, True, 3, '4.0', '380'), ('Size XL', 799, 599, True, 3, '4.0', '380')]),
    ('p_cap', 'DemoWear', 'DemoWear Sun Cap, Free Size', 'sun cap hat',
     [('1 unit', 299, 249, True, 5, '4.1', '600')]),
    ('p_water1l', 'DemoAqua', 'DemoAqua Packaged Drinking Water', 'packaged drinking water bottle',
     [('1 L', 20, 20, True, 12, '4.5', '9.8k'), ('1 L x 12', 240, 216, True, 4, '4.6', '3.1k'),
      ('500 ml x 24', 240, 228, True, 4, '4.5', '1.2k')]),
    ('p_waterjar', 'DemoAqua', 'DemoAqua Packaged Drinking Water Jar', 'packaged drinking water can jar',
     [('20 L', 90, 90, True, 2, '4.2', '700')]),
    ('p_sparkling', 'DemoAqua', 'DemoAqua Sparkling Water', 'sparkling water soda',
     [('300 ml', 60, 60, True, 10, '4.0', '200')]),
    ('p_wipes', 'DemoCare', 'DemoCare Wet Wipes, Fragrance Free', 'wet wipes baby',
     [('Pack of 72', 199, 149, True, 6, '4.4', '2.0k')]),
]

ADDRESSES = [
    {'id': 'addr_home', 'addressLine': '12, 3rd Cross, Indiranagar, Bengaluru 560038', 'phoneNumber': '98xxxxxx10',
     'addressCategory': 'Home', 'addressTag': 'Home', 'serviceable': True},
    {'id': 'addr_work', 'addressLine': '4th Floor, MG Road, Bengaluru 560001', 'phoneNumber': '98xxxxxx10',
     'addressCategory': 'Work', 'addressTag': 'Office', 'serviceable': True},
    {'id': 'addr_camp', 'addressLine': 'Base camp, Kaza, Lahaul and Spiti 172114', 'phoneNumber': '98xxxxxx10',
     'addressCategory': 'Other', 'addressTag': 'Trek base', 'serviceable': False},
]


def variations():
    """Yield (product, variation) dicts in the shape search_products returns."""
    for pid, brand, name, keywords, vars_ in PRODUCTS:
        product = {'productId': pid, 'parentProductId': pid, 'brand': brand, 'displayName': name,
                   'keywords': keywords}
        out = []
        for k, (qty, mrp, offer, stock, maxq, rv, rc) in enumerate(vars_):
            out.append({'spinId': f'{pid}_v{k}', 'skuId': f'sku_{pid}_{k}', 'quantityDescription': qty,
                        'displayName': name, 'brandName': brand,
                        'price': {'mrp': mrp, 'offerPrice': offer}, 'isInStockAndAvailable': stock,
                        'rating': {'value': rv, 'count': rc}, 'sla': {'value': '12', 'unit': 'MINS'},
                        'maxQuantity': maxq, 'maxQuantityMessage': f'You can add up to {maxq} of this item.'})
        product['variations'] = out
        yield product
