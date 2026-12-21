"""Regenerates every generated artefact from tools/schema.py. Usage: python3 tools/build.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_template, build_flows
build_template.build_template()
build_template.build_dataverse()
build_flows.build_flows()
import build_app_spec  # noqa: F401  (writes app/app-spec.md on import)
print("generated: template, dataverse, flows, app spec")
