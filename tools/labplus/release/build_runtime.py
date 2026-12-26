# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0
"""Build the Labplus plugin CLI with this checkout's Device Core and locked CLI dependencies."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HOST = Path(__file__).resolve().parents[3] / "host"


def build(out):
    out = out.resolve()
    out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp)
        cli = HOST / "device-cli"
        for directory in ("src", "scripts"):
            shutil.copytree(cli / directory, stage / directory)
        shutil.copyfile(cli / "package.json", stage / "package.json")
        # Only replace the SDK in this isolated build. Keep the installed npm tree intact.
        deps = stage / "node_modules"
        shutil.copytree(cli / "node_modules", deps, symlinks=True, ignore=shutil.ignore_patterns("@esp-vision", ".bin"))
        sdk = deps / "@esp-vision/device-core"
        shutil.copytree(HOST / "device-core/src", sdk / "src")
        for filename in ("package.json", "LICENSE", "NOTICE"):
            shutil.copyfile(HOST / "device-core" / filename, sdk / filename)
        subprocess.run(["node", "scripts/build.mjs"], cwd=stage, check=True)
        shutil.copytree(stage / "dist", out / "cli")
        shutil.copytree(stage / "licenses", out / "cli/licenses")
        for filename in ("LICENSE", "DEVICE_CORE_NOTICE.md", "THIRD_PARTY_NOTICES.md"):
            shutil.copyfile(stage / filename, out / filename)
    shutil.copyfile(HOST / "esp-vision-plugin/plugin.json", out / "plugin.json")


if __name__ == "__main__":
    build(Path(sys.argv[1]))
