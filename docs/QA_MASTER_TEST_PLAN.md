# QA master test plan

## Scope
Every feature in `EXISTING_FEATURES.md`, in English and Hindi, light and dark themes, on a desktop browser
(1280×900) and a phone (390×844). Safety features (warnings, journey check, check-ins, SOS, family links) are
held to a higher bar: a wrong or missing result there can put someone in danger.

## Layers
| Layer | Tool | Where | When |
| --- | --- | --- | --- |
| Unit and API | pytest, live services replaced by recorded responses | `api/tests` (60 tests) | every commit (CI) |
| Type-check and build | `tsc -b && vite build` | `web/` | every commit (CI) |
| Secrets | grep of the built app for keys | CI | every commit |
| Container | Docker build + health check | CI | every push to main |
| Browser | Playwright scripts against a running server | `qa/browser` (10 scripts, ~200 checks) | before each release, after UI changes |
| Live sources | manual runs against SACHET, Open-Meteo, OSRM, Commons | this plan, §Live checks | before each release |
| Device | owner's Mac (Chrome, Safari), one Android phone (Chrome, installed app) | manual | before each release |

## Safety rules every test must respect
- A place with no warning is never called safe. Screens say "no warning found", plus what was not checked.
- Official severity is shown exactly as issued; Aagah's colour group sits beside it.
- Replaced, withdrawn and drill/test warnings are never shown as in force.
- Traveller reports are labelled not official and never change a risk level.
- Messages report what really happened (sent, accepted, failed, not sent) and never claim delivery.
- Buttons either work or are not shown. Nothing is faked when an integration is missing.

## Live checks (manual, each release)
1. `/status`: SACHET, Open-Meteo, OSRM and Commons show "Working" after a page that uses each.
2. `/alerts?tab=history&status=updated`: at least one chain opens and shows earlier/later messages.
3. `/journey` New Delhi → Manali for tomorrow 07:00: stretches, arrival times, forecast source and time shown.
4. `/p/Q9141` (Taj Mahal): photo with author and licence links, or no photo if Commons is unreachable.
5. On a phone: SOS shows location with time; "Copy message" works; 112 opens the dialler.

## Entry and exit
Entry: CI green. Exit: all browser scripts pass, live checks done, no open bug of severity S1 or S2 in
`BUG_REGISTER.md`, release sign-off filled in (`RELEASE_SIGN_OFF.md`).

## Severity
S1: could mislead someone about danger or stop them getting help (wrong warning status, SOS broken, check-in
not escalating). S2: a main feature broken. S3: a feature partly wrong, with a workaround. S4: cosmetic.
