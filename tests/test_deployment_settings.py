#!/usr/bin/env python3
"""Tests for tools/deployment_settings.py (deployment settings contract, templates and checker).

Run: python3 tests/test_deployment_settings.py        (or: python3 -m unittest discover -s tests -p "test_*.py")
Standard library only; no tenant access. Every value below is synthetic (contoso.com is a fictitious domain)."""
import copy, json, os, subprocess, sys, tempfile, unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import deployment_settings as D  # noqa: E402
import schema as S  # noqa: E402

TOOL = os.path.join(ROOT, "tools", "deployment_settings.py")
TEMPLATES = {"SharePoint": os.path.join(ROOT, "packaging", "deployment-settings.template.json"),
             "Dataverse": os.path.join(ROOT, "packaging", "deployment-settings.dataverse.template.json")}
FILL = {
    "ENVIRONMENT_DISPLAY_NAME": "Contoso EELP Pilot",
    "ENVIRONMENT_ID": "1b2c3d4e-5f60-4718-8a9b-0c1d2e3f4a5b",
    "ENVIRONMENT_URL": "https://contoso-eelp.crm5.dynamics.com/",
    "SITE_URL": "https://contoso.sharepoint.com/sites/EELP",
    "PNP_CLIENT_ID": "7e8f9a0b-1c2d-4e3f-9a4b-5c6d7e8f9a0b",
    "SERVICE_ACCOUNT_UPN": "svc-eelp@contoso.com",
    "ADMINISTRATOR_EMAIL": "eelp-admins@contoso.com",
    "HUMAN_RESOURCES_MAILBOX": "hr@contoso.com",
    "FINANCE_MAILBOX": "finance@contoso.com",
    "FINANCE_APPROVERS": "finance.lead@contoso.com;finance.deputy@contoso.com",
    "IT_SERVICE_MAILBOX": "it-service@contoso.com",
    "FACILITIES_MAILBOX": "facilities@contoso.com",
    "APPLICATION_URL": "https://apps.powerapps.com/play/e/1b2c3d4e-5f60-4718-8a9b-0c1d2e3f4a5b/a/2c3d4e5f-6071-4829-9bac-1d2e3f4a5b6c",
    "CONNECTION_ID_SHAREPOINTONLINE": "shared-sharepointonl-3f6a1c2e-0b9d-4e7a-8c5f-1a2b3c4d5e6f",
    "CONNECTION_ID_DATAVERSE": "shared-commondataser-4a7b2d3f-1c0e-4f8b-9d6a-2b3c4d5e6f7a",
    "CONNECTION_ID_OFFICE365OUTLOOK": "shared-office365-5b8c3e4a-2d1f-4a9c-8e7b-3c4d5e6f7a8b",
    "CONNECTION_ID_OFFICE365USERS": "shared-office365user-6c9d4f5b-3e2a-4b0d-9f8c-4d5e6f7a8b9c",
}


def filled(ds):
    text = D.template_text(ds)
    for k, v in FILL.items():
        text = text.replace("{{%s}}" % k, v)
    return json.loads(text)


def env(doc, name):
    return next(x for x in doc["EnvironmentVariables"] if x["SchemaName"] == name)


def conn(doc, name):
    return next(x for x in doc["ConnectionReferences"] if x["LogicalName"] == name)


class Base(unittest.TestCase):
    def assertOnlyError(self, doc, *needles, warnings=0):
        """The document has errors, every needle appears in them, and no unrelated error is reported."""
        r = D.check(doc)
        self.assertTrue(r.errors, "expected an error containing %r" % (needles,))
        for n in needles:
            self.assertTrue(any(n in e for e in r.errors), "no error contains %r; errors: %r" % (n, r.errors))
        for e in r.errors:
            self.assertTrue(any(n in e for n in needles), "unrelated error %r (expected only %r)" % (e, needles))
        if warnings is not None:
            self.assertEqual(len(r.warnings), warnings, r.warnings)
        return r


