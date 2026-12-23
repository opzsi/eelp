# EELP solution strategy, versioning and solution checker gate

Applies to release 1.3.0.0. This document decides how EELP is packaged as a Power Platform solution, how versions are numbered, and which solution checker result a package needs before it may be imported into a client environment. The install, upgrade and rollback steps that use these rules are in `docs/packaging-deployment-runbook.md`.

## 1. State in this run

- **Solution checker was not run** against a real solution or a real tenant in this run. The gate in section 5 was tested only against synthetic fixtures (`tests/fixtures/solution-checker/`).
- **No managed solution was exported.** A managed SharePoint-variant solution that carries the app, the 13 flows, the 26 environment variable definitions and the 3 connection references is owner-export-needed (`docs/packaging-inventory.md` section 8).
- `dist/EELP-Flows-SharePoint_1_3_0_0.zip` is a generated **unmanaged** solution `EELPFlowsSharePoint` 1.3.0.0 with the 13 SharePoint flows, 3 connection references and 26 environment variables, without the app (`dist/README.md`). It has never been imported into a tenant and never been through solution checker.
- The Dataverse solution source `dataverse/solution/` (unmanaged `EELPCore` 1.3.0.0) has never been packed with `pac solution pack` or imported. Dataverse variant: experimental, excluded from release claims until a runtime smoke test passes.
- The command lines below follow the Power Platform CLI reference (`pac solution`, `pac admin`). They were not executed here. Parameter names change between CLI versions; confirm each one with `pac solution help` or `pac admin help` on the installed version before the first use.

## 2. Managed and unmanaged

