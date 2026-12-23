# Packaging screenshots

Each PNG below shows real output of a command from the packaging pack, run offline on the authoring machine. **No tenant was involved**: no Microsoft 365 tenant, Power Platform environment or SharePoint site was contacted, and nothing was installed, imported or published. All inputs are synthetic: the deployment settings files use the fictitious Contoso values of `tests/test_deployment_settings.py` (contoso.com domain, made-up GUIDs), and the solution checker inputs are the synthetic fixtures in `tests/fixtures/solution-checker/`, not output of the real solution checker. No real tenant identifier or secret is visible.

How they were made: `python3 tools/render_packaging_screens.py --out <folder>` runs each command, captures its output and exit code, and writes one static HTML page per screenshot (the overview page is built from `docs/packaging-inventory.md` and from the test suites it runs). The pages were opened in headless Chromium through Playwright at a width of 1200 CSS pixels and captured as full-page PNG files. In the commands shown, `work/` is the temporary folder of that run and `<repo>/` the repository checkout. Each image was opened and checked for clipping, overflow and legibility after capture.

| File | What it shows |
|---|---|
| `01-packaging-overview.png` | Packaging overview: counts of the status markers ships, spec-only, owner-export-needed, generated never imported and experimental, counted from the tables in `docs/packaging-inventory.md` section 3, per inventory section; the state-of-pack statements of section 1; and the result line and exit code of every offline test suite, run while the page was rendered |
| `02-deployment-settings-pass.png` | `tools/deployment_settings.py check --strict` on a synthetic, fully filled SharePoint settings file: `PASSED: 0 error(s), 0 warning(s)`, exit code 0 |
| `03-deployment-settings-fail.png` | The same check on a synthetic file with four deliberate defects (renamed key `displayname`, group spelled `EELP Hr`, an `example.com` Finance mailbox, a non-numeric retention value): six errors, `FAILED`, exit code 1 |
| `04-checker-gate-pass-synthetic.png` | `tools/solution_checker_gate.py` on the SYNTHETIC fixture `synthetic-pass.sarif`: `PASSED`, exit code 0. Solution checker was not run |
| `05-checker-gate-fail-synthetic.png` | The gate on the SYNTHETIC fixture `synthetic-fail-critical.sarif`: one Critical finding, `FAILED`, exit code 1 |
| `06-deployment-guard-install-dry-run.png` | `tools/deployment_guard.py install` without `--apply` on the synthetic settings file: preflight facts and warnings (no `pwsh` or `pac` on the authoring machine), the 15-step install plan with every command line, and `DRY RUN: nothing was executed`, exit code 0 |
| `07-demo-reset-dry-run.png` | `tools/demo_reset.py` without `--apply` for the synthetic demo target `Contoso EELP Demo` and `/sites/EELP-Demo`: the 9-step reset plan (flows off, CSV backup and recycle bin, reseed, permissions, flows on) and `DRY RUN`, exit code 0 |
| `08-demo-reset-refuses-production.png` | `tools/demo_reset.py --apply --confirm "RESET Contoso EELP Production"` against a synthetic production target: refused in preflight (production word in the environment name, ambiguous site name), `Nothing was executed`, exit code 1 |

Regenerate after a change to the pack: run the script, capture the pages again with a headless browser, and replace the files. `tests/test_packaging_docs.py` checks that every PNG here is a real PNG file and is described in this table.