class TemplateTests(Base):
    def test_committed_templates_equal_generated_output(self):
        for ds, path in TEMPLATES.items():
            with open(path, encoding="utf-8") as fh:
                self.assertEqual(fh.read(), D.template_text(ds), "%s is stale: run python3 tools/deployment_settings.py template --data-source %s --out %s" % (path, ds, os.path.relpath(path, ROOT)))

    def test_templates_fail_only_on_unfilled_values(self):
        for ds, path in TEMPLATES.items():
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            r = D.check_text(text)
            self.assertTrue(r.errors)
            self.assertTrue(all("unfilled value" in e for e in r.errors), r.errors)
            tokens = text.count("{{") - D.template(ds)["$comment"].count("{{")
            self.assertEqual(len(r.errors), tokens)

    def test_every_schema_variable_has_a_value_rule(self):
        for n, *_ in S.ENV_VARS:
            self.assertIsNotNone(D.rule_for(n), "%s has no value rule in tools/deployment_settings.py" % n)

    def test_contract_follows_schema_scopes(self):
        for ds, scopes in (("SharePoint", ("both", "sharepoint")), ("Dataverse", ("both", "dataverse"))):
            c = D.contract(ds)
            self.assertEqual([e["schema"] for e in c["env"]], [n for n, _, _, _, _, sc in S.ENV_VARS if sc in scopes])
            self.assertEqual([x["logical"] for x in c["conns"]], [n for n, _, _, sc in S.CONNECTION_REFERENCES if sc in scopes])
            t = D.template(ds)
            self.assertEqual(len(t["EnvironmentVariables"]), len(c["env"]))
            self.assertEqual(len(t["ConnectionReferences"]), len(c["conns"]))
        self.assertEqual(D.contract("SharePoint")["principals"], [g for g, _ in S.GROUPS])
        self.assertEqual(D.contract("Dataverse")["principals"], list(S.DV_ROLE_NAMES))

    def test_templates_hold_no_reference_tenant_value(self):
        for path in TEMPLATES.values():
            with open(path, encoding="utf-8") as fh:
                low = fh.read().lower()
            for ref in D.reference_values():
                self.assertNotIn(ref, low)


class InventoryTests(unittest.TestCase):
    def test_inventory_names_every_component(self):
        with open(os.path.join(ROOT, "docs", "packaging-inventory.md"), encoding="utf-8") as fh:
            doc = fh.read()
        flows = []
        for f in sorted(os.listdir(os.path.join(ROOT, "flow"))):
            if f.endswith(".json") and f not in ("environment-variables.json", "test-cases.json"):
                with open(os.path.join(ROOT, "flow", f), encoding="utf-8") as fh:
                    flows.append(json.load(fh)["properties"]["displayName"])
        self.assertEqual(len(flows), 13)
        names = flows + [l["title"] for l in S.LISTS] + [S.LIBRARY["title"]] + [n for n, *_ in S.ENV_VARS] + [n for n, *_ in S.CONNECTION_REFERENCES] + [g for g, _ in S.GROUPS] + list(S.DV_ROLE_NAMES)
        for n in names:
            self.assertIn(n, doc, "docs/packaging-inventory.md does not name %s" % n)
        with open(os.path.join(ROOT, "dataverse", "tables.json"), encoding="utf-8") as fh:
            for t in json.load(fh)["tables"]:
                self.assertIn("`%s`" % t["logicalName"], doc)


class ValidFileTests(Base):
    def test_filled_sharepoint_passes_without_warning(self):
        r = D.check(filled("SharePoint"))
        self.assertEqual(r.errors, [])
        self.assertEqual(r.warnings, [])

    def test_filled_dataverse_passes_with_experimental_warning(self):
        r = D.check(filled("Dataverse"))
        self.assertEqual(r.errors, [])
        self.assertEqual(len(r.warnings), 1)
        self.assertIn("experimental", r.warnings[0])

    def test_default_environment_id_is_accepted(self):
        d = filled("SharePoint")
        d["environment"]["id"] = "Default-" + FILL["ENVIRONMENT_ID"]
        self.assertEqual(D.check(d).errors, [])


class StructureFailures(Base):
    def test_malformed_json(self):
        r = D.check_text('{"dataSource": "SharePoint",')
        self.assertEqual(len(r.errors), 1)
        self.assertIn("malformed JSON", r.errors[0])

    def test_duplicate_json_key(self):
        text = json.dumps(filled("SharePoint"))[:-1] + ', "dataSource": "Dataverse"}'
        r = D.check_text(text)
        self.assertIn("duplicate key", r.errors[0])

    def test_root_must_be_object(self):
        self.assertIn("JSON object", D.check([1, 2]).errors[0])

    def test_unknown_top_level_key_fails(self):
        d = filled("SharePoint")
        d["siteURL"] = FILL["SITE_URL"]
        self.assertOnlyError(d, "siteURL: unknown key")

    def test_unknown_nested_key_fails(self):
        d = filled("SharePoint")
        d["environment"]["region"] = "asia"
        self.assertOnlyError(d, "environment.region: unknown key")

    def test_missing_top_level_section(self):
        d = filled("SharePoint")
        del d["serviceAccount"]
        self.assertOnlyError(d, "serviceAccount: missing")

    def test_missing_nested_field(self):
        d = filled("SharePoint")
        del d["sharePoint"]["pnpClientId"]
        self.assertOnlyError(d, "sharePoint.pnpClientId: missing")

    def test_release_mismatch(self):
        d = filled("SharePoint")
        d["release"] = "1.2.0.0"
        self.assertOnlyError(d, "does not match the repository release")

    def test_settings_format_mismatch(self):
        d = filled("SharePoint")
        d["settingsFormat"] = "pac"
        self.assertOnlyError(d, "settingsFormat")

    def test_sharepoint_section_in_dataverse_file_fails(self):
        d = filled("Dataverse")
        d["sharePoint"] = {"siteUrl": FILL["SITE_URL"], "pnpClientId": FILL["PNP_CLIENT_ID"]}
        self.assertOnlyError(d, "sharePoint: unknown key", warnings=1)


