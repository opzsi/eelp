"""Generates dataverse/tables.json, dataverse/mapping.csv, dataverse/security-roles.json and the unpacked
solution source in dataverse/solution/ (SolutionPackager layout for `pac solution pack`)."""
import csv, json, os, shutil
from xml.sax.saxutils import escape, quoteattr
from schema import *

DV_TYPE = {"Text": "SingleLineText", "Note": "MultilineText", "Choice": "Choice", "Date": "DateOnly", "DateTime": "DateAndTime",
           "Number": "Decimal", "Integer": "WholeNumber", "URL": "Url", "Boolean": "YesNo", "File": "File", "Lookup": "Lookup"}
RELATIONSHIPS = [  # referencing list, lookup display, referenced list, sharepoint key, cascade
    ("Onboarding Tasks", "New Hire Request", "New Hire Requests", "EelpRequestRef", "RemoveLink"),
    ("Asset Assignments", "Asset", "Assets", "EelpAssetTag", "Restrict"),
    ("Leave Balance Transactions", "Leave Request", "Leave Requests", "EelpRequestRef", "Restrict"),
]
LIB_TABLE = dict(title=LIBRARY["title"], singular=LIBRARY["singular"], module=LIBRARY["module"], title_display="Document Name",
                 fields=LIBRARY["fields"])

# group -> role
ROLE_OF = {G_EMP: "EELP Employee", G_MGR: "EELP Manager", G_HR: "EELP HR", G_FIN: "EELP Finance", G_ADM: "EELP Administrator"}
PRIVS = ["Create", "Read", "Write", "Delete", "Append", "AppendTo", "Assign", "Share"]
LEVEL_OF_PERMISSION = {
    P_SUBMIT: {"Create": "Basic", "Read": "Basic", "Append": "Basic", "AppendTo": "Basic"},
    "Read": {"Read": "Global", "AppendTo": "Global"},
    "Contribute": {"Create": "Global", "Read": "Global", "Write": "Global", "Append": "Global", "AppendTo": "Global"},
    P_RECORDS: {"Create": "Global", "Read": "Global", "Write": "Global", "Append": "Global", "AppendTo": "Global", "Assign": "Global"},
    "Full Control": {p: "Global" for p in PRIVS},
}
# Item-level grants on SharePoint become record ownership on Dataverse: the flow assigns the row to the user.
GRANT_ROLE = {"Approval Queue": {"EELP Employee": {"Read": "Basic", "Write": "Basic"}, "EELP Manager": {"Read": "Basic", "Write": "Basic"}},  # the approver records the decision on the owned row
              "Onboarding Tasks": {"EELP Manager": {"Read": "Basic", "Write": "Basic"}},
              "Leave Balances": {"EELP Employee": {"Read": "Basic"}},
              "Asset Assignments": {"EELP Employee": {"Read": "Basic"}}}


def entity(title):
    if title == LIBRARY["title"]:
        return "eelp_onboardingdocument"
    return dv_entity(title)


