"""Persona simulator of the EELP canvas app specifications.

Reads the generated specifications as text (no generator import), evaluates the role gates of App.OnStart for each
persona in tests/app_scenarios.json, and checks the expectations: navigation items, home roles and the default role,
saved views, the default view of every list screen, which operations figures the persona sees, that every visible
figure and home tile opens a list screen, view and filter chip the persona can use, and which screens send the persona
back (OnVisible guards). Exit code 1 on any failure.

Usage: python3 tests/app_scenarios.py"""
import json, os, re, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SPECS = ["app/app-spec-sharepoint.md", "app/app-spec-dataverse.md", "app/app-spec.md"]


class Gate:
    """Evaluates the boolean Power Fx used by the role gates: variables, varContext.<key> = "<text>", !IsBlank(varContext),
    true, false, !, &&, || and brackets; If(cond, "a", cond, "b", "c") chains for defaults."""
    TOK = re.compile(r'\s*(varContext\.(\w+) = "([^"]*)"|!IsBlank\(varContext\)|var\w+|true|false|&&|\|\||!|\(|\)|"[^"]*"|,|If\()')

    def __init__(self, ctx, env):
        self.ctx, self.env = ctx, env

    def tokens(self, text):
        out, pos = [], 0
        while pos < len(text.rstrip()):
            m = self.TOK.match(text, pos)
            if not m:
                raise ValueError("unsupported gate expression at %r in %r" % (text[pos:pos + 30], text))
            out.append(m)
            pos = m.end()
        return out

    def value(self, text):
        self.t, self.i = self.tokens(text), 0
        v = self.expr()
        if self.i != len(self.t):
            raise ValueError("trailing tokens in %r" % text)
        return v

    def peek(self):
        return self.t[self.i].group(1) if self.i < len(self.t) else None

    def take(self):
        self.i += 1
        return self.t[self.i - 1]

    def expr(self):
        v = self.conj()
        while self.peek() == "||":
            self.take()
            r = self.conj()
            v = v or r
        return v

    def conj(self):
        v = self.unary()
        while self.peek() == "&&":
            self.take()
            r = self.unary()
            v = v and r
        return v

    def unary(self):
        if self.peek() == "!":
            self.take()
            return not self.unary()
        return self.atom()

    def atom(self):
        m = self.take()
        tok = m.group(1)
        if tok == "(":
            v = self.expr()
            assert self.take().group(1) == ")"
            return v
        if tok == "If(":  # If(c1, v1, c2, v2, ..., default): every branch is parsed, the first true condition wins
            result, found = None, False
            while True:
                a = self.expr()
                if self.peek() == ")":
                    self.take()
                    return result if found else a
                assert self.take().group(1) == ","
                b = self.expr()
                if a is True and not found:
                    result, found = b, True
                if self.peek() == ")":
                    self.take()
                    return result if found else None
                assert self.take().group(1) == ","
        if tok.startswith('"'):
            return tok[1:-1]
        if tok in ("true", "false"):
            return tok == "true"
        if tok == "!IsBlank(varContext)":
            return self.ctx is not None
        if m.group(2):
            return str(self.ctx.get(m.group(2), "")).lower() == m.group(3).lower() if self.ctx else False
        if tok not in self.env:
            raise ValueError("unknown variable %s" % tok)
        return self.env[tok]


def section(spec, heading):
    m = re.search(r"^### %s\n(.*?)(?=^### |^## )" % re.escape(heading), spec, re.S | re.M)
    rows = []
    for line in (m.group(1).splitlines() if m else []):
        if line.startswith("| ") and not line.startswith("|---"):
            rows.append([x.strip().strip("`") for x in line.strip().strip("|").split(" | ")])
    return rows[1:]


def model(spec):
    blocks = re.findall(r"```powerfx\n(.*?)\n```", spec, re.S)
    onstart = next(b for b in blocks if "Set(varUserEmail" in b)
    secs = {m.group(1): m.group(2) for m in re.finditer(r"^### 9\.\d+ .+? \(`(scr\w+)`\)\n(.*?)(?=^### 9\.|^## 10\.)", spec, re.S | re.M)}
    m_ = {}
    m_["roles"] = re.findall(r"^Set\((varContextLoaded|varIsHr|varIsFinance|varIsAdministrator|varIsManager|varCanViewOperations), (.*)\);?$", onstart, re.M)
    m_["nav"] = re.findall(r'\{Key: "(\w+)", Label: "[^"]*", Section: "[^"]*", SectionStart: \w+, Icon: \w+, IconDark: \w+, Primary: \w+, Show: ([^}]*)\}', onstart)
    m_["views"] = re.findall(r'\{Screen: "(\w\w)", Label: "([^"]+)", Show: ([^}]*)\}', onstart)
    m_["personas"] = re.findall(r'\{Value: "([^"]+)", Show: ([^}]*)\}', re.search(r"ClearCollect\(colPersonas, (.*?)\);", onstart).group(1))
    m_["persona_default"] = re.search(r"^Set\(varPersona, (.*)\);?$", onstart, re.M).group(1)
    suffix = {}
    for scr, sec in secs.items():
        s = re.search(r"`conRoot_([A-Z][a-z])`", sec)
        suffix[scr] = s.group(1) if s else None
    m_["suffix"], m_["secs"] = suffix, secs
    m_["navscreen"] = {r[1]: r[0] for r in section(spec, "8.2 Navigation and role matrix") if len(r) == 5 and r[1].startswith("scr")}
    side = re.search(r"#### `galSideNav_Hm`.*?\*\*OnSelect\*\*\n```powerfx\n(.*?)\n```", secs["scrHome"], re.S).group(1)
    navkey = dict(re.findall(r'"(\w+)", Navigate\((scr\w+), ScreenTransition\.None\)', side))
    m_["screen_of_key"] = navkey
    m_["figures"] = [(r[0], r[1], r[2], r[3], r[4]) for r in section(spec, "8.3 KPI drill-down") if len(r) == 5]
    m_["tiles"] = [r for r in section(spec, "8.2 Navigation and role matrix") if len(r) == 5 and r[0] in ("Employee", "Manager", "Human Resources")]
    m_["chips"] = {}
    for r in section(spec, "8.5 Grids"):
        if len(r) == 7:
            m_["chips"].setdefault(r[0], set()).update(x.strip() for x in r[4].split(","))
    dash = re.search(r"#### `galCounters_Db`.*?\*\*Items\*\*\n```powerfx\n(.*?)\n```", secs["scrDashboard"], re.S).group(1)
    m_["figure_gate"] = re.search(r"Filter\(colCounters, (.*)\), \"Module\"", dash).group(1)
    m_["guards"] = {}
    for scr, sec in secs.items():
        ov = re.search(r"\*\*%s\.OnVisible\*\*\n```powerfx\n(.*?)\n```" % scr, sec, re.S).group(1)
        g = re.match(r"If\(!(\(?[\w |&]+\)?), (?:Notify\([^;]*\); )?Navigate\((scr\w+), ScreenTransition\.None\)\);", ov)
        if g:
            m_["guards"][scr] = g.group(1)
    m_["view_default"] = {}
    for scr, sec in secs.items():
        d = re.search(r"#### `ddView_\w\w`.*?\*\*Default\*\*\n```powerfx\nCoalesce\(varView_\w\w, ([^\n]*)\)\n```", sec, re.S)
        if d:
            m_["view_default"][scr] = d.group(1)
    return m_


