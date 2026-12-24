"""Tests for install-platform.sh with a fake kubectl and helm: python3 -m unittest discover -s scripts -p 'test_*.py'"""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "install-platform.sh"

# Every call is logged. State comes from the environment: FAKE_CRDS, FAKE_RELEASES ("name@namespace"),
# FAKE_NAMESPACES, FAKE_MARKED (namespaces carrying the installed-by annotation).
FAKE_KUBECTL = """#!/bin/sh
echo "kubectl $*" >> "$FAKE_LOG"
case "$1 $2" in
  "config current-context") echo fake-context ;;
  "get crd") case " $FAKE_CRDS " in *" $3 "*) exit 0 ;; *) exit 1 ;; esac ;;
  "get namespace")
    case " $FAKE_NAMESPACES $FAKE_MARKED " in *" $3 "*) ;; *) exit 1 ;; esac
    if [ "${4:-}" = "-o" ]; then
      case " $FAKE_MARKED " in *" $3 "*) echo install-platform.sh ;; esac
    fi ;;
esac
exit 0
"""
FAKE_HELM = """#!/bin/sh
echo "helm $*" >> "$FAKE_LOG"
if [ "$1" = status ]; then
  case " $FAKE_RELEASES " in *" $2@$4 "*) exit 0 ;; *) exit 1 ;; esac
fi
exit 0
"""


class InstallPlatform(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        (self.tmp / "bin").mkdir()
        for name, body in (("kubectl", FAKE_KUBECTL), ("helm", FAKE_HELM)):
            tool = self.tmp / "bin" / name
            tool.write_text(body)
            tool.chmod(0o755)
        self.log = self.tmp / "log.txt"

    def run_script(self, *args, crds="", releases="", namespaces="", marked=""):
        env = {
            **os.environ,
            "PATH": f"{self.tmp / 'bin'}:{os.environ['PATH']}",
            "FAKE_LOG": str(self.log),
            "FAKE_CRDS": crds,
            "FAKE_RELEASES": releases,
            "FAKE_NAMESPACES": namespaces,
            "FAKE_MARKED": marked,
        }
        done = subprocess.run(["sh", str(SCRIPT), *args], env=env, capture_output=True, text=True)
        calls = self.log.read_text().splitlines() if self.log.exists() else []
        return done, [c for c in calls if c.startswith("helm") and not c.startswith("helm status")], calls

    def test_clean_cluster_gets_prometheus_and_application_namespace(self):
        done, helm, calls = self.run_script()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertFalse(any("argo" in c for c in calls))
        self.assertIn("kubectl create namespace a7k-system", calls)
        prometheus = [c for c in helm if "upgrade --install kube-prometheus-stack" in c]
        self.assertEqual(len(prometheus), 1)
        self.assertIn("-n prometheus-system --create-namespace", prometheus[0])
        self.assertIn("--version 92.17.0", prometheus[0])
        self.assertIn(
            "kubectl annotate namespace prometheus-system alphaseek.org/installed-by=install-platform.sh --overwrite",
            calls,
        )

    def test_application_namespace_override(self):
        done, _, calls = self.run_script("--alphaseek-namespace", "research")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("kubectl create namespace research", calls)

    def test_an_existing_prometheus_operator_is_never_touched_even_when_its_release_exists(self):
        done, helm, _ = self.run_script(
            crds="prometheusagents.monitoring.coreos.com",
            releases="kube-prometheus-stack@kube-prometheus-stack",
        )
        self.assertIn("already has a Prometheus Operator", done.stdout)
        self.assertFalse([c for c in helm if "kube-prometheus-stack" in c])

    def test_dry_run_changes_nothing(self):
        done, helm, calls = self.run_script("--dry-run")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(helm, [])
        self.assertFalse([c for c in calls if "annotate" in c or "create namespace" in c])
        self.assertIn("[dry-run] helm upgrade --install kube-prometheus-stack", done.stdout)

    def test_uninstall_removes_only_what_the_script_installed(self):
        done, helm, _ = self.run_script(
            "--uninstall",
            releases="kube-prometheus-stack@prometheus-system",
            marked="a7k-system",
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual([c for c in helm if "uninstall" in c], [])
        self.assertIn("not installed by this script", done.stdout)

    def test_uninstall_removes_marked_prometheus(self):
        done, helm, _ = self.run_script(
            "--uninstall",
            releases="kube-prometheus-stack@prometheus-system",
            marked="a7k-system prometheus-system",
        )
        self.assertEqual(
            sorted(c for c in helm if "uninstall" in c),
            ["helm uninstall kube-prometheus-stack -n prometheus-system"],
        )

    def test_the_prometheus_namespace_can_be_chosen(self):
        _, helm, _ = self.run_script("--prometheus-namespace", "metrics-system")
        self.assertIn("-n metrics-system", [c for c in helm if "upgrade --install kube-prometheus-stack" in c][0])

    def test_an_unknown_option_is_refused(self):
        done, _, _ = self.run_script("--nope")
        self.assertEqual(done.returncode, 2)


if __name__ == "__main__":
    unittest.main()