| Environment | Solution type | Why |
|---|---|---|
| Owner development environment (where EELP is built in Studio and the flows are edited) | Unmanaged EELP solution | The only place where components are changed. The source of every export. |
| Client test environment | Managed EELP solution | Proves the managed package installs cleanly, with the client's connections and values, before production. |
| Client production environment | Managed EELP solution | Components cannot be edited in place, an upgrade replaces them as one unit, and the solution can be removed as one unit. |
| Pilot without a managed export (today's SharePoint state) | Unmanaged `EELPFlowsSharePoint` from `dist/` (or the flows imported by hand from `flow/`); the app built in Studio | The only option until the owner exports a managed package. Treat the environment as a development-type environment: record every change, because an unmanaged import cannot be removed as one unit. |

The EELP solution has one unique name per data source, and `tools/deployment_guard.py` checks it in every package (`SOLUTIONS`): **`EELPFlowsSharePoint`** for the SharePoint variant (the name of the generated solution in `dist/`, `tools/build_package.py`) and **`EELPCore`** for the Dataverse variant (`dataverse/solution/`). An upgrade only replaces a solution with the same unique name and publisher, so the owner's managed SharePoint export keeps the name `EELPFlowsSharePoint`: import the `dist/` solution into the development environment, add the app built in Studio to it, then export. `docs/flow-deployment-guide.md` section 1 still names `EELPCore` for the flows; for the SharePoint variant read it as the EELP solution of this section.

Rules:

1. Never edit a managed component in a client environment. A change made there creates an unmanaged layer on top of the managed one, and later upgrades do not override it. If it happened, the troubleshooting guide (`docs/packaging-troubleshooting.md`, symptom "Upgrade imported but the old behaviour stays") shows how to find and remove the layer.
2. Never import an unmanaged package into an environment that holds the managed EELP solution. `tools/deployment_guard.py` refuses this combination.
3. Export both forms from the development environment for every release: the managed zip ships to the client; the unmanaged zip is kept by the owner as the rebuild source.
4. Environment variable current values and connections are never part of the package. They come from the client's deployment settings file (`pac solution import --settings-file`), so the same managed zip installs into every client.
5. SharePoint lists, the library, groups and permissions are not solution components. They are applied by `scripts/Deploy-EELP.ps1` and `scripts/Set-EELPSecurity.ps1` from `template/`. Deleting or replacing the solution does not touch SharePoint data.
6. Deleting a managed solution deletes its components. For the SharePoint variant this removes the app, the flows, the environment variables and the connection references, not the list data. For the Dataverse variant it deletes the EELP tables and every row in them; the guard therefore refuses `delete-and-reimport-managed` on Dataverse.

The publisher is `eelp` with prefix `eelp` and option value prefix 10000 (`tools/schema.py`). Keep the same publisher for every release: an upgrade only replaces a solution of the same unique name and publisher.

## 3. Versioning

The solution version has four parts. Microsoft names them major.minor.build.revision; EELP uses them as **major.minor.patch.build**.

| Part | Bump when | Examples from this repository |
|---|---|---|
| Major | A change that an installed client cannot take without a migration or a manual decision: a list, column or environment variable renamed or removed, a column type change, a data source change, a security model change that removes access. Needs `--allow-major` in the guard and release notes with the migration. | Release 1.0 to 1.2 changed column types and choice values (`scripts/Update-EELPRelease.ps1`); under these rules that would have been a major bump. |
| Minor | Additive, backward compatible: a new list, column, flow, screen or environment variable; changed flow logic that keeps the same inputs. | Release 1.3.0.0: new list Document Acknowledgements, decisions on the Approval Queue instead of Microsoft Approvals. |
| Patch | A fix without schema change: flow expression fix, formula fix, text change. | A corrected flow condition. |
| Build | A new export of the same release without a functional change, for example a re-export after a failed import or a solution checker fix in metadata only. | 1.3.0.1 |

Rules:

- **Single source.** `SOLUTION_VERSION` in `tools/schema.py` is the release. `tools/build.py` writes it into `dataverse/solution/Other/Solution.xml`, `template/eelp-plan.json` and the app specification (Administration screen). The deployment settings file carries the same value in `release`; the checker refuses any other value.
- **Solution version in the development environment.** Set it before the export, to the value of `SOLUTION_VERSION` (build part may be higher): `pac solution online-version --environment <dev-environment-url> --solution-name EELPCore --solution-version <major.minor.patch.build>`, or Solution, Settings, Version in the maker portal.
- **Release tag.** Tag the repository commit that produced the export as `v<major>.<minor>.<patch>` (for example `v1.3.0`). A build-only re-export keeps the tag of its release and is recorded in the release record (section 6). The guard accepts a package whose major.minor.patch equals `SOLUTION_VERSION`, whatever the build part.
- **Monotonic.** Every package imported into a client environment has a higher version than the one installed. A lower version is a rollback (runbook section 7), never an upgrade.
- **Release 1.2 baseline.** The repository has no git tags yet. Release 1.2.0.0 is the last commit with `SOLUTION_VERSION = "1.2.0.0"`: `439f554` ("EELP release 1.2: child flow wiring audit and fix"). It is the oldest release with an upgrade path: a site that still runs release 1.0 goes through `scripts/Update-EELPRelease.ps1` first. The owner can mark the baseline with `git tag v1.2.0 439f554` and `git tag v1.3.0 <release 1.3 commit>`; no tag was created in this run.
- Release 1.2 was never exported as a solution package, so rolling back to it uses the `previous-definitions` strategy (flow definitions from commit `439f554`), not a package.

## 4. Building a release package (owner)

Run in the owner's development environment, after the acceptance tests of the release passed there. Values in angle brackets are filled per run; nothing here contains a tenant value.

```
pac auth create --name eelp-dev --environment <dev-environment-url>
pac solution online-version --environment <dev-environment-url> --solution-name EELPFlowsSharePoint --solution-version 1.3.0.0
pac solution export --environment <dev-environment-url> --name EELPFlowsSharePoint --path ./release/1.3.0.0/EELPFlowsSharePoint_1_3_0_0.zip
pac solution export --environment <dev-environment-url> --name EELPFlowsSharePoint --path ./release/1.3.0.0/EELPFlowsSharePoint_1_3_0_0_managed.zip --managed
pac solution create-settings --solution-zip ./release/1.3.0.0/EELPFlowsSharePoint_1_3_0_0_managed.zip --settings-file ./release/1.3.0.0/pac-settings.reference.json
```

For the Dataverse variant use `EELPCore` in place of `EELPFlowsSharePoint`. Older CLI versions name the `pac auth create` parameter `--url` instead of `--environment`. Keep `./release/` outside the repository. `pac solution create-settings` lists the variables and references the package expects; compare its names with `flow/environment-variables.json` before the package leaves the owner (26 variables and 3 references for the SharePoint variant).

## 5. Solution checker gate

### 5.1 Running the checker

Run it on the zip that will be imported: the managed zip once it exists; until then the unmanaged `dist/` zip, before its first import into a test environment:

```
pac solution check --path ./release/1.3.0.0/EELPFlowsSharePoint_1_3_0_0_managed.zip --outputDirectory ./release/1.3.0.0/checker --geo <geo>
```

`--geo` is the geography of the checker service (the region of the environment). `pac solution check` uses the solution checker rule set by default, which is the rule set that Managed Environments enforcement uses. The command writes a zip that contains a SARIF file into the output directory. The checker in Power Apps (Solutions, select the EELP solution, Solution checker, Run, then View results and Download) is an alternative; if its download is a workbook, save the results sheet as CSV UTF-8.

The canvas app also has App checker in Studio (`docs/studio-build-checklist.md` step 13). App checker results are not part of this gate; they are cleared before the export.

### 5.2 Pass and fail criteria

Severity names are the solution checker names: Critical, High, Medium, Low, Informational.

| Severity | Pilot import (test or production) | Production import with `--strict` |
|---|---|---|
| Critical | Fail. Cannot be accepted. | Fail |
| High | Fail, unless the owner accepts that rule with a recorded reason (`--accept RULE=REASON`) | Same |
| Medium | Pass; each finding is listed and reviewed in the release record | Fail |
| Low, Informational | Pass, counted | Pass, counted |
| No recognisable severity (Unclassified) | Fail: the gate cannot judge it | Fail |
| Output missing, malformed, or the run did not complete (`executionSuccessful` false) | Exit 2: run the checker again; no import | Same |

Use `--strict` for the first production import of each release. An accepted High finding needs the rule ID, the reason and the name of the owner who accepted it in the release record; `--accept` without a reason is refused.

### 5.3 Offline gate

`tools/solution_checker_gate.py` reads the checker output and applies section 5.2. It contacts nothing.

```
python3 tools/solution_checker_gate.py ./release/1.3.0.0/checker/<results>.zip --summary-out ./release/1.3.0.0/checker/gate-summary.json
python3 tools/solution_checker_gate.py ./release/1.3.0.0/checker/<results>.zip --strict --summary-out ./release/1.3.0.0/checker/gate-summary-strict.json
python3 tools/solution_checker_gate.py <results>.sarif --accept <rule-id>=<reason> --summary-out gate-summary.json
```

Inputs: a SARIF file (`.sarif`, `.json`), a zip of SARIF files, or a CSV file with a Severity column (Rule, Message and Location or Component columns are read when present; comma, semicolon or tab separated). The severity of a SARIF result is read from `result.properties.severity`, then from the rule's `properties.severity`, then mapped from the SARIF `level` (error to High, warning to Medium, note to Low, none to Informational). The exact property in which a real checker run records severity was not confirmed in this run, because no real output was available; the printed `derivedFrom` value of each finding shows which source was used. Check it on the first real output.

Exit codes: 0 pass, 1 fail, 2 output unusable. `--summary-out` writes a JSON summary (format `eelp-checker-gate/1`) with the counts, the reasons, the accepted findings and the SHA-256 of each input file. `tools/deployment_guard.py --apply --package` refuses to plan without such a summary with verdict PASS.

Tests: `python3 tests/test_packaging_guards.py` (class `CheckerGateTests` and the gate command-line tests) on the synthetic fixtures listed in `tests/fixtures/solution-checker/README.md`.

### 5.4 Archiving checker output

For every release package keep, in the release record folder outside the repository (`./release/<version>/checker/`):

| File | Why |
|---|---|
| The zip or SARIF written by `pac solution check`, unchanged | Evidence of the run |
| `gate-summary.json` (and `gate-summary-strict.json` for production) | The verdict, counts and input hash |
| Console output of the checker and the gate, with the `pac` version (`pac help` prints it) | Reproducibility |
| The accepted rules with reason and owner | Required for an accepted High finding |

Keep the folder for as long as the release is installed anywhere, and at least until the next release has passed its gate. The SHA-256 in the summary ties the verdict to the exact output file.

## 6. Release record

Each release package has a record folder outside the repository with: the managed and unmanaged zips, `pac-settings.reference.json`, the checker folder (section 5.4), the commit hash and tag, and the import logs from the client test environment. The runbook's backup folders (`eelp-backup-<timestamp>`) of each client installation are kept with the client project, not with the release.
