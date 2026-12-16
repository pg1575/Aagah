# Regression test plan

Run before every release and after any change to the area in brackets.

1. `cd api && pytest -q`: 60 tests, all must pass.
2. `cd web && npm run build`: type-check and build.
3. Start the server with QA admins (see `qa/README.md`) and run `qa/run_browser_checks.sh`:
   - map_and_plan, map_clicks, map_switch [3D map, plan form]
   - journey [journey check]
   - alerts [warnings, alert centre, status page]
   - safety [family links, check-ins, SOS, message log]
   - admin_reports [admin, roles, reports]
   - csp [security headers, every page]
   - hindi [strings]
   - photos [Commons photos]
4. Live checks in `QA_MASTER_TEST_PLAN.md`.
5. Look at screenshots in `qa-out/` for both themes and the phone size.

Last full run: 17 Dec 2026, all passing (see `FINAL_IMPLEMENTATION_REPORT.md`).
