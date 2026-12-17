# Bug register

| ID | Found | Severity | Area | What happened | Cause | Fix | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| BUG-01 | 16 Dec | S2 | 3D map | White flashes on the owner's Retina Mac | GPU memory pressure; compositing of blur/mask layers over WebGL; and the Mac was running the first build all along (BUG-02) | buffer cap, no MSAA on high DPI, context-loss rebuild, removed backdrop blur/mask, preserveDrawingBuffer, redraw after resize, tooltip kept mounted, flat-map switch, `?debug3d` panel | Fixed; awaiting confirmation on the Mac |
| BUG-02 | 16 Dec | S1 | Local run | No fix ever reached the owner's browser | `cd web` run from inside `api/` failed after every pull, so `web/dist` was never rebuilt | `run-local.sh`; build stamp in the footer | Fixed (8fe7411) |
| BUG-03 | 16 Dec | S2 | PWA | Old app kept after a new build | service worker waited for every tab to close (no skipWaiting/clientsClaim) | skipWaiting + clientsClaim | Fixed (8fe7411) |
| BUG-04 | 16 Dec | S1 | Warnings | One avalanche warning showed four times (original + 3 updates) | CAP msgType/references ignored | lifecycle: replaced/withdrawn/test messages not in force | Fixed (89f0d8b) |
| BUG-05 | 16 Dec | S1 | Warnings | A Cancel or Test message would have shown as an active warning | same | same | Fixed (89f0d8b) |
| BUG-06 | 16 Dec | S3 | Forecast | Occasional 503 for the forecast | single Open-Meteo timeout, no retry | one retry; error type logged | Fixed (8fe7411) |
| BUG-07 | 16 Dec | S3 | Alert centre | A filter switched off came back after typing in search | delayed search used a stale copy of the address | changes start from the current address | Fixed (89f0d8b) |
| BUG-08 | 16 Dec | S2 | All dates | Times from the database shown 5h30m off (e.g. 6:27 pm for 11:57 pm) | SQLite drops UTC offsets; values read back naive | `UTCDateTime` column type | Fixed (ea7d3cf) |
| BUG-09 | 16 Dec | S1 | Check-in | Screen said "your contacts were told" when no email could be sent | status set before sending; send result not kept | count of emails accepted kept; screen says when none went | Fixed (ea7d3cf) |
| BUG-10 | 16 Dec | S2 | SOS | "Emailed 1 contact" when no mail server was set up | send result not checked | SOS returns sent/attempted/not sent/failed; plain message | Fixed (ea7d3cf) |
| BUG-11 | 16 Dec | S3 | Privacy | Phone number and sign-in code written to the server log | dev fallback logged the full number | number masked (code still logged for local testing only) | Fixed (8fe7411) |
| BUG-12 | 16 Dec | S3 | Family link | Links never expired | no expiry column | expiry, renew, view count | Fixed (ea7d3cf) |
| BUG-13 | 17 Dec | S3 | Photos | Commons thumbnails blocked by the new security policy | thumbnails served from thumb.wikimedia.org | host allowed in CSP | Fixed (this release) |
| BUG-16 | 17 Dec | S1 | 3D map | **Root cause of the white flashes and of the map falling back to 2D**: a "does this browser support WebGL" check ran on every render, and every mouse move re-renders. Each check made a new WebGL context; Chrome keeps 16 and kills the oldest, which was the map (102 contexts after 60 hovers) | probe not cached | probe once per page load and release it; regression check `qa/browser/gl_contexts.py` (2 contexts after 300 hovers, none lost) | Fixed |
| BUG-17 | 17 Dec | S2 | Home | Search box and buttons covered the "Week of" readout on shorter windows (e.g. 1280×720) | text centred over an absolutely placed rail | text and rail in normal flow; tighter type on short screens | Fixed |
| BUG-18 | 17 Dec | S2 | Home | India cut off on the right on wide screens; tiny or hidden at 900–1020 px | fixed camera distance and offset | camera fitted to the free area beside the text (view offset), fog tied to distance | Fixed |
| BUG-19 | 17 Dec | S3 | Home | Flat map blocky and overlapping the week controls | 135×129 canvas scaled up, fixed position | drawn sharp at screen resolution as tiles, inside the free area | Fixed |
| BUG-20 | 17 Dec | S3 | Nav | Top menu wrapped onto two lines at 900–1100 px; Journey check and Warnings missing on phones | no nowrap; 5-item phone bar | nowrap and tighter spacing; phone bar below 1024 px with Journey and Warnings | Fixed |
| BUG-21 | 17 Dec | S4 | Places | Photo credits on cards very long ("No machine-readable author provided…", file names) and shown even when the photo failed | raw Commons author field | author names cleaned; short credit on cards, full on place page; hidden when the photo fails | Fixed |
| BUG-22 | 17 Dec | S4 | Home | Thin dark seam under the top bar at 900–1023 px | fractional top-bar height over the WebGL canvas | whole-pixel top bar | Fixed |
| BUG-15 | 17 Dec | S3 | CI | Docker job failed: container name `a` is too short | typo in the workflow | renamed `aagah-ci`; CI green (api, web, docker) | Fixed |
| BUG-14 | 17 Dec | S4 | Admin | No way to reach /admin on a phone | link only in the desktop top bar | link on the account page | Fixed (f99b49c) |

## Open
| ID | Severity | Area | What | Next step |
| --- | --- | --- | --- | --- |
| OPEN-01 | S2 | 3D map | White flashes: root cause found and fixed (BUG-16); confirm on the owner's Mac | owner runs `./run-local.sh`, closes all tabs once, checks; screenshot of `/?debug3d` if seen |