class DataSourceFailures(Base):
    def test_wrong_case_gets_exact_spelling_hint(self):
        d = filled("SharePoint")
        d["dataSource"] = "sharepoint"
        r = self.assertOnlyError(d, "exact spelling 'SharePoint'")
        self.assertEqual(len(r.errors), 1)

    def test_unknown_data_source(self):
        d = filled("SharePoint")
        d["dataSource"] = "Excel"
        self.assertOnlyError(d, "'Excel' is not a data source")

    def test_missing_data_source(self):
        d = filled("SharePoint")
        del d["dataSource"]
        self.assertOnlyError(d, "None is not a data source")


class EnvironmentVariableFailures(Base):
    def test_missing_variable(self):
        d = filled("SharePoint")
        d["EnvironmentVariables"] = [x for x in d["EnvironmentVariables"] if x["SchemaName"] != "eelp_FinanceMailbox"]
        self.assertOnlyError(d, "EnvironmentVariables[eelp_FinanceMailbox]: missing")

    def test_variable_of_other_data_source(self):
        d = filled("Dataverse")
        d["EnvironmentVariables"].append({"SchemaName": "eelp_SiteUrl", "Value": FILL["SITE_URL"]})
        self.assertOnlyError(d, "used only by the other data source", warnings=1)

    def test_unknown_variable(self):
        d = filled("SharePoint")
        d["EnvironmentVariables"].append({"SchemaName": "eelp_SiteURL", "Value": FILL["SITE_URL"]})
        self.assertOnlyError(d, "is not an EELP environment variable")

    def test_duplicate_variable(self):
        d = filled("SharePoint")
        d["EnvironmentVariables"].append(copy.deepcopy(env(d, "eelp_HumanResourcesMailbox")))
        self.assertOnlyError(d, "listed twice")

    def test_unknown_key_in_variable(self):
        d = filled("SharePoint")
        env(d, "eelp_FinanceMailbox")["DefaultValue"] = "x"
        self.assertOnlyError(d, "unknown key")

    def test_missing_and_empty_value(self):
        d = filled("SharePoint")
        del env(d, "eelp_FinanceMailbox")["Value"]
        env(d, "eelp_ItServiceMailbox")["Value"] = "  "
        self.assertOnlyError(d, "Value is missing", "Value is empty")

    def test_value_must_be_string(self):
        d = filled("SharePoint")
        env(d, "eelp_VisitorRetentionDays")["Value"] = 30
        self.assertOnlyError(d, "Value must be a string")

    def test_unfilled_token_left_in(self):
        d = filled("SharePoint")
        env(d, "eelp_FacilitiesMailbox")["Value"] = "{{FACILITIES_MAILBOX}}"
        self.assertOnlyError(d, "unfilled value '{{FACILITIES_MAILBOX}}'")

    def test_angle_bracket_value_left_in(self):
        d = filled("SharePoint")
        env(d, "eelp_FacilitiesMailbox")["Value"] = "<facilities mailbox>"
        self.assertOnlyError(d, "unfilled value")

    def test_half_token_left_in(self):
        d = filled("SharePoint")
        env(d, "eelp_FacilitiesMailbox")["Value"] = "facilities@contoso.com}}"
        self.assertOnlyError(d, "unfilled value")  # value rules are skipped while a token is left

    def test_invalid_email(self):
        d = filled("SharePoint")
        env(d, "eelp_HumanResourcesMailbox")["Value"] = "hr.contoso.com"
        self.assertOnlyError(d, "not a valid email address")

    def test_reserved_example_domain(self):
        d = filled("SharePoint")
        env(d, "eelp_AdministratorEmail")["Value"] = "eelp-administrators@example.com"
        self.assertOnlyError(d, "reserved example domain")

    def test_uppercase_email_warns(self):
        d = filled("SharePoint")
        env(d, "eelp_FinanceMailbox")["Value"] = "Finance@contoso.com"
        r = D.check(d)
        self.assertEqual(r.errors, [])
        self.assertTrue(any("lowercase" in w for w in r.warnings))

    def test_finance_approvers_list(self):
        d = filled("SharePoint")
        env(d, "eelp_FinanceApprovers")["Value"] = "a@contoso.com;;b@contoso.com"
        self.assertOnlyError(d, "empty entry")
        env(d, "eelp_FinanceApprovers")["Value"] = "a@contoso.com;A@contoso.com"
        self.assertOnlyError(d, "listed twice", warnings=None)

    def test_site_url_rules(self):
        for bad, needle in (("http://contoso.sharepoint.com/sites/EELP", "not a valid https URL"),
                            ("https://contoso-my.sharepoint.com/sites/EELP", "not a SharePoint Online site host"),
                            ("https://contoso.sharepoint.com/personal/x", "must be the site address"),
                            ("https://contoso.sharepoint.com/sites/EELP/SitePages/Home.aspx", "must be the site address"),
                            ("https://contoso.sharepoint.com/sites/EELP?web=1", "must be the site address"),
                            ("https://intranet.contoso.com/sites/EELP", "not a SharePoint Online site host")):
            d = filled("SharePoint")
            d["sharePoint"]["siteUrl"] = bad
            env(d, "eelp_SiteUrl")["Value"] = bad
            self.assertOnlyError(d, needle)

    def test_site_url_mismatch(self):
        d = filled("SharePoint")
        env(d, "eelp_SiteUrl")["Value"] = "https://contoso.sharepoint.com/sites/EELPTest"
        self.assertOnlyError(d, "differs from sharePoint.siteUrl")

    def test_application_url_must_be_deep_link(self):
        d = filled("SharePoint")
        env(d, "eelp_ApplicationUrl")["Value"] = "https://apps.powerapps.com/"
        self.assertOnlyError(d, "not a deep link")

    def test_approvals_center_url_https(self):
        d = filled("SharePoint")
        env(d, "eelp_ApprovalsCenterUrl")["Value"] = "make.powerautomate.com/approvals"
        self.assertOnlyError(d, "not a valid https URL")

    def test_thresholds(self):
        for bad, needle in (("IDR:500000:15000000;USD:50:1000;EUR:50:1000", "SGD of the Currency Code column has no entry"),
                            ("IDR:500000:15000000;USD:50:1000;EUR:50:1000;SGD:70:1300;JPY:1:2", "JPY is not a value"),
                            ("IDR:500000;USD:50:1000;EUR:50:1000;SGD:70:1300", ("must be code:receipt:finance", "IDR of the Currency Code column has no entry")),
                            ("IDR:abc:15000000;USD:50:1000;EUR:50:1000;SGD:70:1300", ("not a number", "IDR of the Currency Code column has no entry")),
                            ("IDR:-1:15000000;USD:50:1000;EUR:50:1000;SGD:70:1300", "negative threshold"),
                            ("IDR:1:2;IDR:1:2;USD:50:1000;EUR:50:1000;SGD:70:1300", "listed twice")):
            d = filled("SharePoint")
            env(d, "eelp_ExpenseThresholds")["Value"] = bad
            self.assertOnlyError(d, *(needle if isinstance(needle, tuple) else (needle,)))

    def test_threshold_receipt_above_finance_warns(self):
        d = filled("SharePoint")
        env(d, "eelp_ExpenseThresholds")["Value"] = "IDR:500000:100;USD:50:1000;EUR:50:1000;SGD:70:1300"
        r = D.check(d)
        self.assertEqual(r.errors, [])
        self.assertTrue(any("receipt threshold is above" in w for w in r.warnings))

    def test_numbers(self):
        for name, bad, needle in (("eelp_VisitorRetentionDays", "0", "whole number"), ("eelp_VisitorRetentionDays", "1.5", "whole number"),
                                  ("eelp_VisitorRetentionDays", "thirty", "not a number"), ("eelp_MaxAttachmentMegabytes", "0", "greater than 0")):
            d = filled("SharePoint")
            env(d, name)["Value"] = bad
            self.assertOnlyError(d, needle)

    def test_attachment_limit_per_data_source(self):
        d = filled("SharePoint")
        env(d, "eelp_MaxAttachmentMegabytes")["Value"] = "20"
        self.assertEqual(D.check(d).errors, [])
        d = filled("Dataverse")
        env(d, "eelp_MaxAttachmentMegabytes")["Value"] = "20"
        self.assertOnlyError(d, "maximum of the Dataverse file columns", warnings=1)

    def test_list_title_must_match_template(self):
        d = filled("SharePoint")
        env(d, "eelp_ListLeaveRequests")["Value"] = "Leave"
        self.assertOnlyError(d, "differs from the title 'Leave Requests'")