def run_persona(spec_name, m_, p):
    fails, checks = [], 0
    ctx = p["context"]
    env = {}
    for var, expr in m_["roles"]:
        env[var] = Gate(ctx, env).value(expr.rstrip(";"))
    g = lambda expr: Gate(ctx, env).value(expr)

    def check(cond, msg):
        nonlocal checks
        checks += 1
        if not cond:
            fails.append("%s %s: %s" % (spec_name, p["id"], msg))
    nav = [k for k, show in m_["nav"] if g(show)]
    check(nav == p["navigation"], "navigation is %s, expected %s" % (nav, p["navigation"]))
    roles = [v for v, show in m_["personas"] if g(show)]
    check(roles == p["homeRoles"], "home roles are %s, expected %s" % (roles, p["homeRoles"]))
    check(g(m_["persona_default"]) == p["defaultHomeRole"], "default home role is %s, expected %s" % (g(m_["persona_default"]), p["defaultHomeRole"]))
    suf_to_scr = {v: k for k, v in m_["suffix"].items()}
    views = {}
    for s, lab, show in m_["views"]:
        if g(show):
            views.setdefault(suf_to_scr[s], []).append(lab)
    for scr, want in p["views"].items():
        check(views.get(scr, []) == want, "views on %s are %s, expected %s" % (scr, views.get(scr, []), want))
    for scr, d in m_["view_default"].items():
        dv = g(d)
        check(dv in views.get(scr, []), "the default view %s on %s is not available to the persona" % (dv, scr))
    nav_screens = {m_["screen_of_key"][k] for k in nav}
    shown = 0
    for name, aud, scr, view, chip in m_["figures"]:
        gate = m_["figure_gate"].replace("Audience", '"%s"' % aud)
        gate = re.sub(r'"([^"]+)" = "([^"]+)"', lambda mm: "true" if mm.group(1) == mm.group(2) else "false", gate)
        if g(gate) and g("varCanViewOperations"):
            shown += 1
            check(scr in nav_screens, "figure '%s' opens %s, which is not in the persona's navigation" % (name, scr))
            check(view in views.get(scr, []), "figure '%s' opens view %s on %s, which the persona cannot use" % (name, view, scr))
            check(chip in m_["chips"].get(scr, set()), "figure '%s' selects chip %s, which %s does not offer" % (name, chip, scr))
    check(shown == p["figures"], "sees %d operations figures, expected %d" % (shown, p["figures"]))
    for persona, cap, scr, view, chip in m_["tiles"]:
        if persona in roles:
            check(scr in nav_screens, "home tile '%s' opens %s, which is not in the persona's navigation" % (cap, scr))
            check(view in views.get(scr, []), "home tile '%s' opens view %s on %s, which the persona cannot use" % (cap, view, scr))
            check(chip in m_["chips"].get(scr, set()), "home tile '%s' selects chip %s, which %s does not offer" % (cap, chip, scr))
    blocked = sorted(scr for scr, gate in m_["guards"].items() if not g(gate))
    check(blocked == sorted(p["blockedScreens"]), "screens that send the persona back are %s, expected %s" % (blocked, sorted(p["blockedScreens"])))
    for scr in nav_screens:
        check(scr not in blocked, "navigation offers %s, which sends the persona back" % scr)
    return checks, fails


def main():
    cases = json.load(open(os.path.join(ROOT, "tests", "app_scenarios.json"), encoding="utf-8"))["personas"]
    total, fails = 0, []
    for fn in SPECS:
        m_ = model(open(os.path.join(ROOT, fn), encoding="utf-8").read())
        for p in cases:
            c, f = run_persona(fn, m_, p)
            total += c
            fails += f
    for f in fails:
        print("FAIL " + f)
    print("app scenarios: %d personas x %d specifications, %d checks, %d failed" % (len(cases), len(SPECS), total, len(fails)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
