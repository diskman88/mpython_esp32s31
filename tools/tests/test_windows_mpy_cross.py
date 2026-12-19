# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Verify the Windows host compiler choice without invoking Visual Studio."""

from pathlib import Path
import runpy
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
select_toolset = runpy.run_path(str(ROOT / 'overlay/micropython/tools/build_mpy_cross_windows.py'))['select_msvc_toolset']


class WindowsMpyCrossTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.msbuild = str(root / 'MSBuild/Current/Bin/amd64/MSBuild.exe')
        self.version = root / 'VC/Auxiliary/Build/Microsoft.VCToolsVersion.default.txt'
        self.version.parent.mkdir(parents=True)
        self.version.write_text('14.52.37025\n', encoding='utf-8-sig')
        self.compiler = root / 'VC/Tools/MSVC/14.44.35207/bin/Hostx64/x64/cl.exe'
        self.compiler.parent.mkdir(parents=True)
        self.compiler.touch()

    def test_side_by_side_v143(self):
        env = {}
        select_toolset(self.msbuild, env)
        self.assertEqual(env, {'VCTOOLSVERSION': '14.44.35207', 'DEFAULTPLATFORMTOOLSET': 'v143'})

    def test_v143_only_without_default_version_file(self):
        self.version.unlink()
        env = {}
        select_toolset(self.msbuild, env)
        self.assertEqual(env['DEFAULTPLATFORMTOOLSET'], 'v143')

    def test_explicit_selection_wins(self):
        for key in ('VCTOOLSVERSION', 'DEFAULTPLATFORMTOOLSET', 'PLATFORMTOOLSET'):
            with self.subTest(key=key):
                env = {key: 'custom'}
                select_toolset(self.msbuild, env)
                self.assertEqual(env, {key: 'custom'})

    def test_other_default_or_missing_files_preserve_environment(self):
        env = {}
        self.version.write_text('14.43.12345', encoding='utf-8')
        select_toolset(self.msbuild, env)
        self.assertEqual(env, {})
        self.version.write_text('14.52.37025', encoding='utf-8')
        self.compiler.unlink()
        select_toolset(self.msbuild, env)
        self.assertEqual(env, {})
        self.version.unlink()
        select_toolset(self.msbuild, env)
        self.assertEqual(env, {})
