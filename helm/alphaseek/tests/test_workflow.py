"""Render the native coordinator schedule and its runtime settings."""

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[3]


@unittest.skipUnless(shutil.which("helm"), "helm is required")
class WorkflowTests(unittest.TestCase):
    def render(self, overrides=None):
        with tempfile.TemporaryDirectory() as directory:
            values = Path(directory) / "values.json"
            values.write_text(json.dumps(overrides or {}))
            result = subprocess.run(
                [
                    "helm",
                    "template",
                    "a7k",
                    str(REPO / "helm/alphaseek"),
                    "--namespace",
                    "a7k-system",
                    "--set",
                    "models.default.apiKey=test",
                    "--set",
                    "shared.nfs.server=files.example,shared.nfs.path=/exports/a7k",
                    "-f",
                    str(values),
                ],
                text=True,
                capture_output=True,
                check=True,
            )
        docs = [doc for doc in yaml.safe_load_all(result.stdout) if doc]
        identities = [(doc["apiVersion"], doc["kind"], doc["metadata"]["name"]) for doc in docs]
        self.assertEqual(len(identities), len(set(identities)), "duplicate Kubernetes resource identity")
        return docs

    def test_single_coordinator_preserves_schedule(self):
        docs = self.render()
        self.assertFalse(any("argoproj.io" in str(doc) for doc in docs))
        self.assertFalse(any(doc["kind"] in ("ServiceAccount", "Role", "RoleBinding") for doc in docs))
        [cron] = [doc for doc in docs if doc["kind"] == "CronJob"]
        self.assertEqual(cron["apiVersion"], "batch/v1")
        spec = cron["spec"]
        self.assertEqual(spec["schedule"], "30 16 * * 1-5")
        self.assertEqual(spec["timeZone"], "Asia/Shanghai")
        self.assertEqual(spec["concurrencyPolicy"], "Forbid")
        self.assertEqual(spec["startingDeadlineSeconds"], 3600)
        self.assertEqual(spec["successfulJobsHistoryLimit"], 3)
        self.assertEqual(spec["failedJobsHistoryLimit"], 3)
        self.assertIs(spec["suspend"], False)
        job = spec["jobTemplate"]["spec"]
        self.assertEqual(job["backoffLimit"], 0)
        pod = job["template"]["spec"]
        self.assertEqual(pod["restartPolicy"], "Never")
        [container] = pod["containers"]
        self.assertNotIn("activeDeadlineSeconds", cron["spec"]["jobTemplate"]["spec"])
        self.assertNotIn("activeDeadlineSeconds", pod)
        self.assertEqual(container["command"], ["/opt/hermes/.venv/bin/python"])
        self.assertEqual(container["args"], ["/opt/alphaseek/a7k/round/run.py", "a-share"])
        self.assertEqual(container["securityContext"], {"runAsUser": 10000, "runAsGroup": 10000, "runAsNonRoot": True})
        env = {row["name"]: row for row in container["env"]}
        self.assertEqual(env["ALPHASEEK_IMAGE"]["value"], container["image"])
        self.assertEqual(
            env["ALPHASEEK_RUN"]["valueFrom"]["fieldRef"]["fieldPath"],
            "metadata.labels['batch.kubernetes.io/job-name']",
        )
        self.assertIn("secretKeyRef", env["ALPHASEEK_LLM_API_KEY"]["valueFrom"])
        volumes = {row["name"]: row for row in pod["volumes"]}
        self.assertEqual(
            volumes["shared"]["nfs"], {"server": "files.example", "path": "/exports/a7k", "readOnly": False}
        )
        self.assertIn({"name": "shared", "mountPath": env["ALPHASEEK_SHARED"]["value"]}, container["volumeMounts"])
        self.assertEqual([d["metadata"]["name"] for d in docs if d["kind"] == "PersistentVolumeClaim"], ["a7k-stocks"])
        [config] = [doc["data"] for doc in docs if doc["kind"] == "ConfigMap"]
        hermes = yaml.safe_load(config["config.yaml"])
        self.assertEqual(hermes["terminal"]["backend"], "local")
        self.assertNotIn("delegation", hermes["platform_toolsets"]["cli"])
        self.assertIn("stocks", hermes["mcp_servers"])
        self.assertEqual(hermes["plugins"]["disabled"], ["alphaseek-flame", "hermes-flamepy"])

    def test_custom_model_capabilities(self):
        docs = self.render({"models": {"default": {"structuredOutput": True, "contextLength": 32768}}})
        cron = next(d for d in docs if d["kind"] == "CronJob")
        container = cron["spec"]["jobTemplate"]["spec"]["template"]["spec"]["containers"][0]
        env = {e["name"]: e.get("value") for e in container["env"]}
        self.assertEqual(env["ALPHASEEK_STRUCTURED_OUTPUT"], "true")
        config = next(d["data"]["config.yaml"] for d in docs if d["kind"] == "ConfigMap")
        self.assertEqual(yaml.safe_load(config)["model"]["context_length"], 32768)

    def test_suspend_and_client_settings(self):
        docs = self.render(
            {
                "workflows": {"a-share": {"suspend": True, "schedule": "0 12 * * *"}},
                "mcp": {"stocks": {"allowedNamespaces": ["research-workers"]}},
                "flame": {"config": "cluster: example", "credentialsSecret": "tls", "volume": "reports"},
                "models": {"other": {"name": "model", "apiKey": "key", "baseUrl": "https://example.org"}},
                "intents": {"a-share": {"models": ["default", "other"]}},
            }
        )
        [cron] = [doc for doc in docs if doc["kind"] == "CronJob"]
        [policy] = [doc for doc in docs if doc["kind"] == "NetworkPolicy"]
        self.assertIn(
            {"namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "research-workers"}}},
            policy["spec"]["ingress"][0]["from"],
        )
        self.assertIs(cron["spec"]["suspend"], True)
        self.assertEqual(cron["spec"]["schedule"], "0 12 * * *")
        pod = cron["spec"]["jobTemplate"]["spec"]["template"]["spec"]
        volumes = {row["name"]: row for row in pod["volumes"]}
        self.assertEqual(volumes["flame-tls"]["secret"], {"secretName": "tls", "defaultMode": 0o440})
        self.assertEqual(volumes["flame-config"]["configMap"]["name"], "a7k-flame")
        env = {row["name"]: row for row in pod["containers"][0]["env"]}
        self.assertEqual(env["ALPHASEEK_VOLUME"]["value"], "reports")
        self.assertEqual(env["ALPHASEEK_LLM_API_KEY_OTHER"]["valueFrom"]["secretKeyRef"]["key"], "llm-api-key-other")

    def test_tls_credentials_with_endpoint(self):
        for key in ("credentialsSecret", "tlsSecret"):
            with self.subTest(key=key):
                docs = self.render({"flame": {"endpoint": "grpcs://flame:8080", key: "client-certs"}})
                cron = next(doc for doc in docs if doc["kind"] == "CronJob")
                pod = cron["spec"]["jobTemplate"]["spec"]["template"]["spec"]
                tls = next(volume for volume in pod["volumes"] if volume["name"] == "flame-tls")
                self.assertEqual(tls["secret"]["secretName"], "client-certs")
                env = {row["name"]: row.get("value") for row in pod["containers"][0]["env"]}
                for field, filename in [("CA", "ca.crt"), ("CERT", "tls.crt"), ("KEY", "tls.key")]:
                    self.assertEqual(env[f"FLAME_{field}_FILE"], f"/etc/alphaseek/flame-tls/{filename}")

    def test_requires_explicit_storage(self):
        for value in ["shared.nfs.path=relative", "shared.nfs.server=", "flame.volume="]:
            result = subprocess.run(
                [
                    "helm",
                    "template",
                    "a7k",
                    str(REPO / "helm/alphaseek"),
                    "--set",
                    "models.default.apiKey=test,shared.nfs.server=files,shared.nfs.path=/reports",
                    "--set",
                    value,
                ],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(value.split("=")[0], result.stderr)


if __name__ == "__main__":
    unittest.main()