def table_defs():
    tables = []
    for l in LISTS + [LIB_TABLE]:
        is_lib = l is LIB_TABLE
        cols = []
        for f, req in l["fields"]:
            fd = FIELDS[f]
            c = dict(sharePointColumn=f, logicalName=dv_logical(f), schemaName="eelp_" + f[4:], displayName=(fd["d"] if is_lib else display(l["title"], f)),
                     type=DV_TYPE[fd["t"]], required=req)
            if fd.get("c"):
                c["choices"] = [dict(label=x, value=option_value(f, x)) for x in fd["c"]]
                if fd.get("default"):
                    c["defaultChoice"] = fd["default"]
            if fd["t"] == "Text":
                c["maxLength"] = 255
            if fd["t"] == "URL":
                c["maxLength"] = 2000
            if fd["t"] == "Integer":
                c["minValue"], c["maxValue"] = fd["min"], fd["max"]
            if fd["t"] == "Number":
                c["precision"] = 2
            cols.append(c)
        if l["title"] in DV_FILE_COLUMNS or is_lib:
            suf, disp, kb = DV_FILE_COLUMNS.get(l["title"], ("documentfile", "Document File", 10240))
            cols.append(dict(sharePointColumn=("Attachments" if not is_lib else "File"), logicalName="eelp_" + suf, schemaName="eelp_" + suf.capitalize(),
                             displayName=disp, type="File", required=False, maxSizeInKB=kb, acceptedTypes=RECEIPT_TYPES))
        keys = [dict(name=n, logicalName="eelp_%s_key" % n.lower().replace(" ", ""), columns=["eelp_name" if x == "Title" else dv_logical(x) for x in fs])
                for n, fs in DV_ALTERNATE_KEYS.get(l["title"], [])]
        ent = entity(l["title"])
        tables.append(dict(
            module=l["module"], sharePointList=None if is_lib else l["title"], sharePointLibrary=l["title"] if is_lib else None,
            logicalName=ent, entitySetName=(ent + "s") if not ent.endswith("y") else ent[:-1] + "ies",
            displayName=l["singular"], pluralDisplayName="EELP " + l["title"], ownership="UserOwned",
            primaryColumn=dict(sharePointColumn="Title" if not is_lib else "FileLeafRef", logicalName="eelp_name", displayName=l["title_display"], type="SingleLineText", maxLength=200),
            columns=cols, alternateKeys=keys, relationships=[]))
    by = {t["pluralDisplayName"][5:]: t for t in tables}
    for ref_list, disp, target, key, cascade in RELATIONSHIPS:
        t = by[ref_list]
        tgt = entity(target)
        t["relationships"].append(dict(
            name="%s_%s" % (tgt, t["logicalName"][5:]), type="ManyToOne", referencingTable=t["logicalName"], referencedTable=tgt,
            lookupColumn=dict(logicalName=tgt + "id", displayName=disp), sharePointKey=key,
            resolveBy="Match %s Title to %s %s" % (target, ref_list, key), cascade=cascade))
    return tables


def role_matrix():
    m = {r: {} for r in DV_ROLE_NAMES}
    for l in LISTS + [dict(LIB_TABLE, security=LIBRARY["security"], item="none")]:
        ent = entity(l["title"])
        for r in DV_ROLE_NAMES:
            m[r][ent] = {}
        for grp, lvl in l["security"].items():
            m[ROLE_OF[grp]][ent].update(LEVEL_OF_PERMISSION[lvl])
        if l.get("item") == "own" and G_EMP not in l["security"] and G_MGR in l["security"]:
            pass
        if l.get("item") == "own" and G_EMP in l["security"]:  # managers are employees: same own-record rights
            m["EELP Manager"][ent].update(LEVEL_OF_PERMISSION[P_SUBMIT])
        for role, privs in GRANT_ROLE.get(l["title"], {}).items():
            m[role][ent].update(privs)
        m["EELP Administrator"][ent] = {p: "Global" for p in PRIVS}
    return m


def xml_label(tag, text, inner="label"):
    return '<%s><%s description=%s languagecode="1033" /></%s>' % (tag, inner, quoteattr(text), tag)


ATTR_XML = {
    "SingleLineText": ("nvarchar", "<Format>text</Format><MaxLength>{ml}</MaxLength>"),
    "Url": ("nvarchar", "<Format>url</Format><MaxLength>{ml}</MaxLength>"),
    "MultilineText": ("ntext", "<Format>text</Format><MaxLength>4000</MaxLength>"),
    "Decimal": ("decimal", "<MinValue>-100000000000</MinValue><MaxValue>100000000000</MaxValue><Accuracy>2</Accuracy>"),
    "WholeNumber": ("int", "<Format>none</Format><MinValue>{mn}</MinValue><MaxValue>{mx}</MaxValue>"),
    "DateOnly": ("datetime", "<Format>date</Format><Behavior>2</Behavior>"),
    "DateAndTime": ("datetime", "<Format>datetime</Format><Behavior>1</Behavior>"),
    "YesNo": ("bit", ""),
    "Choice": ("picklist", ""),
    "File": ("file", "<MaxSizeInKB>{kb}</MaxSizeInKB>"),
    "Lookup": ("lookup", ""),
}