class ConnectionReferenceFailures(Base):
    def test_unmapped_reference(self):
        d = filled("SharePoint")
        d["ConnectionReferences"] = [x for x in d["ConnectionReferences"] if x["LogicalName"] != "eelp_Office365Users"]
        self.assertOnlyError(d, "ConnectionReferences[eelp_Office365Users]: missing: the connection reference is not mapped")

    def test_empty_connection_id(self):
        d = filled("SharePoint")
        conn(d, "eelp_SharePointOnline")["ConnectionId"] = ""
        self.assertOnlyError(d, "ConnectionId is empty")

    def test_connection_id_with_space(self):
        d = filled("SharePoint")
        conn(d, "eelp_SharePointOnline")["ConnectionId"] = "shared sharepoint"
        self.assertOnlyError(d, "white space")

    def test_wrong_connector(self):
        d = filled("SharePoint")
        conn(d, "eelp_Office365Outlook")["ConnectorId"] = "/providers/Microsoft.PowerApps/apis/shared_outlook"
        self.assertOnlyError(d, "ConnectorId")

    def test_reference_of_other_data_source(self):
        d = filled("SharePoint")
        d["ConnectionReferences"].append({"LogicalName": "eelp_Dataverse", "ConnectionId": "x1", "ConnectorId": D.CONNECTOR_PREFIX + "shared_commondataserviceforapps"})
        self.assertOnlyError(d, "used only by the other data source")

    def test_unknown_reference(self):
        d = filled("SharePoint")
        d["ConnectionReferences"].append({"LogicalName": "eelp_Approvals", "ConnectionId": "x1", "ConnectorId": D.CONNECTOR_PREFIX + "shared_approvals"})
        self.assertOnlyError(d, "is not an EELP connection reference")

    def test_unfilled_connection_id(self):
        d = filled("Dataverse")
        conn(d, "eelp_Dataverse")["ConnectionId"] = "{{CONNECTION_ID_DATAVERSE}}"
        self.assertOnlyError(d, "unfilled value", warnings=1)


