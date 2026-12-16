# Image sources and licences

## Decision

Aagah shows **photos of places only from Wikimedia Commons**, and only the photo attached to that place's own Wikidata item (property P18). Each photo is shown with its author, licence and a link to its Commons file page. Nothing is downloaded into the repository and no stock photos are used. Images are hotlinked from Wikimedia's thumbnail servers, which Wikimedia permits.

- **Why:** it is the only source that gives a correct photo for each of thousands of specific Indian places, with machine-readable per-file licences.
- **Not used:**
  - Unsplash and Pexels: generic scenes, often the wrong place for a destination, and Pexels is not issuing new API keys (see `DATA_LICENSING_RESEARCH.md`).
  - Google Places photos: terms restrict caching and storage; billing.
  - Google Images: never used, for discovery or anything else.

## Rules in code (`api/aagah_api/images.py`)

1. Accepted licences: CC0, public domain, CC BY, CC BY-SA (any version). Anything marked non-free, unknown or with extra restrictions (personality rights, trademarks) is dropped.
2. Credit shown on every photo: "Photo: {author}, {licence} (linked), Wikimedia Commons"; the photo links to its file page.
3. No photo is better than a wrong one: a place without its own free photo shows none.
4. Thumbnails of 500 px for cards and 1,280 px for the place-page header, both from Wikimedia's standard thumbnail sizes. Lazy loading below the fold, fixed aspect ratios (no layout shift), and the photo hides itself if the image fails to load.

## Asset manifest

The manifest of every usable photo is `api/aagah_api/data/image_licences.json.gz`, written by `data/build/fetch_image_licences.py`. It records file, thumbnail URLs, Commons page, licence, licence URL, author, credit line and retrieval date.

- Size: the Wikidata dump in `aagah.sqlite` lists 7,654 places with a photo, which are 7,543 distinct files.
- At runtime, licences come from this file first, then from the Commons API (cached for 30 days in `image_meta`).
- **Status on 16 Dec 2026:** the first run was in progress and heavily rate-limited (HTTP 429) from this shared sandbox IP. Run it to completion from the production host and ship the file. Its final summary line gives the usable count.

## Bundled non-photo assets

| Asset | Source | Licence |
|---|---|---|
| Mukta font (`web/public/fonts`) | Ek Type, Google Fonts | SIL Open Font License (`OFL-LICENSE.txt`) |
| App icons (`web/public/icons`) | Made for Aagah | Project's own |
| Instamart badge slot | Swiggy's official logo is required after approval | Swiggy brand terms |

## Missing visual assets

- Onboarding illustrations (preparation, journey monitoring, family sharing, emergency readiness): not made. Use simple in-house SVG illustrations rather than stock photos.
- Safety education images (fog, flood, mountain roads): not made. Commons has suitable files, but choose them by hand and record each in a manifest with its licence.
- The official Instamart logo, after Swiggy approval.