def attribute_xml(t, c):
    typ, extra = ATTR_XML[c["type"]]
    extra = extra.format(ml=c.get("maxLength", 255), mn=c.get("minValue", 0), mx=c.get("maxValue", 2147483647), kb=c.get("maxSizeInKB", 10240))
    o = ['        <attribute PhysicalName="%s">' % c["schemaName"],
         "          <Type>%s</Type>" % typ,
         "          <Name>%s</Name>" % c["logicalName"],
         "          <LogicalName>%s</LogicalName>" % c["logicalName"],
         "          <RequiredLevel>%s</RequiredLevel>" % ("required" if c.get("required") else "none"),
         "          <DisplayMask>ValidForAdvancedFind|ValidForForm|ValidForGrid</DisplayMask>",
         "          <IsCustomField>1</IsCustomField>", "          <IsAuditEnabled>1</IsAuditEnabled>", "          <IsSecured>0</IsSecured>",
         "          <IntroducedVersion>%s</IntroducedVersion>" % SOLUTION_VERSION, "          <IsCustomizable>1</IsCustomizable>",
         "          <IsRenameable>1</IsRenameable>", "          <SourceType>0</SourceType>"]
    if extra:
        o.append("          " + extra)
    if c["type"] == "Choice":
        o.append('          <optionset Name="%s_%s">' % (t["logicalName"], c["logicalName"]))
        o.append("            <OptionSetType>picklist</OptionSetType><IsGlobal>0</IsGlobal><IntroducedVersion>%s</IntroducedVersion><IsCustomizable>1</IsCustomizable>" % SOLUTION_VERSION)
        o.append("            " + xml_label("displaynames", c["displayName"], "displayname"))
        o.append("            <options>")
        for ch in c["choices"]:
            o.append('              <option value="%d">%s</option>' % (ch["value"], xml_label("labels", ch["label"])))
        o.append("            </options>")
        o.append("          </optionset>")
        if c.get("defaultChoice"):
            o.append("          <AppDefaultValue>%d</AppDefaultValue>" % [x["value"] for x in c["choices"] if x["label"] == c["defaultChoice"]][0])
    if c["type"] == "YesNo":
        o.append('          <optionset Name="%s_%s"><OptionSetType>bit</OptionSetType><IsGlobal>0</IsGlobal>' % (t["logicalName"], c["logicalName"]))
        o.append('            <options><option value="0">%s</option><option value="1">%s</option></options>' % (xml_label("labels", "No"), xml_label("labels", "Yes")))
        o.append("          </optionset>")
    o.append("          " + xml_label("displaynames", c["displayName"], "displayname"))
    o.append("        </attribute>")
    return o


