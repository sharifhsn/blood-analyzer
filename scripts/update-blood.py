#!/usr/bin/env python3
"""Plan a stable upstream upgrade once, then reproduce that exact candidate on each runner."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = "anomalyco/blood"
TARGETS = ("linux-arm64", "linux-x86_64", "macos-arm64")
MODULES = ("compiler/lsp/", "compiler/drive/lsp/")
UNRELEASED = "## Unreleased\n"


def version(value):
    if not re.fullmatch(r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)", value):
        raise ValueError(f"Expected a stable version, got {value!r}")
    return tuple(map(int, value.split(".")))


def api(path):
    return json.loads(subprocess.check_output(["gh", "api", f"repos/{UPSTREAM}/{path}"]))


def validate(plan):
    version(plan["version"])
    if not re.fullmatch("[0-9a-f]{40}", plan["revision"]):
        raise ValueError("Invalid release commit")
    for target in TARGETS:
        if not re.fullmatch("[0-9a-f]{64}", plan["archives"][target]):
            raise ValueError(f"Missing checksum for {target}")


def plan_release(release, commit):
    if release["draft"] or release["prerelease"] or not release["tag_name"].startswith("v"):
        raise ValueError("Expected a published stable Blood release")
    tag = release["tag_name"]
    v = tag[1:]
    version(v)
    archives = {}
    for platform in TARGETS:
        filename = f"blood-{v}-{platform}.tar.gz"
        [asset] = [a for a in release["assets"] if a["name"] == filename]
        if asset["browser_download_url"] != f"https://github.com/{UPSTREAM}/releases/download/{tag}/{filename}":
            raise ValueError("Unexpected release asset URL")
        digest = asset.get("digest") or ""
        if not digest.startswith("sha256:"):
            raise ValueError(f"Missing checksum for {filename}")
        archives[platform] = digest[7:]
    plan = dict(version=v, revision=commit, archives=archives)
    validate(plan)
    return plan


def merged_source(old, ours, new, tmp):
    if old == ours or ours == new:
        return new
    if new == old:
        return ours
    if None in (old, ours, new):
        raise ValueError("Conflicting file creation or deletion")
    paths = [tmp / name for name in ("ours", "base", "upstream")]
    for path, data in zip(paths, (ours, old, new)):
        path.write_bytes(data)
    return subprocess.check_output(["git", "merge-file", "-p", *paths])


def port(old, new):
    # Merge upstream edits into our two complete modules and individual overrides.
    # Do not copy other compiler files into the repository.
    with tempfile.TemporaryDirectory() as temp:
        tmp = Path(temp)
        def git(*args):
            return subprocess.check_output(["git", "-C", tmp, *args])
        git("init", "-q")
        git("fetch", "-q", "--depth=1", f"https://github.com/{UPSTREAM}.git", old, new)
        def files(rev):
            return set(git("ls-tree", "--name-only", "-r", rev, "compiler").decode().splitlines())
        before, after = files(old), files(new)
        updates = {}
        for name in sorted(before | after):
            if not name.endswith(".blood"):
                continue
            path = ROOT / "server" / name
            if not (name.startswith(MODULES) or path.is_file()):
                continue
            base = git("show", f"{old}:{name}") if name in before else None
            latest = git("show", f"{new}:{name}") if name in after else None
            current = path.read_bytes() if path.is_file() else None
            try:
                merged = merged_source(base, current, latest, tmp)
            except (ValueError, subprocess.CalledProcessError) as error:
                raise SystemExit(f"Manual port required in {name}. No release published.") from error
            if merged != current:
                updates[path] = merged
        for path, data in updates.items():
            if data is None:
                path.unlink()
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)


def release_number(previous, changelog):
    # Features waiting in the changelog raise the minor number. A plain Blood update raises the patch.
    major, minor, patch = version(previous)
    return f"{major}.{minor+1}.0" if UNRELEASED in changelog else f"{major}.{minor}.{patch+1}"


def release_changelog(changelog, release, compiler, moved):
    updated = f"Updated the native server and standard library to Blood {compiler}.\n"
    if UNRELEASED in changelog:
        return changelog.replace(UNRELEASED, f"## {release}\n" + (f"\n{updated}" if moved else ""), 1)
    if not changelog.startswith("# Changelog\n"):
        raise ValueError("Expected the changelog to start with its title")
    return changelog.replace("# Changelog\n", f"# Changelog\n\n## {release}\n\n{updated}", 1)


def feature_plan(package, manifest, revision, changelog):
    # Release waiting features on the Blood version that is already packaged.
    if UNRELEASED not in changelog:
        raise ValueError("The changelog has no Unreleased section")
    if manifest["version"] != package["bloodVersion"]:
        raise ValueError("Finish the Blood update first")
    plan = dict(version=manifest["version"], revision=revision, archives=manifest["archives"])
    validate(plan)
    return plan


def replace(file, old, new, count=-1):
    path = ROOT / file
    text = path.read_text()
    if old not in text:
        raise ValueError(f"{old!r} missing from {file}")
    path.write_text(text.replace(old, new, count))


def highlight_link(text, release):
    # Helix users download the highlighting rules from a release, so point at the newest one.
    updated, found = re.subn(r"(/sharifhsn/blood-analyzer/)v[0-9.]+(/zed/languages/)", rf"\g<1>v{release}\g<2>", text)
    if not found:
        raise ValueError("The highlighting link is missing from docs/editors.md")
    return updated


def candidate(plan, package):
    validate(plan)
    upstream = ROOT / "server/upstream"
    manifest = ROOT / "server/toolchain.json"
    old_pin = upstream.read_text().strip()
    old = json.loads(manifest.read_text())
    compiler = plan["version"]
    revision = plan["revision"]
    changelog = (ROOT / "vscode/CHANGELOG.md").read_text()
    moved = version(compiler) > version(package["bloodVersion"])
    if version(compiler) < version(old["version"]) or not moved and (
            version(compiler) < version(package["bloodVersion"]) or UNRELEASED not in changelog):
        raise ValueError("Refusing a downgrade or repeat release")
    if version(compiler) == version(old["version"]):
        if old_pin != revision or old["archives"] != plan["archives"]:
            raise ValueError("An existing version changed upstream")
    else:
        port(old_pin, revision)
        replace("CONTRIBUTING.md", old_pin, revision)
        replace("CONTRIBUTING.md", old["version"], compiler)
    upstream.write_text(revision + "\n")
    manifest.write_text(json.dumps(dict(version=compiler, archives=plan["archives"]), indent=2, sort_keys=True) + "\n")
    previous = package["version"]
    release = release_number(previous, changelog)
    for file in ("vscode/package.json", "vscode/package-lock.json"):
        replace(file, f'"version": "{previous}"', f'"version": "{release}"', 2 if "lock" in file else 1)
    for file in ("zed/Cargo.toml", "zed/extension.toml"):
        replace(file, f'version = "{previous}"', f'version = "{release}"', 1)
    replace("zed/Cargo.lock", f'name = "blood_analyzer"\nversion = "{previous}"',
            f'name = "blood_analyzer"\nversion = "{release}"')
    replace("scripts/blood-analyzer", f"Blood Analyzer {previous}", f"Blood Analyzer {release}")
    replace("vscode/package.json", f'"bloodVersion": "{package["bloodVersion"]}"', f'"bloodVersion": "{compiler}"')
    (ROOT / "vscode/CHANGELOG.md").write_text(release_changelog(changelog, release, compiler, moved))
    for file in ("README.md", "vscode/README.md", "zed/README.md"):
        path = ROOT / file
        text = path.read_text().replace(f"/v{previous}/", f"/v{release}/").replace(f"/tag/v{previous})", f"/tag/v{release})").replace(f"-{previous}.", f"-{release}.")
        text = text.replace(f"The {previous} release targets", f"The {release} release targets")
        text = text.replace(f"Blood {package['bloodVersion']}", f"Blood {compiler}")
        text = re.sub(r"(\[Upstream base\]\(https://github.com/anomalyco/blood/tree/)[0-9a-f]{40}", r"\g<1>" + revision, text)
        path.write_text(text)
    editors = ROOT / "docs/editors.md"
    editors.write_text(highlight_link(editors.read_text(), release))
    print(f"Blood Analyzer {release} for Blood {compiler}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("plan", "apply"))
    parser.add_argument("--features", action="store_true",
                        help="plan a release of the changelog's Unreleased section on the current Blood version")
    args = parser.parse_args()
    package = json.loads((ROOT / "vscode/package.json").read_text())
    if args.command == "plan" and args.features:
        print(json.dumps(feature_plan(package, json.loads((ROOT / "server/toolchain.json").read_text()),
                                      (ROOT / "server/upstream").read_text().strip(),
                                      (ROOT / "vscode/CHANGELOG.md").read_text()), separators=(",", ":")))
    elif args.command == "plan":
        latest = api("releases/latest")
        tag = latest["tag_name"]
        if not tag.startswith("v") or version(tag[1:]) <= version(package["bloodVersion"]):
            return
        print(json.dumps(plan_release(latest, api(f"commits/{tag}")["sha"]), separators=(",", ":")))
    else:
        candidate(json.loads(os.environ["BLOOD_PLAN"]), package)


if __name__ == "__main__":
    main()
