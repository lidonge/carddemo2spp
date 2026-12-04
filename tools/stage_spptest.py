"""Build a disposable APP test profile for the unmodified Basic runner."""
import argparse
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET

from export_spptest import TABLES
from oracle import ROOT

MAVEN = "http://maven.apache.org/POM/4.0.0"
ET.register_namespace("", MAVEN)


def source(target):
    target.mkdir(parents=True)
    for path in sorted((ROOT / "spp").iterdir()):
        if path.suffix not in (".app", ".phy", ".spp"):
            continue
        contents = path.read_text()
        if path.suffix == ".app":
            contents = contents.replace("local {", "local(in spptestRequest, out spptestReply) {")
        if path.suffix == ".phy":
            contents = contents.replace("jdbc:h2:mem:carddemo;DB_CLOSE_DELAY=-1",
                                        "${carddemo.spptest.url:jdbc:h2:mem:carddemo;DB_CLOSE_DELAY=-1}")
        (target / path.name).write_text(contents)

    declarations = ["domain carddemo;",
                    "header spptestRequest { String globalSerialNumber; }",
                    "header spptestReply { String status; }"]
    (target / "spptest-header.app").write_text("\n".join(declarations) + "\n")

    fixture_services = ["domain carddemo;"]
    app = target / "card-master.app"
    contents = app.read_text()
    local_scope = "local(in spptestRequest, out spptestReply) {"
    index = contents.index(local_scope) + len(local_scope)
    bindings = []
    existing_inserts = {"CardJournalRow", "UserSecurityRow", "TransactionTypeRow", "AuthorizationFraudRow"}
    for entity in sorted(TABLES.keys() - existing_inserts):
        service = f"initializeSpptest{entity}"
        fixture_services.append(f"atomic update {service}({entity} row);")
        fields = ", ".join(TABLES[entity])
        bindings.append(f"        at resource(carddemoDb) persist row insert keys ({fields}) {service};")
    app.write_text(contents[:index] + "\n" + "\n".join(bindings) + contents[index:])
    (target / "spptest-fixtures.spp").write_text("\n".join(fixture_services) + "\n")


def element(parent, name, value=None):
    child = ET.SubElement(parent, f"{{{MAVEN}}}{name}")
    child.text = value
    return child


def project(target, suites):
    pom_file = target / "pom.xml"
    pom = ET.parse(pom_file)
    root = pom.getroot()
    dependencies = root.find(f"{{{MAVEN}}}dependencies")
    for group, artifact, version in (("org.junit.jupiter", "junit-jupiter", "5.10.2"),
                                     ("com.h2database", "h2", "2.2.224")):
        dependency = element(dependencies, "dependency")
        element(dependency, "groupId", group)
        element(dependency, "artifactId", artifact)
        element(dependency, "version", version)
        element(dependency, "scope", "test")
    plugins = root.find(f"{{{MAVEN}}}build/{{{MAVEN}}}plugins")
    plugin = element(plugins, "plugin")
    element(plugin, "groupId", "com.servpp")
    element(plugin, "artifactId", "generator")
    element(plugin, "version", "1.0-SNAPSHOT")
    execution = element(element(plugin, "executions"), "execution")
    element(element(execution, "goals"), "goal", "spptestcompile")
    pom.write(pom_file, encoding="UTF-8", xml_declaration=True)
    test_dir = target / "src/test/spp/carddemo"
    test_dir.mkdir(parents=True)
    for path in sorted(suites.glob("*.spptest")):
        shutil.copyfile(path, test_dir / path.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_subparsers(dest="mode", required=True)
    stage_source = mode.add_parser("source")
    stage_source.add_argument("path", type=Path)
    stage_project = mode.add_parser("project")
    stage_project.add_argument("path", type=Path)
    stage_project.add_argument("suites", type=Path)
    args = parser.parse_args()
    if args.mode == "source":
        source(args.path)
    else:
        project(args.path, args.suites)


if __name__ == "__main__":
    main()