def entity_xml(t):
    ln = t["logicalName"]
    o = ['<?xml version="1.0" encoding="utf-8"?>',
         '<!-- GENERATED by tools/build.py from tools/schema.py. Do not edit by hand. -->',
         '<Entity xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">',
         '  <Name LocalizedName=%s OriginalName=%s>%s</Name>' % (quoteattr(t["displayName"]), quoteattr(t["displayName"]), ln),
         '  <EntityInfo>',
         '    <entity Name="%s">' % ln,
         '      ' + xml_label("LocalizedNames", t["displayName"], "LocalizedName"),
         '      ' + xml_label("LocalizedCollectionNames", t["pluralDisplayName"], "LocalizedCollectionName"),
         '      ' + xml_label("Descriptions", "%s (%s module). Generated from tools/schema.py." % (t["displayName"], t["module"]), "Description"),
         '      <attributes>',
         '        <attribute PhysicalName="%sId"><Type>primarykey</Type><Name>%sid</Name><LogicalName>%sid</LogicalName><RequiredLevel>systemrequired</RequiredLevel>'
         '<IsCustomField>0</IsCustomField><IntroducedVersion>%s</IntroducedVersion>%s</attribute>' % (ln, ln, ln, SOLUTION_VERSION, xml_label("displaynames", t["displayName"], "displayname")),
         '        <attribute PhysicalName="eelp_Name"><Type>nvarchar</Type><Name>eelp_name</Name><LogicalName>eelp_name</LogicalName><RequiredLevel>required</RequiredLevel>'
         '<DisplayMask>PrimaryName|ValidForAdvancedFind|ValidForForm|ValidForGrid|RequiredForForm</DisplayMask><IsCustomField>1</IsCustomField><IsAuditEnabled>1</IsAuditEnabled>'
         '<IntroducedVersion>%s</IntroducedVersion><Format>text</Format><MaxLength>200</MaxLength>%s</attribute>' % (SOLUTION_VERSION, xml_label("displaynames", t["primaryColumn"]["displayName"], "displayname"))]
    for c in t["columns"]:
        o += attribute_xml(t, c)
    for r in t["relationships"]:
        o += attribute_xml(t, dict(type="Lookup", logicalName=r["lookupColumn"]["logicalName"], schemaName=r["lookupColumn"]["logicalName"],
                                   displayName=r["lookupColumn"]["displayName"], required=False))
    o += ['      </attributes>',
          '      <EntitySetName>%s</EntitySetName>' % t["entitySetName"],
          '      <IsDuplicateCheckSupported>0</IsDuplicateCheckSupported>', '      <IsBusinessProcessEnabled>0</IsBusinessProcessEnabled>',
          '      <IsAuditEnabled>1</IsAuditEnabled>', '      <IsActivity>0</IsActivity>', '      <IsCustomizable>1</IsCustomizable>',
          '      <IsRenameable>1</IsRenameable>', '      <HasNotes>%d</HasNotes>' % (1 if any(c["type"] == "File" for c in t["columns"]) else 0),
          '      <OwnershipTypeMask>UserOwned</OwnershipTypeMask>', '      <IntroducedVersion>%s</IntroducedVersion>' % SOLUTION_VERSION,
          '      <EntityKeys>']
    for k in t["alternateKeys"]:
        o.append('        <EntityKey><LogicalName>%s</LogicalName><Name>%s</Name><EntityKeyAttributes>%s</EntityKeyAttributes><IsCustomizable>1</IsCustomizable>%s</EntityKey>'
                 % (k["logicalName"], k["logicalName"], "".join("<AttributeName>%s</AttributeName>" % a for a in k["columns"]), xml_label("displaynames", k["name"], "displayname")))
    o += ['      </EntityKeys>', '    </entity>', '  </EntityInfo>', '  <FormXml />', '  <SavedQueries />', '  <RibbonDiffXml />', '</Entity>', '']
    return "\n".join(o)


def env_var_xml(schema_name, disp, typ, default, desc):
    code = {"String": 100000000, "Decimal": 100000001, "Boolean": 100000002}[typ]
    return "\n".join(['<?xml version="1.0" encoding="utf-8"?>',
                      '<environmentvariabledefinition schemaname="%s">' % schema_name,
                      '  <defaultvalue>%s</defaultvalue>' % escape(str(default)),
                      '  <description default=%s>%s</description>' % (quoteattr(desc), xml_label("labels", desc)[8:-9]),
                      '  <displayname default=%s>%s</displayname>' % (quoteattr(disp), xml_label("labels", disp)[8:-9]),
                      '  <introducedversion>%s</introducedversion>' % SOLUTION_VERSION,
                      '  <iscustomizable>1</iscustomizable>', '  <isrequired>0</isrequired>', '  <secretstore>0</secretstore>',
                      '  <type>%d</type>' % code, '</environmentvariabledefinition>', ''])


def role_xml(role, privs):
    o = ['<?xml version="1.0" encoding="utf-8"?>', '<!-- GENERATED by tools/build.py. Combine with the platform Basic User role for application access. -->',
         '<Role id="{%s}" name=%s>' % (gid("role-" + role), quoteattr(role)), '  <RolePrivileges>']
    for ent, p in sorted(privs.items()):
        for priv in PRIVS:
            if priv in p:
                o.append('    <RolePrivilege name="prv%s%s" level="%s" />' % (priv, ent, p[priv]))
    o += ['  </RolePrivileges>', '</Role>', '']
    return "\n".join(o)


