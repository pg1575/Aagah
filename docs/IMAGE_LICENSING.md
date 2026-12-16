# Place photos and their licences

## Source
Only Wikimedia Commons. Each place's Wikidata item names its main photo (property P18). Aagah never takes
photos from search engines, travel sites or social media, and never uses a photo whose licence it has not read.

## Rule (enforced in `api/aagah_api/images.py`)
A photo is shown only when, from the Commons API (`prop=imageinfo`, `extmetadata`):
- the licence (`LicenseShortName`) is public domain, CC0, CC BY or CC BY-SA (any version);
- it is not NC (non-commercial) or ND (no derivatives);
- the file lists no extra restrictions (`Restrictions`, e.g. trademark or personality rights);
- Commons returned the file page and a thumbnail address.

Anything else is refused and recorded with the reason. GFDL-only and Free Art Licence files are refused too:
they are free, but their attribution terms are awkward for small thumbnails, so Aagah plays safe.

## Credit
Every photo is shown with "Photo: author, licence, via Wikimedia Commons". On place pages the author links to
the Commons file page and the licence links to its text. Place cards (where the card itself is a link) carry
the same credit as text; the place page carries the links. Images are loaded from `upload.wikimedia.org`
thumbnails, as Wikimedia allows, with `referrerPolicy=no-referrer`.

## Manifest
`GET /api/images/manifest` lists every photo shown (file, author, licence, licence link, Commons page, when
checked) and every photo refused with the reason. `python -m aagah_api.images --manifest` prints the same.
Licences are checked again after 30 days. A lookup that fails (network, rate limit) stores nothing and is
retried; the page simply shows no photo meanwhile.

## Checked on 17 Dec 2026
First live run against Commons (Agra area): 15 photos shown (CC BY-SA 3.0 ×7, CC BY-SA 4.0 ×5, CC BY 3.0,
CC BY 2.0, CC BY-SA 2.0) and 2 refused (FAL, GFDL 1.2). Wikimedia rate-limits busy shared networks; a
production server should send a descriptive User-Agent (it does) and keep the 30-day cache.
