# Platform limitations (PWA, Android, iOS)

Aagah is a PWA, plus a Trusted Web Activity (TWA) wrapper for the Play Store. A web app cannot do everything a native app can. These limits are stated in the app where they matter.

| Capability | Android Chrome / TWA | iOS Safari (installed to Home Screen) | Desktop browsers |
|---|---|---|---|
| Install | Yes (TWA from Play, or "Install app") | Yes, from Share → Add to Home Screen | Chrome and Edge yes; Firefox no |
| Offline trip pack (service worker cache) | Yes | Yes; Safari may clear storage after weeks without use | Yes |
| Push notifications | Yes, after permission (Android 13+ asks) | Only when installed to the Home Screen, iOS 16.4 or later | Yes (not Safari before 16) |
| Background location while the app is closed | **No** (web) | **No** | No |
| Background timers (check-in countdown on the phone) | Not reliable | Not reliable | Not reliable |
| Check-in escalation | **On the server**, so it works even if the phone is off or the app is closed | Same | Same |
| Calling 112 | `tel:` opens the dialler | Same | Usually nothing, or a calling app |
| SMS with a prefilled body | `sms:` works | Should work (body syntax differs between iOS versions; `sms:?&body=` is used; not tested on a device here) | No |
| Geolocation | Needs permission; can be denied or approximate | Same | Same |
| Battery saver | May delay push | May delay push | — |

## Consequences built into the design

- **Check-ins:** escalation runs on the server, so a dead phone still leads to contacts being told after the grace period.
- **No background tracking:** the app does not claim live tracking. Family sees the plan and check-in status, and the location shared when a check-in started.
- **SOS:** says "Opens your phone's dialler" and keeps the last known location with its time for when GPS fails.

## When to go native

A native wrapper (Capacitor) is needed only if background location sharing during a trip becomes a requirement. It would need foreground-service consent on Android and "Always" location permission on iOS, with app-store review. Until then, the PWA plus TWA is the right size.

## Device test checklist (manual, each release)

1. Install from Play (TWA) and from Safari; open offline after saving a trip pack.
2. Allow push; start a 1-hour check-in with a 0-minute grace period, lock the phone and wait: the reminder push arrives, and contacts get the "missed check-in" email.
3. SOS: deny location, then allow it; check "last known" after switching GPS off; tap 112 (cancel before connecting); send SMS.
4. Battery saver on: note the push delay.
5. Deep link: open a family link from WhatsApp; it opens in the app (TWA) or in the browser.
6. Update: deploy a new build; the app updates on its next start (the service worker updates immediately).
