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

    def test_a_clean_cluster_gets_argo_and_prometheus_in_their_own_system_namespaces_and_marked(self):
        done, helm, calls = self.run_script()
        self.assertEqual(done.returncode, 0, done.stderr)
        install = [c for c in helm if "upgrade --install argo" in c]
        self.assertEqual(len(install), 1)
        self.assertIn("-n argo-system --create-namespace", install[0])
        self.assertIn("controller.workflowNamespaces={alphaseek-system}", install[0])
        self.assertIn("server.enabled=false", install[0])
        self.assertIn("executor.resources.requests.ephemeral-storage=128Mi", install[0])
        self.assertIn("--version 2.0.15", install[0])
        self.assertIn(
            "kubectl annotate namespace argo-system alphaseek.org/installed-by=install-platform.sh --overwrite", calls
        )
        self.assertIn("kubectl create namespace alphaseek-system", calls)
        prometheus = [c for c in helm if "upgrade --install kube-prometheus-stack" in c]
        self.assertEqual(len(prometheus), 1)
        self.assertIn("-n prometheus-system --create-namespace", prometheus[0])
        self.assertIn("--version 92.17.0", prometheus[0])
        self.assertIn(
            "kubectl annotate namespace prometheus-system alphaseek.org/installed-by=install-platform.sh --overwrite",
            calls,
        )

    def test_argo_installed_by_someone_else_is_left_alone(self):
        done, helm, _ = self.run_script(crds="workflows.argoproj.io")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("installed by someone else", done.stdout)
        self.assertFalse([c for c in helm if "argo" in c and "upgrade" in c])

    def test_our_own_argo_release_is_upgraded(self):
        done, helm, _ = self.run_script(crds="workflows.argoproj.io", releases="argo@argo-system")
        self.assertIn("upgrading", done.stdout)
        self.assertTrue([c for c in helm if "upgrade --install argo" in c])

    def test_the_namespaces_and_the_version_can_be_chosen(self):
        done, helm, _ = self.run_script("--argo-namespace", "wf", "--alphaseek-namespace", "research")
        install = [c for c in helm if "upgrade --install argo" in c][0]
        self.assertIn("-n wf ", install)
        self.assertIn("workflowNamespaces={research}", install)

    def test_an_existing_prometheus_operator_is_never_touched_even_when_its_release_exists(self):
        done, helm, _ = self.run_script(
            crds="workflows.argoproj.io prometheusagents.monitoring.coreos.com",
            releases="kube-prometheus-stack@kube-prometheus-stack",
        )
        self.assertIn("already has a Prometheus Operator", done.stdout)
        self.assertFalse([c for c in helm if "kube-prometheus-stack" in c])

    def test_dry_run_changes_nothing(self):
        done, helm, calls = self.run_script("--dry-run")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(helm, [])
        self.assertFalse([c for c in calls if "annotate" in c or "create namespace" in c])
        self.assertIn("[dry-run] helm upgrade --install argo", done.stdout)

    def test_uninstall_removes_only_what_the_script_installed(self):
        done, helm, _ = self.run_script(
            "--uninstall",
            releases="argo@argo-system kube-prometheus-stack@prometheus-system",
            marked="argo-system",
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual([c for c in helm if "uninstall" in c], ["helm uninstall argo -n argo-system"])
        self.assertIn("not installed by this script", done.stdout)

    def test_uninstall_removes_both_when_both_were_installed_by_the_script(self):
        done, helm, _ = self.run_script(
            "--uninstall",
            releases="argo@argo-system kube-prometheus-stack@prometheus-system",
            marked="argo-system prometheus-system",
        )
        self.assertEqual(
            sorted(c for c in helm if "uninstall" in c),
            ["helm uninstall argo -n argo-system", "helm uninstall kube-prometheus-stack -n prometheus-system"],
        )

    def test_the_prometheus_namespace_can_be_chosen(self):
        _, helm, _ = self.run_script("--prometheus-namespace", "metrics-system")
        self.assertIn("-n metrics-system", [c for c in helm if "upgrade --install kube-prometheus-stack" in c][0])

    def test_an_unknown_option_is_refused(self):
        done, _, _ = self.run_script("--nope")
        self.assertEqual(done.returncode, 2)


if __name__ == "__main__":
    unittest.main()
