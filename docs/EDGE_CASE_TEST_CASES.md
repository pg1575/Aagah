# Edge cases

✓ = automated (test name or browser script), M = manual.

## Warnings
| Case | Expected | Check |
| --- | --- | --- |
| Update message references an earlier one | earlier shows "Replaced", newer is in force; chain both ways | ✓ test_lifecycle_update_cancel_expire_exercise; live chain seen 16 Dec |
| Cancel message | referenced warning "Withdrawn"; the Cancel itself never in force | ✓ same |
| CAP status Exercise/Test | never shown as a warning; only under "Drill or test" in history | ✓ test_live_list_hides…, test_history_filters_and_counts |
| Expired warning | "Expired" in history, not in force | ✓ |
| Same message recorded twice | no change | ✓ |
| Update lowers severity | old row keeps its original severity | ✓ |
| Message references itself | ignored | ✓ (guard in code) |
| SACHET feed down | live list keeps last good data; `/status` shows the failure | ✓ test_source_health_is_recorded; M |
| Unknown warning id | 404 with a plain message, page shows error not crash | ✓ alerts.py |
| Filters typed fast / toggled quickly | URL and list stay in step | ✓ alerts.py (race fixed, BUG-07) |

## Journey check
| Case | Expected | Check |
| --- | --- | --- |
| Same origin and destination | 400 with message | ✓ test_journey |
| Departure in the past | 400 | ✓ |
| Routing service down | 503 "no route", nothing invented | ✓ |
| Beyond 16-day forecast | stretch says forecast not available; climate and warnings only | ✓ |
| No warning on the route | "no hazard found", never "safe"; "not checked" list shown | ✓ |
| Traveller report near route | listed separately, not counted in level | ✓ test_report_flow…; M |

## Check-ins and SOS
| Case | Expected | Check |
| --- | --- | --- |
| Due time passes | traveller reminded; contacts not yet told | ✓ |
| Grace period passes | contacts emailed; screen says how many were really emailed | ✓ |
| Check in during grace period | nobody told | ✓ |
| No mail server | status "not sent", screen says so plainly | ✓ |
| No push subscription | log says "notifications are off" | ✓ |
| Check in twice | harmless | ✓ |
| GPS off on SOS | last known location with its time; message says it may be out of date | ✓ safety.py |
| GPS never had a fix | message says location unknown; 112 still works | M |
| Clipboard blocked | text box can be selected and copied by hand | M |

## Family links
| Case | Expected | Check |
| --- | --- | --- |
| Expired | 410 "has expired, ask for a new one"; owner sees "expired" | ✓ |
| Renewed | old link 404 at once; views reset | ✓ |
| Turned off | 404 | ✓ |
| Family view | no contacts, no view counts, no token | ✓ |

## Reports and admin
| Case | Expected | Check |
| --- | --- | --- |
| Phone number or email in text | removed before storing | ✓ |
| Unknown kind, tiny "other" text, outside India | 400/422 | ✓ |
| Six reports in an hour | 429 | ✓ |
| Reject without reason | 400 | ✓ |
| Moderator opens users/audit | 403 | ✓ |
| Only admin removes own role | refused | ✓ |
| Not signed in | 401 | ✓ |

## Photos
| Case | Expected | Check |
| --- | --- | --- |
| NC/ND/GFDL/FAL licence | not shown, reason recorded | ✓ |
| Extra restrictions (trademark) | not shown | ✓ |
| Commons rate limit / down | no photo now, retried later, not stored as refusal | ✓ |
| Thumbnail fails to load | image hidden, no broken icon | M (onError) |

## Map
| Case | Expected | Check |
| --- | --- | --- |
| Graphics context lost | map rebuilds; after 4 losses flat map | ✓ map_and_plan.py |
| Window resized | picture redrawn at once (no blank frame) | code; M on Mac |
| Person prefers flat map | choice remembered on that device | ✓ map_switch.py |
| No WebGL | flat map | ✓ (earlier session) |
