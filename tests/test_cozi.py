import contextlib
import io
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import cozi


class CoziTests(unittest.TestCase):
    def test_information_commands_do_not_bootstrap_vencord(self):
        with patch.object(cozi, "initialize_cozi") as setup, \
                patch.object(cozi, "cozi_status"), patch.object(cozi, "cozi_list"), \
                contextlib.redirect_stdout(io.StringIO()):
            for command in ("help", "list", "status"):
                with patch("sys.argv", ["cozi", command]):
                    cozi.main()
            setup.assert_not_called()
            with patch.object(cozi, "update_plugins"), patch("sys.argv", ["cozi", "update"]):
                cozi.main()
            setup.assert_called_once_with()

    def test_copy_repairs_missing_and_changed_files_but_skips_matches(self):
        with TemporaryDirectory() as temp, patch.object(cozi, "PLUGIN_REPOS", temp), \
                patch.object(cozi, "MAIN_REPO", temp):
            src = Path(temp, "demo")
            dst = Path(temp, "src/userplugins/demo")
            src.mkdir()
            (src / "index.ts").write_text("a")
            cozi.copy_plugin("demo")
            with patch("shutil.copyfile", wraps=cozi.shutil.copyfile) as copy:
                cozi.copy_plugin("demo")
                copy.assert_not_called()
            (dst / "index.ts").write_text("b")
            (src / "more.ts").write_text("c")
            cozi.copy_plugin("demo")
            self.assertEqual((dst / "index.ts").read_text(), "a")
            self.assertEqual((dst / "more.ts").read_text(), "c")

    def test_install_skips_only_dependencies_already_present(self):
        with TemporaryDirectory() as temp, patch.object(cozi, "PLUGIN_REPOS", temp), \
                patch.object(cozi, "MAIN_REPO", temp), patch.object(cozi, "PLUGIN_LIST", temp + "/list"), \
                patch.object(cozi.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)) as run, \
                contextlib.redirect_stdout(io.StringIO()):
            Path(temp, "list").touch()
            Path(temp, "demo").mkdir()
            Path(temp, "node_modules/present").mkdir(parents=True)
            Path(temp, "package.json").write_text('{"devDependencies":{"present":"1","missing":"2"}}')
            Path(temp, "demo/index.ts").write_text(
                "import x from 'present';\nimport y from 'missing';\nimport z from 'new';\n"
            )
            cozi.add_single_plugin("https://example.org/demo.git")
            self.assertCountEqual([c.args[0][2] for c in run.call_args_list if c.args[0][0] == "pnpm"],
                                  ["missing", "new"])