class PrincipalFailures(Base):
    def test_invalid_group_name(self):
        d = filled("SharePoint")
        d["securityGroups"][2] = "EELP Human Resources"
        self.assertOnlyError(d, "'EELP Human Resources' is not an EELP SharePoint group", "'EELP HR' is missing")

    def test_group_name_wrong_case(self):
        d = filled("SharePoint")
        d["securityGroups"][0] = "eelp employees"
        self.assertOnlyError(d, "exact spelling 'EELP Employees'", "'EELP Employees' is missing")

    def test_duplicate_group(self):
        d = filled("SharePoint")
        d["securityGroups"].append("EELP HR")
        self.assertOnlyError(d, "listed twice")

    def test_invalid_role_name(self):
        d = filled("Dataverse")
        d["securityRoles"] = [x.replace("EELP Administrator", "EELP Administrators") for x in d["securityRoles"]]
        self.assertOnlyError(d, "'EELP Administrators' is not an EELP Dataverse security role", "'EELP Administrator' is missing", warnings=1)

    def test_group_list_in_dataverse_file(self):
        d = filled("Dataverse")
        d["securityGroups"] = [g for g, _ in S.GROUPS]
        self.assertOnlyError(d, "securityGroups: unknown key", warnings=1)

    def test_principals_not_a_list(self):
        d = filled("SharePoint")
        d["securityGroups"] = "EELP HR"
        self.assertOnlyError(d, "must be a list of names")


class IdentifierAndUrlFailures(Base):
    def test_environment_id(self):
        d = filled("SharePoint")
        d["environment"]["id"] = "contoso-dev"
        self.assertOnlyError(d, "not an environment ID")

    def test_environment_url(self):
        for bad, needle in (("https://contoso.sharepoint.com/", "not an environment URL"), ("http://contoso.crm.dynamics.com/", "not a valid https URL"),
                            ("https://contoso.crm.dynamics.com/main.aspx", "not an environment URL")):
            d = filled("SharePoint")
            d["environment"]["url"] = bad
            self.assertOnlyError(d, needle)

    def test_client_id(self):
        d = filled("SharePoint")
        d["sharePoint"]["pnpClientId"] = "eelp-pnp-app"
        self.assertOnlyError(d, "not an application (client) ID GUID")

    def test_all_zero_guid(self):
        d = filled("SharePoint")
        d["sharePoint"]["pnpClientId"] = "00000000-0000-0000-0000-000000000000"
        self.assertOnlyError(d, "all-zero GUID")

    def test_service_account(self):
        d = filled("SharePoint")
        d["serviceAccount"] = "svc-eelp"
        self.assertOnlyError(d, "not a valid email address")

    def test_empty_display_name(self):
        d = filled("SharePoint")
        d["environment"]["displayName"] = ""
        self.assertOnlyError(d, "must be a non-empty string")