def build_dataverse(out, flow_files):
    tables = table_defs()
    dv = os.path.join(out, "dataverse")
    os.makedirs(dv, exist_ok=True)
    doc = dict(schemaVersion="1.2", publisherPrefix=PUBLISHER_PREFIX, optionValuePrefix=OPTION_VALUE_PREFIX, solutionUniqueName=SOLUTION_UNIQUE_NAME,
               solutionVersion=SOLUTION_VERSION, sharePointDefault=True,
               note="GENERATED by tools/build.py from tools/schema.py. Email columns stay text so app and flow logic compare the same values on both sources.",
               tables=tables, businessRules=[dict(table=entity(t), name=n, condition=c, action=a) for t, n, c, a in BUSINESS_RULES])
    with open(os.path.join(dv, "tables.json"), "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=2)
        fh.write("\n")
    with open(os.path.join(dv, "mapping.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["Module", "SharePointSource", "SharePointColumn", "DataverseTable", "DataverseColumn", "DisplayName", "Type"])
        for t in tables:
            src = t["sharePointList"] or t["sharePointLibrary"]
            w.writerow([t["module"], src, t["primaryColumn"]["sharePointColumn"], t["logicalName"], "eelp_name", t["primaryColumn"]["displayName"], "SingleLineText"])
            for c in t["columns"]:
                w.writerow([t["module"], src, c["sharePointColumn"], t["logicalName"], c["logicalName"], c["displayName"], c["type"]])
            for r in t["relationships"]:
                w.writerow([t["module"], src, r["sharePointKey"], t["logicalName"], r["lookupColumn"]["logicalName"], r["lookupColumn"]["displayName"], "Lookup"])
    matrix = role_matrix()
    with open(os.path.join(dv, "security-roles.json"), "w", encoding="utf-8") as fh:
        json.dump(dict(note="GENERATED. Privilege levels per role and table. Basic = own records, Global = organisation.", roles=matrix), fh, indent=2, sort_keys=True)
        fh.write("\n")
    # ---- unpacked solution
    sol = os.path.join(dv, "solution")
    if os.path.isdir(sol):
        shutil.rmtree(sol)
    for d in ("Other", "Entities", "Roles", "environmentvariabledefinitions", "Workflows", os.path.join("Other", "Relationships")):
        os.makedirs(os.path.join(sol, d), exist_ok=True)
    for t in tables:
        os.makedirs(os.path.join(sol, "Entities", t["logicalName"]), exist_ok=True)
        with open(os.path.join(sol, "Entities", t["logicalName"], "Entity.xml"), "w", encoding="utf-8") as fh:
            fh.write(entity_xml(t))
    for role, privs in matrix.items():
        with open(os.path.join(sol, "Roles", role + ".xml"), "w", encoding="utf-8") as fh:
            fh.write(role_xml(role, privs))
    dv_env = [e for e in ENV_VARS if e[5] in ("both", "dataverse")]
    for sn, disp, typ, default, desc, _ in dv_env:
        os.makedirs(os.path.join(sol, "environmentvariabledefinitions", sn), exist_ok=True)
        with open(os.path.join(sol, "environmentvariabledefinitions", sn, "environmentvariabledefinition.xml"), "w", encoding="utf-8") as fh:
            fh.write(env_var_xml(sn, disp, typ, default, desc))
    rels = [r for t in tables for r in t["relationships"]]
    rel_xml = ['<?xml version="1.0" encoding="utf-8"?>', '<EntityRelationships xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">']
    for r in rels:
        rel_xml.append('  <EntityRelationship Name="%s" />' % r["name"])
    rel_xml += ['</EntityRelationships>', '']
    with open(os.path.join(sol, "Other", "Relationships.xml"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(rel_xml))
    per_ent = {}
    for r in rels:
        per_ent.setdefault(r["referencedTable"], []).append(r)
    for ent, rs in per_ent.items():
        o = ['<?xml version="1.0" encoding="utf-8"?>', '<EntityRelationships xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">']
        for r in rs:
            o += ['  <EntityRelationship Name="%s">' % r["name"], '    <EntityRelationshipType>OneToMany</EntityRelationshipType>',
                  '    <IsCustomizable>1</IsCustomizable>', '    <IntroducedVersion>%s</IntroducedVersion>' % SOLUTION_VERSION, '    <IsHierarchical>0</IsHierarchical>',
                  '    <ReferencingEntityName>%s</ReferencingEntityName>' % r["referencingTable"], '    <ReferencedEntityName>%s</ReferencedEntityName>' % r["referencedTable"],
                  '    <CascadeAssign>NoCascade</CascadeAssign>', '    <CascadeDelete>%s</CascadeDelete>' % r["cascade"], '    <CascadeReparent>NoCascade</CascadeReparent>',
                  '    <CascadeShare>NoCascade</CascadeShare>', '    <CascadeUnshare>NoCascade</CascadeUnshare>', '    <IsValidForAdvancedFind>1</IsValidForAdvancedFind>',
                  '    <ReferencingAttributeName>%s</ReferencingAttributeName>' % r["lookupColumn"]["logicalName"],
                  '    <EntityRelationshipRoles>',
                  '      <EntityRelationshipRole><NavPaneDisplayOption>UseCollectionName</NavPaneDisplayOption><NavPaneArea>Details</NavPaneArea><NavPaneOrder>10000</NavPaneOrder><NavigationPropertyName>%s</NavigationPropertyName><RelationshipRoleType>1</RelationshipRoleType></EntityRelationshipRole>' % r["lookupColumn"]["logicalName"],
                  '      <EntityRelationshipRole><NavigationPropertyName>%s</NavigationPropertyName><RelationshipRoleType>0</RelationshipRoleType></EntityRelationshipRole>' % r["name"],
                  '    </EntityRelationshipRoles>', '  </EntityRelationship>']
        o += ['</EntityRelationships>', '']
        with open(os.path.join(sol, "Other", "Relationships", ent + ".xml"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(o))
    wf_entries = []
    for name, path in flow_files:
        wid = gid("workflow-" + name)
        fn = "%s-%s.json" % ("".join(ch for ch in name if ch.isalnum()), wid.upper())
        shutil.copyfile(path, os.path.join(sol, "Workflows", fn))
        wf_entries.append((wid, name, fn))
    # SolutionPackager layout: entity, role, workflow and relationship definitions live in their own folders;
    # Customizations.xml keeps empty placeholders for them and carries the connection references.
    for wid, name, fn in wf_entries:
        meta = ['<?xml version="1.0" encoding="utf-8"?>',
                '<Workflow WorkflowId="{%s}" Name=%s xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">' % (wid, quoteattr(name)),
                '  <JsonFileName>/Workflows/%s</JsonFileName>' % fn, '  <Type>1</Type>', '  <Subprocess>0</Subprocess>', '  <Category>5</Category>', '  <Mode>0</Mode>',
                '  <Scope>4</Scope>', '  <OnDemand>0</OnDemand>', '  <TriggerOnCreate>0</TriggerOnCreate>', '  <TriggerOnDelete>0</TriggerOnDelete>',
                '  <AsyncAutodelete>0</AsyncAutodelete>', '  <SyncWorkflowLogOnFailure>0</SyncWorkflowLogOnFailure>', '  <StateCode>0</StateCode>', '  <StatusCode>1</StatusCode>',
                '  <RunAs>1</RunAs>', '  <IsTransacted>1</IsTransacted>', '  <IntroducedVersion>%s</IntroducedVersion>' % SOLUTION_VERSION, '  <IsCustomizable>1</IsCustomizable>',
                '  <BusinessProcessType>0</BusinessProcessType>', '  <IsCustomProcessingStepAllowedForOtherPublishers>1</IsCustomProcessingStepAllowedForOtherPublishers>',
                '  <PrimaryEntity>none</PrimaryEntity>', '  <LocalizedNames><LocalizedName languagecode="1033" description=%s /></LocalizedNames>' % quoteattr(name), '</Workflow>', '']
        with open(os.path.join(sol, "Workflows", fn + ".data.xml"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(meta))
    cust = ['<?xml version="1.0" encoding="utf-8"?>', '<!-- GENERATED by tools/build.py from tools/schema.py. Do not edit by hand. -->',
            '<ImportExportXml xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" OrganizationVersion="9.2.0.0" OrganizationSchemaType="Standard" CRMServerServiceabilityVersion="9.2.0.0">',
            '  <Entities />', '  <Roles />', '  <Workflows />', '  <FieldSecurityProfiles />', '  <Templates />', '  <EntityMaps />',
            '  <EntityRelationships />', '  <OrganizationSettings />', '  <optionsets />', '  <CustomControls />', '  <EntityDataProviders />']
    cust += ['  <connectionreferences>']
    for ln, conn, disp, var in CONNECTION_REFERENCES:
        if var in ("both", "dataverse"):
            cust.append('    <connectionreference connectionreferencelogicalname="%s"><connectionreferencedisplayname>%s</connectionreferencedisplayname>'
                        '<connectorid>/providers/Microsoft.PowerApps/apis/%s</connectorid><iscustomizable>1</iscustomizable><statecode>0</statecode><statuscode>1</statuscode></connectionreference>'
                        % (ln, escape(disp), conn))
    cust += ['  </connectionreferences>', '  <Languages><Language>1033</Language></Languages>', '</ImportExportXml>', '']
    with open(os.path.join(sol, "Other", "Customizations.xml"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(cust))
    root = ['<?xml version="1.0" encoding="utf-8"?>', '<!-- GENERATED by tools/build.py from tools/schema.py. Do not edit by hand. -->',
            '<ImportExportXml version="9.2.0.0" SolutionPackageVersion="9.2" languagecode="1033" generatedBy="CrmLive" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">',
            '  <SolutionManifest>', '    <UniqueName>%s</UniqueName>' % SOLUTION_UNIQUE_NAME,
            '    <LocalizedNames><LocalizedName description="EELP Core" languagecode="1033" /></LocalizedNames>',
            '    <Descriptions><Description description="EELP Dataverse data model, security roles, environment variables and cloud flows." languagecode="1033" /></Descriptions>',
            '    <Version>%s</Version>' % SOLUTION_VERSION, '    <Managed>0</Managed>',
            '    <Publisher>', '      <UniqueName>%s</UniqueName>' % PUBLISHER_PREFIX,
            '      <LocalizedNames><LocalizedName description="EELP" languagecode="1033" /></LocalizedNames>',
            '      <Descriptions><Description description="Publisher of the EELP reference solution." languagecode="1033" /></Descriptions>',
            '      <EMailAddress xsi:nil="true"></EMailAddress>', '      <SupportingWebsiteUrl xsi:nil="true"></SupportingWebsiteUrl>',
            '      <CustomizationPrefix>%s</CustomizationPrefix>' % PUBLISHER_PREFIX, '      <CustomizationOptionValuePrefix>%d</CustomizationOptionValuePrefix>' % OPTION_VALUE_PREFIX,
            '      <Addresses />', '    </Publisher>', '    <RootComponents>']
    for t in tables:
        root.append('      <RootComponent type="1" schemaName="%s" behavior="0" />' % t["logicalName"])
    for role in matrix:
        root.append('      <RootComponent type="20" id="{%s}" behavior="0" />' % gid("role-" + role))
    for wid, name, fn in wf_entries:
        root.append('      <RootComponent type="29" id="{%s}" behavior="0" />' % wid)
    for sn, *_ in dv_env:
        root.append('      <RootComponent type="380" schemaName="%s" behavior="0" />' % sn)
    root += ['    </RootComponents>', '    <MissingDependencies />', '  </SolutionManifest>', '</ImportExportXml>', '']
    with open(os.path.join(sol, "Other", "Solution.xml"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(root))
    return tables
