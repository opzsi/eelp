"""Regenerates every generated artefact from tools/schema.py.

Usage:
  python3 tools/build.py              write into the repository
  python3 tools/build.py --out DIR    write into DIR (used by tests/validate.py; the repository is not touched)"""
import argparse, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_template, build_dataverse, build_flows, build_app_spec, build_media, build_docs, build_canvas_source, build_paste_source, build_package  # noqa: E402

GENERATED = [  # paths (files or directories) owned by the generator; compared by tests/validate.py
    "template/eelp.pnp.xml", "template/eelp-plan.json",
    "dataverse/tables.json", "dataverse/mapping.csv", "dataverse/security-roles.json", "dataverse/solution",
    "flow", "app/app-spec.md", "app/app-spec-sharepoint.md", "app/app-spec-dataverse.md", "app/media", "app/theme", "app/src",
    "docs/security-model.md", "docs/naming-conventions.md", "docs/app-flow-wiring.md", "docs/studio-build-checklist.md", "dist",
]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.abspath(os.path.join(HERE, "..")))
    a = ap.parse_args(argv)
    out = os.path.abspath(a.out)
    build_template.build_template(out)
    flow_files = build_flows.build_flows(out)
    build_dataverse.build_dataverse(out, flow_files)
    build_app_spec.build_all(out)
    build_media.build_media(out)
    build_canvas_source.build_canvas_source(out)
    build_paste_source.build_paste_source(out)
    build_docs.build_docs(out)
    build_package.build_package(out)
    print("generated into %s: template, plan, dataverse model and solution, %d flows per data source, three app specifications, canvas source (Power Apps YAML, full and paste-ready), design tokens, icons, security model, app flow wiring, Studio build checklist, flow solution package" % (out, len(build_flows.FLOWS)))


if __name__ == "__main__":
    main()
