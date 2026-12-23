"""Writes dist/: the downloadable packages of EELP and their README.

dist/EELP-Flows-SharePoint_1_3_0_0.zip  unmanaged Power Platform solution "EELPFlowsSharePoint" in the solution import (zip) layout:
                                         the 13 SharePoint-variant cloud flows, their connection references and environment variables
dist/README.md                          what is and is not packaged, the evidence, import steps and what breaks

No .msapp is written: there is no supported tool that builds an .msapp from source, and data source definitions of an .msapp are
connector metadata read from the tenant (dist/README.md). The zip is deterministic (fixed timestamps, fixed order, stored entries), so
tests/validate.py can regenerate it and compare it byte for byte."""
import io, json, os, zipfile
from xml.sax.saxutils import escape, quoteattr
from schema import *

SOLUTION = "EELPFlowsSharePoint"
ZIP_NAME = "EELP-Flows-SharePoint_%s.zip" % SOLUTION_VERSION.replace(".", "_")
STAMP = (2026, 12, 23, 0, 0, 0)
CONTENT_TYPES = ('<?xml version="1.0" encoding="utf-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                 '<Default Extension="xml" ContentType="application/octet-stream" /><Default Extension="json" ContentType="application/octet-stream" /></Types>')


def wf_id(name):
    return gid("workflow-sharepoint-" + name)


def wf_file(name):
    return "%s-%s.json" % ("".join(ch for ch in name if ch.isalnum()), wf_id(name).upper())


def solution_json(flow):
    """Flow definition in the shape a solution export carries: properties.connectionReferences, definition and templateName."""
    p = flow["properties"]
    return {"properties": {"connectionReferences": p["connectionReferences"], "definition": p["definition"], "templateName": ""}, "schemaVersion": "1.0.0.0"}


def env_xml(sn, disp, typ, default, desc):
    code = {"String": 100000000, "Decimal": 100000001, "Boolean": 100000002}[typ]
    return "\n".join(['<?xml version="1.0" encoding="utf-8"?>', '<environmentvariabledefinition schemaname="%s">' % sn,
                      '  <defaultvalue>%s</defaultvalue>' % escape(str(default)),
                      '  <description default=%s><label description=%s languagecode="1033" /></description>' % (quoteattr(desc), quoteattr(desc)),
                      '  <displayname default=%s><label description=%s languagecode="1033" /></displayname>' % (quoteattr(disp), quoteattr(disp)),
                      '  <introducedversion>%s</introducedversion>' % SOLUTION_VERSION, '  <iscustomizable>1</iscustomizable>', '  <isrequired>0</isrequired>',
                      '  <secretstore>0</secretstore>', '  <type>%d</type>' % code, '</environmentvariabledefinition>', ''])


def package_entries(flows):
    """flows: [(display name, definition)] of the SharePoint variant. Returns [(zip path, text)] in zip order."""
    envs = [e for e in ENV_VARS if e[5] in ("both", "sharepoint")]
    refs = [r for r in CONNECTION_REFERENCES if r[3] in ("both", "sharepoint")]
    wf = []
    for name, d in flows:
        wf.append('    <Workflow WorkflowId="{%s}" Name=%s>' % (wf_id(name), quoteattr(name)))
        wf += ['      <JsonFileName>/Workflows/%s</JsonFileName>' % wf_file(name), '      <Type>1</Type>', '      <Subprocess>0</Subprocess>', '      <Category>5</Category>',
               '      <Mode>0</Mode>', '      <Scope>4</Scope>', '      <OnDemand>0</OnDemand>', '      <TriggerOnCreate>0</TriggerOnCreate>', '      <TriggerOnDelete>0</TriggerOnDelete>',
               '      <AsyncAutodelete>0</AsyncAutodelete>', '      <SyncWorkflowLogOnFailure>0</SyncWorkflowLogOnFailure>', '      <StateCode>0</StateCode>', '      <StatusCode>1</StatusCode>',
               '      <RunAs>1</RunAs>', '      <IsTransacted>1</IsTransacted>', '      <IntroducedVersion>%s</IntroducedVersion>' % SOLUTION_VERSION, '      <IsCustomizable>1</IsCustomizable>',
               '      <BusinessProcessType>0</BusinessProcessType>', '      <IsCustomProcessingStepAllowedForOtherPublishers>1</IsCustomProcessingStepAllowedForOtherPublishers>',
               '      <PrimaryEntity>none</PrimaryEntity>', '      <LocalizedNames><LocalizedName languagecode="1033" description=%s /></LocalizedNames>' % quoteattr(name), '    </Workflow>']
    cust = ['<?xml version="1.0" encoding="utf-8"?>',
            '<ImportExportXml xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" OrganizationVersion="9.2.0.0" OrganizationSchemaType="Standard" CRMServerServiceabilityVersion="9.2.0.0">',
            '  <Entities />', '  <Roles />', '  <Workflows>'] + wf + ['  </Workflows>', '  <FieldSecurityProfiles />', '  <Templates />', '  <EntityMaps />', '  <EntityRelationships />',
            '  <OrganizationSettings />', '  <optionsets />', '  <CustomControls />', '  <EntityDataProviders />', '  <connectionreferences>']
    for ln, conn_, disp, _ in refs:
        cust.append('    <connectionreference connectionreferencelogicalname="%s"><connectionreferencedisplayname>%s</connectionreferencedisplayname>'
                    '<connectorid>/providers/Microsoft.PowerApps/apis/%s</connectorid><iscustomizable>1</iscustomizable><statecode>0</statecode><statuscode>1</statuscode></connectionreference>'
                    % (ln, escape(disp), conn_))
    cust += ['  </connectionreferences>', '  <Languages><Language>1033</Language></Languages>', '</ImportExportXml>', '']
    sol = ['<?xml version="1.0" encoding="utf-8"?>',
           '<ImportExportXml version="9.2.0.0" SolutionPackageVersion="9.2" languagecode="1033" generatedBy="CrmLive" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">',
           '  <SolutionManifest>', '    <UniqueName>%s</UniqueName>' % SOLUTION,
           '    <LocalizedNames><LocalizedName description="EELP Flows (SharePoint)" languagecode="1033" /></LocalizedNames>',
           '    <Descriptions><Description description="EELP cloud flows for the SharePoint data source, with connection references and environment variables. Release %s." languagecode="1033" /></Descriptions>' % SOLUTION_VERSION,
           '    <Version>%s</Version>' % SOLUTION_VERSION, '    <Managed>0</Managed>', '    <Publisher>', '      <UniqueName>%s</UniqueName>' % PUBLISHER_PREFIX,
           '      <LocalizedNames><LocalizedName description="EELP" languagecode="1033" /></LocalizedNames>',
           '      <Descriptions><Description description="Publisher of the EELP reference solution." languagecode="1033" /></Descriptions>',
           '      <EMailAddress xsi:nil="true"></EMailAddress>', '      <SupportingWebsiteUrl xsi:nil="true"></SupportingWebsiteUrl>',
           '      <CustomizationPrefix>%s</CustomizationPrefix>' % PUBLISHER_PREFIX, '      <CustomizationOptionValuePrefix>%d</CustomizationOptionValuePrefix>' % OPTION_VALUE_PREFIX,
           '      <Addresses />', '    </Publisher>', '    <RootComponents>']
    sol += ['      <RootComponent type="29" id="{%s}" behavior="0" />' % wf_id(n) for n, _ in flows]
    sol += ['      <RootComponent type="380" schemaName="%s" behavior="0" />' % e[0] for e in envs]
    sol += ['    </RootComponents>', '    <MissingDependencies />', '  </SolutionManifest>', '</ImportExportXml>', '']
    entries = [("[Content_Types].xml", CONTENT_TYPES), ("solution.xml", "\n".join(sol)), ("customizations.xml", "\n".join(cust))]
    entries += [("Workflows/%s" % wf_file(n), json.dumps(solution_json(d), indent=2) + "\n") for n, d in flows]
    entries += [("environmentvariabledefinitions/%s/environmentvariabledefinition.xml" % e[0], env_xml(*e[:5])) for e in envs]
    return entries


def write_zip(path, entries):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:  # stored, not deflated: byte-identical on every zlib version
        for name, text in entries:
            info = zipfile.ZipInfo(name, STAMP)
            info.compress_type = zipfile.ZIP_STORED
            info.external_attr = 0o644 << 16
            z.writestr(info, text.encode("utf-8"))
    with open(path, "wb") as fh:
        fh.write(buf.getvalue())


README = """# EELP downloadable packages

GENERATED by `tools/build.py` (`tools/build_package.py`). Do not edit by hand.

| File | Size | Contents | Verified by |
|---|---|---|---|
| `dist/{zip}` | {size} bytes | Unmanaged solution `{solution}` {version}: the {nflows} SharePoint-variant cloud flows (turned off on import), {nrefs} connection references, {nenv} environment variables | `tests/validate.py` (contents equal `flow/`, well-formed XML, every flow's connection references and environment variables declared). **Never imported into a tenant.** |

## No .msapp in this repository

An importable canvas app package (`.msapp`, or a solution zip that contains one under `CanvasApps/`) is **not** generated, because it
cannot be produced reliably here:

1. **No supported builder.** The only tool that wrote an `.msapp` from source files, `pac canvas pack` (PowerApps-Tooling, PASopa), is
   deprecated and no longer supported; Microsoft points to Power Platform Git integration instead
   ([pac canvas reference](https://learn.microsoft.com/power-platform/developer/cli/reference/canvas),
   [PowerApps-Tooling README](https://github.com/microsoft/PowerApps-Tooling/blob/master/README.md)). It also used the retired `*.fx.yaml`
   layout, not the `*.pa.yaml` files in `app/src/paste/`. The `.pa.yaml` files Studio shows are documented as read-only views of the app
   ([Power Apps YAML](https://learn.microsoft.com/power-apps/maker/canvas-apps/power-apps-yaml)).
2. **Data source definitions come from the tenant.** An `.msapp` stores, per SharePoint list, the table schema the SharePoint connector
   returned and the connection instance of the maker. Those cannot be written offline for `{site}`; invented values give an app whose data
   sources fail to load.
3. **The authoring environment** has no Power Platform CLI, no PASopa and no network route to package sources or to the tenant
   (checked when this release was prepared: `pac` not installed; HTTPS to api.nuget.org, registry.npmjs.org and github.com unreachable).

A hand-assembled `.msapp` (Controls JSON, templates, references) would be a guess at an undocumented format, so none is shipped.

## Import the flow solution

1. Download `dist/{zip}` (GitHub, file view, **Download raw file**).
2. Before importing, decide what happens to flows with the same display names that are already in the environment (for example flows
   imported earlier outside a solution): **turn them off**. The solution creates new flows; two active flows with one display name would
   process every request twice.
3. make.powerapps.com, environment `{env}`, **Solutions**, **Import solution**, **Browse**, select the zip, **Next**.
4. Connections: choose or create a connection for SharePoint, Office 365 Outlook and Office 365 Users (the account that owns the flows; a
   member of EELP Administrators).
5. Environment variables: enter the values (site URL `{site}`, the mailboxes, `eelp_FinanceApprovers`, `eelp_ApplicationUrl` = the play
   link of the app; list titles keep their defaults). **Import**.
6. Open the solution, turn the flows on in this order: Leave Balance Posting, Leave Balance Access, Asset Status Sync, Get User Context,
   Attach File, Request Action, Submit Document, the five approval flows, Operations Maintenance.
7. Run `scripts/Deploy-EELP.ps1` and `scripts/Set-EELPSecurity.ps1` first if the site does not yet have the release 1.3 columns (Approval
   Queue Requested Decision and Delegate Email, list Document Acknowledgements); the approval flows read and write them.

What can break, and how you see it:

| Risk | Symptom | Action |
|---|---|---|
| The zip layout or a workflow attribute differs from what your environment expects (never imported) | Import fails with a schema or missing component message | Send the message to the EELP Administrators; import the flows one by one from `flow/` as described in `docs/flow-deployment-guide.md` instead |
| A connector operation identifier differs in your environment | The flow opens with an error on that action | Re-select the action in the designer; `docs/flow-deployment-guide.md` section 5 lists the identifiers |
| Duplicate active flows | Every request processed twice | Step 2 |
| Approval runs started under release 1.2 | They keep waiting on Microsoft Approvals | Let them finish or cancel them |
| Apps that call the four Power Apps flows | The app keeps its old flow reference | Remove and add each flow again in Studio (Power Automate pane) |

## The canvas app

Without an `.msapp`, the app is built in Power Apps Studio. Routes, in order of effort:

1. **Paste-ready YAML** (`app/src/paste/`, steps in `app/src/paste/README.md`). "Your clipboard doesn't contain any content" means Studio's
   Paste code could not read the clipboard of the browser that runs Studio. In a cloud or isolated browser, copy inside that same browser:
   open the raw file there, select all, copy; then in Studio select the screen in Tree view and press **Ctrl+V** (the keyboard paste
   uses the page's paste event, which some isolated browsers allow when the clipboard read used by the menu command is blocked). Allow the
   clipboard permission for make.powerapps.com in the browser's site settings if it is offered. If neither works, use a browser on a
   local machine for the paste steps only.
2. **Build by hand** from `app/app-spec-sharepoint.md` (control tables and properties per screen) in the order of `docs/studio-build-checklist.md`.
3. **Dataverse Git integration** can bring canvas source from GitHub into an environment, but needs a managed environment, a GitHub app with
   its key in Azure Key Vault, and source written by Studio itself
   ([Git integration with GitHub](https://learn.microsoft.com/power-platform/alm/git-integration/connecting-to-github)); it is not prepared here.

In every route the data sources are added in Studio: the {nlists} SharePoint lists of `{site}` named in section 3 of the specification
({lists}) and Office 365 Users. Nothing in this repository updates the live app `{app}`.
"""


def build_package(out):
    import build_flows
    flows = [(d["properties"]["displayName"], d) for d in (b(build_flows.SP()) for _, b in build_flows.FLOWS)]
    d = os.path.join(out, "dist")
    os.makedirs(d, exist_ok=True)
    entries = package_entries(flows)
    path = os.path.join(d, ZIP_NAME)
    write_zip(path, entries)
    lists = [l["title"] for l in LISTS]
    with open(os.path.join(d, "README.md"), "w", encoding="utf-8") as fh:
        fh.write(README.format(zip=ZIP_NAME, size=os.path.getsize(path), solution=SOLUTION, version=SOLUTION_VERSION, nflows=len(flows),
                               nrefs=len([r for r in CONNECTION_REFERENCES if r[3] in ("both", "sharepoint")]),
                               nenv=len([e for e in ENV_VARS if e[5] in ("both", "sharepoint")]), site=SITE_URL_EXAMPLE, env=LIVE_ENVIRONMENT_ID,
                               app=LIVE_APP_ID, nlists=len(lists), lists=", ".join(lists)))
