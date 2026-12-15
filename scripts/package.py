"""Build from an allowlist. Prefer Dify CLI, with an explicit offline archive mode."""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugin"
OUTPUT = PLUGIN / "suhail_analytics.difypkg"


def inputs():
    files = {
        k: PLUGIN / k
        for k in (
            "main.py",
            "bridge.py",
            "requirements.txt",
            "manifest.yaml",
            "README.md",
            "_assets/icon.svg",
        )
    }
    for folder in ("bank", "provider", "tools"):
        for p in (PLUGIN / folder).iterdir():
            if p.suffix in {".yaml", ".py"}:
                files[p.relative_to(PLUGIN).as_posix()] = p
    for table in ("transactions", "complaints", "financing"):
        key = f"data/{table}.csv"
        files[key] = ROOT / key
    return files


@contextmanager
def staging():
    work = ROOT / ".local" / uuid4().hex
    work.mkdir()
    try:
        yield work
    finally:
        if work.resolve().parent == (ROOT / ".local").resolve():
            shutil.rmtree(work)


def check_contents(dest, files, signed):
    expected = set(files)
    if signed:
        expected.add(".verification.dify.json")
    with ZipFile(dest) as z:
        entries = [entry.filename for entry in z.infolist() if not entry.is_dir()]
        if (
            sorted(entries) != sorted(expected)
            or z.testzip()
            or any(z.read(k) != p.read_bytes() for k, p in files.items())
        ):
            raise ValueError("Package content mismatch")


def sdk_probe():
    """Run in a fresh interpreter rooted at the extracted, checked package."""
    sys.path.insert(0, str(Path.cwd()))
    from dify_plugin.core.plugin_registration import DifyPluginEnv, PluginRegistration

    registry = PluginRegistration(DifyPluginEnv())
    tools = registry.tools_mapping["suhail_analytics"][2]
    cases = [
        ("describe_dataset", {}, ("datasets", "transactions", "rows"), 121121),
        (
            "aggregate",
            {"dataset": "complaints", "operation": "count"},
            ("value",),
            6140,
        ),
        (
            "compute_kpi",
            {"metric": "npl_ratio", "filters": {"product": "personal"}},
            ("value",),
            4.62,
        ),
        (
            "compare_periods",
            {"metric": "dispute_rate", "period": "2025-Q2", "period2": "2025-Q3"},
            ("second", "policy", "breach"),
            True,
        ),
        (
            "aggregate",
            {"dataset": "missing", "operation": "count"},
            ("error", "code"),
            "INVALID_DATASET",
        ),
    ]
    for action, params, path, expected in cases:
        tool = tools[action][1].from_credentials({})
        structured, text = tool.invoke({"payload": json.dumps(params)})
        result = structured.message.json_object
        if result != json.loads(text.message.text):
            raise ValueError(f"{action}: text and structured responses disagree")
        for field in path:
            result = result[field]
        if result != expected:
            raise ValueError(f"{action}: SDK check failed for {path}")
    print("SDK registration, four tool invocations and error handling passed.")


def sdk_check():
    files = inputs()
    with ZipFile(OUTPUT) as z:
        check_contents(OUTPUT, files, signed=".verification.dify.json" in z.namelist())
        with staging() as work:
            for name in files:
                z.extract(name, work)
            subprocess.run(
                [sys.executable, str(Path(__file__).resolve()), "--sdk-probe"],
                cwd=work,
                check=True,
            )


def package(archive=False, cli=None, sign_key=None):
    files = inputs()
    (ROOT / ".local").mkdir(exist_ok=True)
    with staging() as work:
        source = Path(work) / "suhail_analytics"
        dest = source.with_suffix(".difypkg")
        if archive:
            with ZipFile(dest, "w") as z:
                for name, path in sorted(files.items()):
                    info = ZipInfo(name)
                    info.external_attr = 0o100644 << 16
                    z.writestr(info, path.read_bytes(), compress_type=ZIP_DEFLATED)
        else:
            for key, path in files.items():
                (source / key).parent.mkdir(exist_ok=True, parents=True)
                shutil.copyfile(path, source / key)
            executable = str(cli.resolve(strict=True)) if cli else "dify"
            subprocess.run(
                [executable, "plugin", "package", source.name], cwd=work, check=True
            )
            if sign_key:
                subprocess.run(
                    [
                        executable,
                        "signature",
                        "sign",
                        dest.name,
                        "-p",
                        str(sign_key.resolve(strict=True)),
                        "-c",
                        "community",
                    ],
                    cwd=work,
                    check=True,
                )
                dest = dest.with_suffix(".signed.difypkg")
                subprocess.run(
                    [
                        executable,
                        "signature",
                        "verify",
                        dest.name,
                        "-p",
                        str(PLUGIN / "suhail.pub"),
                    ],
                    cwd=work,
                    check=True,
                )
        check_contents(dest, files, signed=bool(sign_key))
        shutil.copyfile(dest, OUTPUT)
    print(
        OUTPUT.name,
        OUTPUT.stat().st_size,
        hashlib.sha256(OUTPUT.read_bytes()).hexdigest(),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--archive",
        action="store_true",
        help="Unsigned ZIP candidate only, skips official validation",
    )
    parser.add_argument("--cli", type=Path, help="Path to a verified Dify CLI binary")
    parser.add_argument(
        "--sign-key", type=Path, help="Private key matching plugin/suhail.pub"
    )
    parser.add_argument(
        "--sdk-check",
        action="store_true",
        help="Check existing artifact using the installed Dify SDK, without remote debugging",
    )
    parser.add_argument("--sdk-probe", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.sdk_probe:
        sdk_probe()
    elif args.sdk_check:
        (ROOT / ".local").mkdir(exist_ok=True)
        sdk_check()
    elif args.archive and args.sign_key:
        parser.error("Signing requires the official Dify CLI")
    else:
        package(args.archive, args.cli, args.sign_key)