class SafetyFailures(Base):
    def test_secret_key_refused(self):
        d = filled("SharePoint")
        d["sharePoint"]["client" + "Secret"] = "abc"
        self.assertOnlyError(d, "keys that hold secrets", "unknown key")

    def test_secret_like_value_refused(self):
        d = filled("SharePoint")
        d["environment"]["displayName"] = "e" + "yJ" + "a" * 24 + "." + "b" * 12 + "." + "c" * 12
        self.assertOnlyError(d, "looks like a secret")

    def test_reference_tenant_values_refused(self):
        d = filled("SharePoint")
        d["sharePoint"]["siteUrl"] = S.SITE_URL_EXAMPLE
        env(d, "eelp_SiteUrl")["Value"] = S.SITE_URL_EXAMPLE
        self.assertOnlyError(d, "the repository reference site")
        d = filled("SharePoint")
        d["environment"]["id"] = S.LIVE_ENVIRONMENT_ID
        self.assertOnlyError(d, "the repository reference environment ID")
        d = filled("SharePoint")
        env(d, "eelp_ApplicationUrl")["Value"] = "https://apps.powerapps.com/play/e/x/a/" + S.LIVE_APP_ID
        self.assertOnlyError(d, "the repository reference app ID")


class EdgeCaseTests(Base):
    """Session 4 edge cases. Each test marked 'fix' failed (no error, or a crash) before the change to
    tools/deployment_settings.py in the same commit; the others pin behaviour that was already correct."""

    def assertErrors(self, doc, required, *allowed):
        """An error contains `required`; every error contains `required` or one of `allowed` (follow-on errors of the same value)."""
        r = D.check(doc)
        self.assertTrue(any(required in e for e in r.errors), "no error contains %r; errors: %r" % (required, r.errors))
        for e in r.errors:
            self.assertTrue(any(n in e for n in (required,) + allowed), "unrelated error %r" % e)
        return r

    def test_fix_number_rules_refuse_what_float_accepts(self):
        # before: 'nan' and 'inf' crashed the checker (int() of NaN/Infinity); the rest passed as valid numbers
        for name in ("eelp_VisitorRetentionDays", "eelp_MaxAttachmentMegabytes"):
            for bad in ("nan", "NaN", "inf", "-Infinity", "1e3", "1_000", "+30", "\u0663\u0660", "\uff13\uff10", "30.", ".5", "0x1E"):
                with self.subTest(name=name, value=bad):
                    d = filled("SharePoint")
                    env(d, name)["Value"] = bad
                    self.assertOnlyError(d, "is not a number")

    def test_fix_threshold_numbers_refuse_nan_and_non_ascii_digits(self):
        for bad in ("nan:nan", "inf:inf", "1e3:2e3", "\u0665:\u0661\u0660"):
            with self.subTest(value=bad):
                d = filled("SharePoint")
                env(d, "eelp_ExpenseThresholds")["Value"] = "IDR:%s;USD:50:1000;EUR:50:1000;SGD:70:1300" % bad
                self.assertOnlyError(d, "not a number", "IDR of the Currency Code column has no entry")

    def test_fix_threshold_with_space_refused(self):
        # before: passed; the flow splits at ';' and matches startsWith(item(), 'USD:'), so ' USD:...' is never found
        for bad in ("IDR:500000:15000000; USD:50:1000;EUR:50:1000;SGD:70:1300", "IDR: 500000:15000000;USD:50:1000;EUR:50:1000;SGD:70:1300"):
            d = filled("SharePoint")
            env(d, "eelp_ExpenseThresholds")["Value"] = bad
            self.assertOnlyError(d, "contains white space")

    def test_fix_finance_approvers_with_space_refused(self):
        # before: passed; the flow splits at ';' without trimming, so ' b@...' never matches the Editor of the queue item
        d = filled("SharePoint")
        env(d, "eelp_FinanceApprovers")["Value"] = "finance.lead@contoso.com; finance.deputy@contoso.com"
        self.assertOnlyError(d, "white space around an entry")

    def test_fix_leading_or_trailing_white_space_refused(self):
        # before: passed for free-text and number fields (float() strips), e.g. a display name the guard asks to type exactly
        for setter in (lambda d: d["environment"].__setitem__("displayName", " Contoso EELP Pilot"),
                       lambda d: d["environment"].__setitem__("displayName", "Contoso EELP Pilot "),
                       lambda d: env(d, "eelp_VisitorRetentionDays").__setitem__("Value", " 30")):
            d = filled("SharePoint")
            setter(d)
            self.assertErrors(d, "leading or trailing white space", "is not a number")

    def test_fix_control_and_invisible_characters_refused(self):
        # before: a trailing line break passed in email and GUID values ('$' matches before a final newline),
        # a tab passed in URLs (urlsplit drops it), zero-width and no-break spaces passed everywhere
        cases = (("U+000A", lambda d: env(d, "eelp_FinanceMailbox").__setitem__("Value", "finance@contoso.com\n")),
                 ("U+0009", lambda d: env(d, "eelp_ApprovalsCenterUrl").__setitem__("Value", "https://make.powerautomate.com/approvals\t")),
                 ("U+200B ZERO WIDTH SPACE", lambda d: d["environment"].__setitem__("displayName", "Contoso EELP\u200b Pilot")),
                 ("U+00A0 NO-BREAK SPACE", lambda d: d["environment"].__setitem__("displayName", "Contoso\u00a0EELP Pilot")),
                 ("U+FEFF", lambda d: conn(d, "eelp_SharePointOnline").__setitem__("ConnectionId", "\ufeff" + FILL["CONNECTION_ID_SHAREPOINTONLINE"])),
                 ("U+202E", lambda d: d.__setitem__("serviceAccount", "svc-eelp@contoso.com\u202e")))
        for code, setter in cases:
            with self.subTest(code=code):
                d = filled("SharePoint")
                setter(d)
                self.assertErrors(d, code, "not a valid")

    def test_fix_anchors_refuse_a_final_line_break(self):
        # before: EMAIL_RE.match and GUID_RE.match accepted 'value\n'; the value rules now use fullmatch
        r = D.Report()
        D.check_email(r, "x", "finance@contoso.com\n")
        self.assertTrue(any("not a valid email address" in e for e in r.errors), r.errors)
        d = filled("SharePoint")
        d["environment"]["id"] = FILL["ENVIRONMENT_ID"] + "\n"
        self.assertOnlyError(d, "U+000A", "not an environment ID")
        d = filled("SharePoint")
        d["sharePoint"]["pnpClientId"] = FILL["PNP_CLIENT_ID"] + "\n"
        self.assertOnlyError(d, "U+000A", "not an application (client) ID GUID")

    def test_fix_embedded_and_nested_fill_in_tokens(self):
        # before: '<client> EELP Pilot', '<<ENVIRONMENT>>' and '{ {NAME} }' passed as display names
        for bad in ("<client> EELP Pilot", "<<ENVIRONMENT_DISPLAY_NAME>>", "{ {ENVIRONMENT_DISPLAY_NAME} }", "{{{ENVIRONMENT_DISPLAY_NAME}}}",
                    "Contoso {{ENVIRONMENT}} Pilot", "{{ENVIRONMENT_DISPLAY_NAME", "ENVIRONMENT_DISPLAY_NAME}}"):
            with self.subTest(value=bad):
                d = filled("SharePoint")
                d["environment"]["displayName"] = bad
                self.assertOnlyError(d, "unfilled value")
        d = filled("SharePoint")
        d["sharePoint"]["siteUrl"] = "https://<tenant>.sharepoint.com/sites/EELP"
        env(d, "eelp_SiteUrl")["Value"] = "https://<tenant>.sharepoint.com/sites/EELP"
        r = self.assertOnlyError(d, "unfilled value")  # reported as unfilled, not as a malformed host
        self.assertEqual(len(r.errors), 2)

    def test_fix_padded_token_reported_once_as_unfilled(self):
        # before: ' <finance mailbox> ' was reported as unfilled and also ran the email rule ('not a valid email address')
        d = filled("SharePoint")
        env(d, "eelp_FinanceMailbox")["Value"] = " <finance mailbox> "
        r = self.assertOnlyError(d, "unfilled value", "leading or trailing white space")
        self.assertFalse(any("not a valid email" in e for e in r.errors))

    def test_fix_email_length_limits(self):
        ok = ("a" * 64 + "@contoso.com", "hr@" + "d" * 63 + ".contoso.com", "a" * 64 + "@" + ".".join(["b" * 61] * 3) + ".com")
        self.assertEqual(len(ok[2]), 254)
        for v in ok:
            with self.subTest(value=v[:20]):
                d = filled("SharePoint")
                env(d, "eelp_FinanceMailbox")["Value"] = v
                self.assertEqual(D.check(d).errors, [])
        for v in ("a" * 65 + "@contoso.com", "hr@" + "d" * 64 + ".contoso.com", "a" * 64 + "@" + ".".join(["b" * 61] * 3) + ".comx"):
            with self.subTest(value=v[:20]):
                d = filled("SharePoint")
                env(d, "eelp_FinanceMailbox")["Value"] = v
                self.assertOnlyError(d, "length limits")

    def test_fix_byte_order_mark_accepted(self):
        # before: a file saved by Windows Notepad with a byte order mark was refused as malformed JSON
        text = "\ufeff" + json.dumps(filled("SharePoint"))
        self.assertEqual(D.check_text(text).errors, [])
        self.assertEqual(D.parse(text)["dataSource"], "SharePoint")
        self.assertIn("malformed JSON", D.check_text("\ufeff\ufeff" + json.dumps(filled("SharePoint"))).errors[0])

    def test_covered_duplicate_keys_nested_and_escaped(self):
        text = json.dumps(filled("SharePoint"))
        nested = text.replace('"SchemaName": "eelp_FinanceMailbox", "Value": "finance@contoso.com"',
                              '"SchemaName": "eelp_FinanceMailbox", "Value": "other@contoso.com", "Value": "finance@contoso.com"')
        self.assertNotEqual(nested, text)
        self.assertIn("duplicate key 'Value'", D.check_text(nested).errors[0])
        escaped = text[:-1] + ', "data\\u0053ource": "SharePoint"}'  # the escape decodes to dataSource
        self.assertIn("duplicate key 'dataSource'", D.check_text(escaped).errors[0])

    def test_unicode_letters_accepted_lookalikes_refused_fix_for_no_break_space(self):
        d = filled("SharePoint")
        d["environment"]["displayName"] = "Contoso EELP D\u00e9mo \u6771\u4eac"
        self.assertEqual(D.check(d).errors, [])
        d = filled("SharePoint")
        env(d, "eelp_FinanceMailbox")["Value"] = "finance@c\u043entoso.com"  # Cyrillic o
        self.assertOnlyError(d, "not a valid email address")
        d = filled("SharePoint")
        d["securityGroups"][2] = "EELP\u00a0HR"
        self.assertOnlyError(d, "U+00A0", "is not an EELP SharePoint group", "'EELP HR' is missing")

    def test_covered_whitespace_only_values(self):
        d = filled("SharePoint")
        d["environment"]["displayName"] = "   "
        d["sharePoint"]["pnpClientId"] = "\t"
        r = self.assertErrors(d, "must be a non-empty string", "U+0009", "not an application (client) ID GUID")
        self.assertEqual(sum("must be a non-empty string" in e for e in r.errors), 2)
        d = filled("SharePoint")
        conn(d, "eelp_Office365Users")["ConnectionId"] = "   "
        self.assertOnlyError(d, "ConnectionId is empty")

    def test_covered_number_boundaries(self):
        for name, value, ok, ds in (("eelp_VisitorRetentionDays", "1", True, "SharePoint"), ("eelp_VisitorRetentionDays", "0", False, "SharePoint"),
                                    ("eelp_MaxAttachmentMegabytes", "0.1", True, "SharePoint"), ("eelp_MaxAttachmentMegabytes", "10", True, "Dataverse"),
                                    ("eelp_MaxAttachmentMegabytes", "10.5", False, "Dataverse"), ("eelp_VisitorRetentionDays", "-1", False, "SharePoint")):
            with self.subTest(name=name, value=value, ds=ds):
                d = filled(ds)
                env(d, name)["Value"] = value
                self.assertEqual(D.check(d).errors == [], ok, D.check(d).errors)


class CommandLineTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, TOOL] + list(args), capture_output=True, text=True, timeout=60)

    def write(self, doc):
        fd, path = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(doc if isinstance(doc, str) else json.dumps(doc))
        self.addCleanup(os.remove, path)
        return path

    def test_exit_codes(self):
        ok = self.run_cli("check", self.write(filled("SharePoint")))
        self.assertEqual(ok.returncode, 0, ok.stdout)
        self.assertIn("PASSED: 0 error(s), 0 warning(s)", ok.stdout)
        bad = self.run_cli("check", TEMPLATES["SharePoint"])
        self.assertEqual(bad.returncode, 1)
        self.assertIn("FAILED", bad.stdout)
        broken = self.run_cli("check", self.write("{not json"))
        self.assertEqual(broken.returncode, 1)
        self.assertIn("malformed JSON", broken.stdout)
        missing = self.run_cli("check", os.path.join(ROOT, "packaging", "absent.json"))
        self.assertEqual(missing.returncode, 2)

    def test_strict_turns_warnings_into_failure(self):
        path = self.write(filled("Dataverse"))
        self.assertEqual(self.run_cli("check", path).returncode, 0)
        strict = self.run_cli("check", path, "--strict")
        self.assertEqual(strict.returncode, 1)
        self.assertIn("(--strict)", strict.stdout)

    def test_template_command_matches_committed_file(self):
        out = self.run_cli("template", "--data-source", "Dataverse")
        self.assertEqual(out.returncode, 0)
        with open(TEMPLATES["Dataverse"], encoding="utf-8") as fh:
            self.assertEqual(out.stdout, fh.read())


if __name__ == "__main__":
    unittest.main(verbosity=2)
