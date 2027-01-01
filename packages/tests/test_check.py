"""python3 -m unittest discover -s packages/tests"""
import contextlib
import copy
import datetime
import hashlib
import io
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import check  # noqa: E402

REPO = HERE.parent.parent
DAY = "2026-01-02"
NEW = "models/testnet/dream-video/"
CARD = "NVIDIA RTX PRO 6000 Blackwell Server Edition"
PINNED = {"url": "https://example.org/reports/" + "a" * 40 + "/report.md"}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def h(text):
    return sha(text.encode())


def copy_of(value):
    """Without shared parts, as if read from a file."""
    return json.loads(json.dumps(value))


def licence(name, sources):
    return {"name": name, "text_url": "https://example.org/licence", "status": "verified", "sources": sources,
            "terms": {"commercial_use": True, "revenue_limit_usd": 10000000, "forbidden_regions": ["Atlantis"], "redistribution": False,
                      "attribution": True, "use_restrictions": "No use against the law.", "pass_on_restrictions": True},
            "check": {"by": "A. Reviewer", "on": DAY, "conclusion": "Read the text; the page and the registration agree.", "evidence": copy_of(PINNED)}}


def dream(entry="dream-720p", gpu=CARD, cpu=None):
    """Registry and manifest of a video model that does not exist, laid out like the real ones."""
    weights = {"unet": {"file": "unet/dream.safetensors", "bytes": 900, "sha256": h("unet")},
               "text": {"file": "text/encoder.safetensors", "bytes": 80, "sha256": h("text")}}
    spec = {"width": 1280, "height": 704, "frames": 121, "fps": 24, "steps": 30, "loras": None}
    registry = {"format": "ivc-registry-1", "env_class_id": h("env" + gpu),
                "env_class": {"gpu_name": gpu, "hardware": {"gpu_name": gpu, "total_vram_mib_range": [96000, 99000], **({"cpu_model": cpu} if cpu else {})}},
                "model_ids": {entry: h("registration" + gpu)},
                "models": {entry: {"kind": "video", "source": {"repo": "dream-lab/Dream-3", "revision": "d" * 40}, "weights": weights,
                                   "specs": [{**spec, "steps": 8}, spec]}}}
    manifest = {"artifacts": {"files": [{"path": w["file"], "size_bytes": w["bytes"], "digest": "sha256:" + w["sha256"]} for w in weights.values()]},
                "identity": {"model_id": "0x" + h("chain" + gpu), "profile_version": 1},
                "ivc_registry": {"entry": entry, "env_class_id": registry["env_class_id"], "model_id": "0x" + registry["model_ids"][entry]},
                "metadata": {"license_ref": "dream-1.0"}, "model_config_summary": {"context_length": 0},
                "pricing_profile": {"initial_output_price": 5000}, "profile_spec": {"require_encrypted": False, "task_types": ["VIDEO_GENERATION"]},
                "source": {"repo_id": "dream-lab/Dream-3", "revision": "d" * 40},
                "verification_profile": {"evidence_schema": {"required_infer_evidence": [{"max_encoded_size_bytes": 2000}, {"max_encoded_size_bytes": 3000}]}}}
    return registry, manifest


def package():
    """A new model with an engine and a connection that no existing package has, ready to be opened."""
    page = {"url": f"https://huggingface.co/dream-lab/Dream-3/blob/{'d' * 40}/README.md", "says": "dream-1.0", "read_on": DAY}
    check_page = {"url": f"https://huggingface.co/dream-lab/frame-check/raw/{'e' * 40}/README.md", "says": "mit", "read_on": DAY}
    code = {"covers": "dream-server", "licence": licence("mit", [{"url": "https://example.org/dream-server", "says": "mit", "read_on": DAY}])}
    code["licence"]["terms"]["redistribution"] = True
    chain = {"url": check.RAW + NEW + "manifest.json", "says": "dream-1.0", "read_on": DAY}
    return copy_of({
        "format": 1, "id": "dream-3-video", "label": "Video, Dream 3",
        "lifecycle": {"state": "open", "state_date": DAY, "retire_on": None, "retire_on_none": "No end date.", "successor": None,
                      "successor_none": "None planned.", "on_replacement": {"old_nodes": "finish_then_stop", "notice_days": 14}},
        "components": [
            {"id": "denoiser", "role": "model", "repo": "dream-lab/Dream-3", "revision": "d" * 40, "path_prefix": "", "registered_files": ["unet/*"], "extra_files": [],
             "licence": licence("dream-1.0", [page, chain])},
            {"id": "text", "role": "text_encoder", "repo": "dream-lab/Dream-3", "revision": "d" * 40, "path_prefix": "", "registered_files": ["text/encoder.safetensors"], "extra_files": [],
             "licence": licence("dream-1.0", [page, chain])},
            {"id": "frame-check", "role": "safety", "repo": "dream-lab/frame-check", "revision": "e" * 40, "path_prefix": "onnx/", "registered_files": [],
             "extra_files": [{"path": "model.onnx", "sha256": h("safety")}], "licence": licence("mit", [check_page])}],
        "engine": {
            "name": "dream-server", "publisher": "Dream Lab",
            "packages": [
                {"version": "1.0", "url": "https://example.org/dream-1.0.tar.gz", "sha256": h("engine 1.0"), "published_on": DAY, "env_class_ids": [h("env" + CARD)], "chain_model_ids": None, "chain_model_ids_none": "Built for an environment class.",
                 "withdrawn": {"on": DAY, "reason": "Leaked memory."}},
                {"version": "1.1", "url": "https://example.org/dream-1.1.tar.gz", "sha256": h("engine 1.1"), "published_on": DAY, "env_class_ids": [h("env" + CARD)], "chain_model_ids": None, "chain_model_ids_none": "Built for an environment class.",
                 "withdrawn": None, "withdrawn_none": "In use."}],
            "on_withdrawal": "stop_now",
            "connection": {"protocol": "dream-jobs-v2", "link": "plain_loopback", "credentials": ["dream_token"], "node_data_listener": False,
                           "health": {"path": "/status?full=1", "passes": "HTTP 200 with ready true."}},
            "licences": [code]},
        "needs": {"os": "linux", "arch": "x86_64", "driver_min": "580.65", "ram_gb": 64, "disk_gb": 90, "ram_disk_basis": "measured"},
        "variants": [{"id": "dream-3-720p", "label": "Dream 3, 720p", "profile_kind": "video_v9", "task_type": "VIDEO_GENERATION", "input_media_types": ["text/plain", "audio/wav"],
                      "output_media_type": "video/webm", "max_opening_bytes": 3000, "limits": {"width": 1280, "height": 704, "frames": 121, "fps": 24, "steps": 30}}],
        "cards": [{"id": "rtx-pro-6000-server", "gpu_name": CARD, "vram_mib": [96000, 99500]}],
        "support": [{
            "card": "rtx-pro-6000-server", "variant": "dream-3-720p", "network": "trueopen-testnet-1", "profile_version": 1, "chain_model_id": h("chain" + CARD),
            "manifest_url": check.RAW + NEW + "manifest.json", "manifest_sha256": "", "registry_url": check.RAW + NEW + "registry.json", "registry_sha256": "",
            "registry_entry": "dream-720p", "env_class_id": h("env" + CARD), "min_price_bid": 5000, "cpu_model": None, "cpu_model_none": "Not bound to a CPU.",
            "registered": True, "calibrated": True, "calibrated_evidence": {"path": "packages/evidence/dream.md", "sha256": h("report")}, "cross_host_checked": True, "cross_host_evidence": PINNED, "onboarding": "open", "ask_first_reason": None, "ask_first_reason_none": "Open.",
            "free_vram_mib": 60000, "share_card": False, "vram_peak_mib": 52000, "vram_peak_method": "nvidia-smi every 0.2 s over 20 orders of the largest size",
            "cold_start_s": 90, "longest_order_s": 400}],
        "safety": {"required_components": ["frame-check"], "removal_is_detected": True},
        "privacy": {"input_encrypted": False, "logs_without_content": True, "telemetry_off": True, "telemetry_env": {"DREAM_TELEMETRY": "0"}, "evidence": PINNED},
        "self_test": {"cases": [{"id": "boat", "variant": "dream-3-720p", "request": {"path": "packages/selftest/boat.json", "sha256": h("boat")},
                                 "inputs": [{"path": "packages/selftest/sound.wav", "sha256": h("sound")}], "pass_if": [{"measure": "seconds", "op": "le", "value": 400}]}]}})


class Repo(unittest.TestCase):
    """A small repository in a temporary directory with the made-up model."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = pathlib.Path(folder.name).resolve() / "repo"
        self.registry, self.manifest = dream()
        self.p = package()
        self.write("packages/selftest/boat.json", b"boat")
        self.write("packages/selftest/sound.wav", b"sound")
        self.write("packages/evidence/dream.md", b"report")

    def write(self, name, raw):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        return sha(raw)

    def pin(self, row, folder, registry, manifest):
        """Writes both files and puts their hashes where they belong."""
        row["registry_url"], row["manifest_url"] = check.RAW + folder + "registry.json", check.RAW + folder + "manifest.json"
        row["registry_sha256"] = self.write(folder + "registry.json", json.dumps(registry).encode())
        if "ivc_registry" in manifest:
            manifest["ivc_registry"].update(registry_sha256="0x" + row["registry_sha256"], registry_uri=row["registry_url"])
        row["manifest_sha256"] = self.write(folder + "manifest.json", json.dumps(manifest).encode())

    def run_check(self, pin=True, raw=None):
        if pin:
            self.pin(self.p["support"][0], NEW, self.registry, self.manifest)
        self.write("packages/dream-3-video.json", raw if raw is not None else json.dumps(self.p).encode())
        return next(r for r in check.check(self.root) if r.path.stem == "dream-3-video")

    def clean(self, result=None):
        self.assertEqual((result or self.run_check()).problems, [])

    def broken(self, *expected, **kw):
        """Exactly these problems, in any order: each text must be found, and nothing else reported."""
        found = self.run_check(**kw).problems
        for text in expected:
            self.assertTrue(any(text in p for p in found), f"{text!r} not in {found}")
        self.assertEqual([p for p in found if not any(text in p for text in expected)], [])

    def fresh(self):
        self.registry, self.manifest = dream()
        self.p = package()


def put(value, path, new):
    for key in path[:-1]:
        value = value[key]
    value[path[-1]] = new


def get(value, path):
    for key in path:
        value = value[key]
    return value


def missing(holder, key, why="Because.", end="_none"):
    """Makes a value null, with a reason."""
    for old in ("_none", "_unknown"):
        holder.pop(key + old, None)
    holder.update({key: None, key + end: why})


def objects(value, path=()):
    if isinstance(value, dict):
        yield path
    for key, item in value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ():
        yield from objects(item, path + (key,))


class NewModels(Repo):
    def test_new_model_with_its_own_engine_and_connection_can_be_open(self):
        result = self.run_check()
        self.assertEqual((result.state, result.problems, result.unknowns, result.conflicts), ("open", [], [], []))

    def test_new_card_is_a_new_row(self):
        gpu, folder = "NVIDIA RTX PRO 6000 Blackwell Workstation Edition", "models/testnet/dream-video-ws/"
        registry, manifest = dream(gpu=gpu, cpu="Some CPU 9000")
        row = {**self.p["support"][0], "card": "rtx-pro-6000-workstation", "chain_model_id": h("chain" + gpu), "env_class_id": h("env" + gpu), "cpu_model": "Some CPU 9000"}
        del row["cpu_model_none"]
        self.pin(row, folder, registry, manifest)
        self.p["cards"].append({"id": "rtx-pro-6000-workstation", "gpu_name": gpu, "vram_mib": [96000, 99500]})
        self.p["support"].append(row)
        for c in self.p["components"][:2]:
            c["licence"]["sources"].append({"url": row["manifest_url"], "says": "dream-1.0", "read_on": DAY})
        self.broken("support[1].env_class_id: no engine package in use names it")
        self.p["engine"]["packages"][1]["env_class_ids"].append(h("env" + gpu))
        self.clean()

    def test_new_card_on_a_real_model(self):
        """The registered video files with another card's name, added to the real package."""
        name, old = "wan2.2-i2v-a14b-video", "models/testnet/video-pro6000s/v2/"
        for path in (
            old + "registry.json",
            old + "manifest.canonical.json",
            "models/testnet/video-720p-pro6000s/manifest.canonical.json",
            "models/trueopen-testnet-2/video-pro6000s/registry.json",
            "models/trueopen-testnet-2/video-pro6000s/manifest.canonical.json",
            "models/trueopen-testnet-2/video-720p-pro6000s/manifest.canonical.json",
            "models/trueopen-testnet-2/public-video-pro6000s/registry.json",
            "models/trueopen-testnet-2/public-video-pro6000s/manifest.canonical.json",
            "models/trueopen-testnet-2/public-video-720p-pro6000s/manifest.canonical.json",
        ):
            self.write(path, (REPO / path).read_bytes())
        p = json.loads((REPO / "packages" / (name + ".json")).read_bytes())
        registry = json.loads((REPO / old / "registry.json").read_bytes())
        manifest = json.loads((REPO / old / "manifest.canonical.json").read_bytes())
        gpu = "NVIDIA RTX PRO 6000 Blackwell Max-Q Workstation Edition"
        registry["env_class"]["gpu"]["name"], registry["env_class_id"] = gpu, h("max-q")
        manifest["ivc_registry"]["env_class_id"], manifest["identity"]["model_id"] = h("max-q"), "0x" + h("chain max-q")
        row = {**copy.deepcopy(p["support"][0]), "card": "rtx-pro-6000-max-q", "env_class_id": h("max-q"), "chain_model_id": h("chain max-q"),
               "cross_host_checked": False, "cross_host_evidence": None, "cross_host_evidence_none": "Not compared.", "onboarding": "ask_first", "ask_first_reason": "Not compared across hosts yet."}
        del row["ask_first_reason_none"], row["cross_host_evidence_unknown"]
        self.pin(row, "models/testnet/video-max-q/", registry, manifest)
        p["cards"].append({"id": "rtx-pro-6000-max-q", "gpu_name": gpu, "vram_mib": [96000, 99500]})
        p["support"].append(row)
        for c in p["components"]:
            c["licence"]["sources"].append({"url": row["manifest_url"], "says": "", "read_on": DAY})
        self.write(f"packages/{name}.json", json.dumps(p).encode())
        self.assertEqual([r.problems for r in check.check(self.root)], [[]])

    def test_draft_before_registration(self):
        self.p["lifecycle"]["state"] = "draft"
        row = self.p["support"][0]
        for key in ("profile_version", "chain_model_id", "manifest_url", "manifest_sha256", "registry_url", "registry_sha256", "registry_entry", "env_class_id", "min_price_bid"):
            missing(row, key, end="_unknown")
        row["registered"] = False
        result = self.run_check(pin=False)
        self.clean(result)
        self.assertEqual(len(result.unknowns), 9)
        for key, value in (("manifest_url", check.RAW + NEW + "x.json"), ("manifest_sha256", h("x"))):
            before = copy.deepcopy(self.p)
            row[key] = value
            del row[key + "_unknown"]
            self.clean(self.run_check(pin=False))
            self.p = before
            row = self.p["support"][0]

    def test_model_without_registry(self):
        """As the registered text models: the manifest alone, and any card."""
        def bare():
            row, card = self.p["support"][0], self.p["cards"][0]
            self.pin(row, NEW, self.registry, {k: v for k, v in self.manifest.items() if k != "ivc_registry"})
            for key in ("registry_url", "registry_sha256", "registry_entry", "env_class_id"):
                row[key], row[key + "_none"] = None, "No registry."
            self.p["support"].append({**row, "card": "other"})
            self.p["cards"].append({**card, "id": "other", "gpu_name": "Another card"})
            self.p["variants"][0]["limits"] = {"context_length": 0}
            for item in self.p["engine"]["packages"]:
                item.update(env_class_ids=None, env_class_ids_none="The registration has no environment class.", chain_model_ids=[row["chain_model_id"]])
                del item["chain_model_ids_none"]
        bare()
        self.clean(self.run_check(pin=False))
        for ids in ([h("another model")], None):
            self.p["engine"]["packages"][1]["chain_model_ids"] = ids
            self.p["engine"]["packages"][1].update({} if ids else {"chain_model_ids_none": "Forgotten."})
            self.broken("support[0].chain_model_id: no engine package in use names it", "support[1].chain_model_id: no engine package", pin=False)
        self.fresh()
        bare()
        self.p["variants"][0]["limits"] = {"context_length": 4096}
        self.broken("limits.context_length: is 4096, but the registration of support[0] (largest value) says 0", "registration of support[1]", pin=False)
        self.fresh()
        bare()
        self.p["support"].pop()
        self.p["cards"].pop()
        self.p["support"][0].update(card=None, card_none="Not named.")
        self.p["cards"] = []
        self.broken("support[0].card: an open package needs a named card", pin=False)
        self.p["lifecycle"]["state"] = "testnet"
        self.clean(self.run_check(pin=False))


class RealPackages(unittest.TestCase):
    def test_all_pass_and_none_is_open(self):
        results = check.check(REPO)
        self.assertEqual({r.path.stem: r.problems for r in results}, {name: [] for name in (
            "huihui-qwen3.8-27b-abliterated-fp8-text", "illustrious-xl-2.0-image", "qwen3-tts-1.7b-speech", "qwen3.5-4b-fp8-text", "qwen3.8-27b-fp8-text", "wan2.2-i2v-a14b-video")})
        self.assertEqual({r.state for r in results}, {"testnet"})
        t2_counts = {r.path.stem: sum(1 for row in r.data["support"] if row["network"] == "trueopen-testnet-2") for r in results}
        self.assertEqual(t2_counts, {
            "huihui-qwen3.8-27b-abliterated-fp8-text": 0,
            "illustrious-xl-2.0-image": 2,
            "qwen3-tts-1.7b-speech": 2,
            "qwen3.5-4b-fp8-text": 0,
            "qwen3.8-27b-fp8-text": 0,
            "wan2.2-i2v-a14b-video": 4,
        })
        text_protocols = {
            r.path.stem: r.data["engine"]["connection"]["protocol"]
            for r in results
            if r.data["engine"]["name"] == "text"
        }
        self.assertEqual(text_protocols, {
            "huihui-qwen3.8-27b-abliterated-fp8-text": "openai-local",
            "qwen3.5-4b-fp8-text": "openai-local",
            "qwen3.8-27b-fp8-text": "openai-local",
        })

    def test_the_known_licence_conflicts_are_reported(self):
        found = {r.path.stem: "\n".join(r.conflicts) for r in check.check(REPO)}
        self.assertIn("'creativeml-openrail-m', 'fair-ai-public-license-1.0-sd'", found["illustrious-xl-2.0-image"])
        self.assertIn("'', 'apache-2.0'", found["wan2.2-i2v-a14b-video"])

    def test_none_can_be_called_open(self):
        for path in sorted((REPO / "packages").glob("*.json")):
            data = json.loads(path.read_bytes())
            data["lifecycle"]["state"] = "open"
            with tempfile.TemporaryDirectory() as folder:
                copy_path = pathlib.Path(folder) / path.name
                copy_path.write_text(json.dumps(data))
                p = check.Package(REPO, copy_path).check()
            text = "\n".join(p.problems)
            if data["engine"]["packages"] is None:
                self.assertIn("an open package needs a published engine package", text)
            else:
                self.assertIn("no engine package in use names it", text)
            self.assertIn("an open package needs every licence verified", text)

    def test_published_media_engine_packages(self):
        results = {r.path.stem: r.data for r in check.check(REPO)}
        expected = {
            "illustrious-xl-2.0-image": (
                "https://github.com/TrueOpen/public-model-registry/releases/download/engines-media-v0.1.0-testnet/image-engine.tar.gz",
                "1de156f8b679c4990261fd899c4c7f70c0a4161d696b3f291ecdd592cc302718",
                ["5cb1214ac18e8f8728e0b530269f8df58699822fe2a4f527f7d6c7f65ea3f729"],
            ),
            "qwen3-tts-1.7b-speech": (
                "https://github.com/TrueOpen/public-model-registry/releases/download/engines-media-v0.1.0-testnet/speech-engine.tar.gz",
                "8d04878d55d11f107a77a5a482ca37bf99223d76073a2af73c8194358690b9d4",
                ["a1b62843c07618844ca3edc3f60cb2ed06bc1c367fe471b5315ca1606ef4ee1c"],
            ),
        }
        for stem, (url, sha256, env_ids) in expected.items():
            pkg = results[stem]
            self.assertEqual(pkg["lifecycle"]["state"], "testnet")
            self.assertEqual(pkg["engine"]["publisher"], "TrueOpen")
            self.assertEqual(len(pkg["engine"]["packages"]), 1)
            entry = pkg["engine"]["packages"][0]
            self.assertEqual(entry["version"], "0.1.0-testnet")
            self.assertEqual(entry["published_on"], "2026-12-30")
            self.assertEqual(entry["url"], url)
            self.assertEqual(entry["sha256"], sha256)
            self.assertEqual(entry["env_class_ids"], env_ids)
            self.assertIsNone(entry["withdrawn"])
            self.assertIn("must not register for the verifier role", entry["note"])
            self.assertIn("stake for verification", entry["note"])
            self.assertIn("model weights and pip-installed third-party packages remain under their own respective licenses", entry["note"])
            lic = pkg["engine"]["licences"][0]["licence"]
            self.assertEqual(lic["name"], "apache-2.0")
            self.assertEqual(lic["text_url"], "https://www.apache.org/licenses/LICENSE-2.0")
            self.assertEqual(lic["status"], "unverified")
            self.assertEqual(lic["sources"][0]["url"], url)
            self.assertEqual(lic["sources"][0]["says"], "apache-2.0")
            self.assertIn("model weights and pip-installed third-party packages remain under their own respective licenses", lic["note"])

    def test_published_video_engine_package(self):
        results = {r.path.stem: r.data for r in check.check(REPO)}
        pkg = results["wan2.2-i2v-a14b-video"]
        url = "https://github.com/TrueOpen/public-model-registry/releases/download/engines-video-v0.1.0-testnet/video-engine.tar.gz"
        self.assertEqual(pkg["lifecycle"]["state"], "testnet")
        self.assertEqual(pkg["engine"]["publisher"], "TrueOpen")
        self.assertEqual(len(pkg["engine"]["packages"]), 1)
        entry = pkg["engine"]["packages"][0]
        self.assertEqual(entry["version"], "0.1.0-testnet")
        self.assertEqual(entry["published_on"], "2026-12-31")
        self.assertEqual(entry["url"], url)
        self.assertEqual(entry["sha256"], "8dce6f9a7e4bbcb06a55a6ed41fc5d210d3cd4472bc77a5eeabce700d46e8df9")
        self.assertEqual(entry["env_class_ids"], ["b28291fec75d514245f5b554420558d955cb9ebb52fbbf78ca19247cb2272572"])
        self.assertIsNone(entry["withdrawn"])
        self.assertIn("must not register for the verifier role", entry["note"])
        self.assertIn("stake for verification", entry["note"])
        self.assertIn("no runtime output safety screening", entry["note"])
        self.assertIn("model weights and pip-installed third-party packages remain under their own respective licenses", entry["note"])
        self.assertIn("4bfb6f835adb046b3759a8cf7d1049f1bd07eb66", entry["note"])
        conn = pkg["engine"]["connection"]
        self.assertEqual(conn["protocol"], "ivc-service")
        self.assertEqual(conn["link"], "plain_loopback")
        self.assertEqual(conn["credentials"], [])
        self.assertIs(conn["node_data_listener"], True)
        self.assertEqual(conn["health"]["path"], "/v1/health")
        lic0 = pkg["engine"]["licences"][0]["licence"]
        self.assertEqual(lic0["name"], "apache-2.0")
        self.assertEqual(lic0["text_url"], "https://www.apache.org/licenses/LICENSE-2.0")
        self.assertEqual(lic0["status"], "unverified")
        self.assertEqual(lic0["sources"][0]["url"], url)
        self.assertEqual(lic0["sources"][0]["says"], "apache-2.0")
        self.assertIn("model weights and pip-installed third-party packages remain under their own respective licenses", lic0["note"])
        lic1 = pkg["engine"]["licences"][1]["licence"]
        self.assertEqual(lic1["name"], "GPL-3.0")
        self.assertIn("4bfb6f835adb046b3759a8cf7d1049f1bd07eb66", lic1["text_url"])
        self.assertNotIn("before an engine package is published", pkg["privacy"]["logs_without_content_unknown"])
        self.assertNotIn("No engine package is published", pkg["privacy"]["evidence_unknown"])

    def test_testnet2_public_engine_support_rows_match_published_packages(self):
        results = {r.path.stem: r.data for r in check.check(REPO)}
        expected = [
            (
                "illustrious-xl-2.0-image",
                "illustrious-xl-2.0-image",
                "ece2d3ce0e3e2cf0fa0b5a5aa5b4b886a61b9fe8c00b76afd120f22da58e39e5",
                "c6f891f09a7f446b4bd85b2d2a7054a6cce9a9f815795f18b5bb7931dc6b3b63",
                "f65b94babea7668a4133d042418654845bde095ce67ac7f06ec4e94a977f7b35",
                "5cb1214ac18e8f8728e0b530269f8df58699822fe2a4f527f7d6c7f65ea3f729",
                False,
                False,
            ),
            (
                "qwen3-tts-1.7b-speech",
                "qwen3-tts-1.7b-speech-public",
                "dca8e5fa0d929da06a1909ea65abd43ee9d1ea7e0075dafc86afbf8937f9b058",
                "f28ed6feeaa235076c4180f433629107ff7377fc3c3015e4888259b401d70593",
                "6c45a465acc8d564a5bb449d00cc2466f5ef1d34ac24cb43976d040a73914ba8",
                "a1b62843c07618844ca3edc3f60cb2ed06bc1c367fe471b5315ca1606ef4ee1c",
                False,
                False,
            ),
            (
                "wan2.2-i2v-a14b-video",
                "wan2.2-i2v-480p-video-public",
                "1218d6068d70efbf4f663137ad9b5e221e96f3cdaa06456b50c74c1bc64cafd8",
                "34d65999417f23e699b60cf6a90607be4f8877400ff2bdcacbd736ff06bb0860",
                "ffb57528619694caf31d291dfcba6d84d557ddbc77606be6ac601b840ea3184e",
                "b28291fec75d514245f5b554420558d955cb9ebb52fbbf78ca19247cb2272572",
                True,
                True,
            ),
            (
                "wan2.2-i2v-a14b-video",
                "wan2.2-i2v-720p-video-public",
                "32ff3b0825aa84f14fdc615959d75f63dafe93957ea0a5dae163769832492358",
                "2d6bdb00c4bba7e7c095a9d4122e09b92fc656c117c210ea3061a5cbbb421d5e",
                "ffb57528619694caf31d291dfcba6d84d557ddbc77606be6ac601b840ea3184e",
                "b28291fec75d514245f5b554420558d955cb9ebb52fbbf78ca19247cb2272572",
                True,
                True,
            ),
        ]
        for stem, variant, chain_mid, msha, rsha, env_id, calibrated, cross_host in expected:
            pkg = results[stem]
            matches = [
                row for row in pkg["support"]
                if row["network"] == "trueopen-testnet-2"
                and row["card"] == "rtx-pro-6000-server"
                and row["variant"] == variant
                and row["env_class_id"] == env_id
            ]
            self.assertEqual(len(matches), 1, f"{stem} {variant}")
            row = matches[0]
            self.assertEqual(row["chain_model_id"], chain_mid)
            self.assertEqual(row["manifest_sha256"], msha)
            self.assertEqual(row["registry_sha256"], rsha)
            self.assertIsNone(row["cpu_model"])
            self.assertIs(row["registered"], True)
            self.assertIs(row["calibrated"], calibrated)
            self.assertIs(row["cross_host_checked"], cross_host)
            self.assertEqual(row["onboarding"], "ask_first")
            published_envs = {
                eid
                for ep in (pkg["engine"]["packages"] or [])
                if ep["withdrawn"] is None
                for eid in (ep["env_class_ids"] or [])
            }
            self.assertIn(env_id, published_envs)

    def test_registry_gpu_memory_total_mib_range_ivcw_env_2(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            registry, manifest = dream()
            registry["env_class"] = {
                "format": "ivcw-env-2",
                "gpu": {"name": CARD, "memory_total_mib": [96000, 99500]},
            }
            p = package()
            row = p["support"][0]
            reg_raw = json.dumps(registry).encode()
            (root / NEW).mkdir(parents=True, exist_ok=True)
            (root / NEW / "registry.json").write_bytes(reg_raw)
            row["registry_sha256"] = sha(reg_raw)
            manifest["ivc_registry"].update(registry_sha256="0x" + row["registry_sha256"], registry_uri=row["registry_url"])
            man_raw = json.dumps(manifest).encode()
            (root / NEW / "manifest.json").write_bytes(man_raw)
            row["manifest_sha256"] = sha(man_raw)
            for name, raw in (("packages/selftest/boat.json", b"boat"), ("packages/selftest/sound.wav", b"sound"), ("packages/evidence/dream.md", b"report")):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
            pkg_path = root / "packages/dream-3-video.json"
            pkg_path.write_text(json.dumps(p))
            self.assertEqual(check.Package(root, pkg_path).check().problems, [])

            # Out-of-range [low, high] must fail card check
            registry["env_class"]["gpu"]["memory_total_mib"] = [96000, 99999]
            reg_raw = json.dumps(registry).encode()
            (root / NEW / "registry.json").write_bytes(reg_raw)
            row["registry_sha256"] = sha(reg_raw)
            manifest["ivc_registry"]["registry_sha256"] = "0x" + row["registry_sha256"]
            man_raw = json.dumps(manifest).encode()
            (root / NEW / "manifest.json").write_bytes(man_raw)
            row["manifest_sha256"] = sha(man_raw)
            pkg_path.write_text(json.dumps(p))
            probs = check.Package(root, pkg_path).check().problems
            self.assertTrue(any("96000 to 99999" in pr for pr in probs), probs)

            # Malformed 3-element list must fail cleanly without TypeError
            registry["env_class"]["gpu"]["memory_total_mib"] = [96000, 97000, 99500]
            reg_raw = json.dumps(registry).encode()
            (root / NEW / "registry.json").write_bytes(reg_raw)
            row["registry_sha256"] = sha(reg_raw)
            manifest["ivc_registry"]["registry_sha256"] = "0x" + row["registry_sha256"]
            man_raw = json.dumps(manifest).encode()
            (root / NEW / "manifest.json").write_bytes(man_raw)
            row["manifest_sha256"] = sha(man_raw)
            pkg_path.write_text(json.dumps(p))
            probs = check.Package(root, pkg_path).check().problems
            self.assertTrue(any("unexpected VRAM bounds" in pr for pr in probs), probs)

    def test_text_openai_local_metadata(self):
        results = {r.path.stem: r.data for r in check.check(REPO)}
        expected_needs = {
            "qwen3.5-4b-fp8-text": (32, 60),
            "qwen3.8-27b-fp8-text": (64, 100),
            "huihui-qwen3.8-27b-abliterated-fp8-text": (64, 100),
        }
        for stem, (ram_gb, disk_gb) in expected_needs.items():
            pkg = results[stem]
            conn = pkg["engine"]["connection"]
            self.assertEqual(conn["protocol"], "openai-local")
            self.assertEqual(conn["link"], "plain_loopback")
            self.assertEqual(conn["credentials"], ["api_key"])
            self.assertIs(conn["node_data_listener"], False)
            self.assertEqual(conn["health"]["path"], "/health")
            self.assertEqual(pkg["privacy"]["telemetry_env"], {
                "DO_NOT_TRACK": "1",
                "HF_HUB_DISABLE_TELEMETRY": "1",
                "VLLM_NO_USAGE_STATS": "1",
            })
            self.assertIsNone(pkg["needs"]["driver_min"])
            self.assertEqual(pkg["needs"]["ram_gb"], ram_gb)
            self.assertEqual(pkg["needs"]["disk_gb"], disk_gb)
            self.assertEqual(pkg["needs"]["ram_disk_basis"], "planned")

    def test_command_line(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(check.main([]), 0)
            self.assertEqual(check.main([str(REPO / "packages/qwen3-tts-1.7b-speech.json")]), 0)
        self.assertIn("0 problem(s) in 6 package(s)", out.getvalue())
        self.assertIn("0 problem(s) in 1 package(s)", out.getvalue())
        self.assertIn("  unknown  self_test: No fixed inputs", out.getvalue())
        self.assertIn("  conflict  components[0].licence: the sources disagree", out.getvalue())
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(out):
            bad = pathlib.Path(folder) / "bad.json"
            bad.write_text("[]")
            self.assertEqual(check.main([str(bad)]), 1)
            self.assertEqual(check.main([str(bad / "missing.json")]), 1)
            real, check.ROOT = check.ROOT, pathlib.Path(folder)
            try:
                self.assertEqual(check.main([]), 1)
            finally:
                check.ROOT = real
        self.assertIn("No package found.", out.getvalue())
        self.assertIn("  PROBLEM  bad.json: must be an object", out.getvalue())

    def test_exit_code(self):
        for args, code in (([], 0), (["packages/README.md"], 1)):
            self.assertEqual(subprocess.run([sys.executable, "-B", "packages/check.py", *args], cwd=REPO, capture_output=True).returncode, code)

    def test_readme_names_every_field(self):
        text = (REPO / "packages/README.md").read_text()

        def names(kind):
            if isinstance(kind, dict):
                for key, field in kind.items():
                    yield key
                    yield from names(field.kind)
            elif isinstance(kind, check.Many):
                yield from names(kind.item)
        for name in names(check.PACKAGE):
            self.assertRegex(text, rf"`(self_test\.)?{name}`")


# First state in which each value must be known, and whether "none" is an answer. Everything not
# listed must always be there. Written out here so that a change of a rule has to be made twice.
D, T, O, NEVER = "draft", "testnet", "open", None
MAY_BE_NULL = {
    "lifecycle.retire_on": (O, True), "lifecycle.successor": (O, True), "lifecycle.on_replacement": (O, False),
    "components.0.licence.name": (O, False), "components.0.licence.text_url": (O, False), "components.0.licence.terms": (O, False), "components.0.licence.check": (O, False),
    "components.0.licence.check.evidence": (O, False), "components.0.licence.sources.0.says": (O, False), "components.0.licence.terms.revenue_limit_usd": (D, True), "components.0.licence.terms.use_restrictions": (D, True),
    "engine.publisher": (O, False), "engine.packages": (O, True), "engine.packages.1.env_class_ids": (T, True), "engine.packages.1.chain_model_ids": (T, True), "engine.packages.1.withdrawn": (D, True),
    "engine.on_withdrawal": (O, False), "engine.connection.link": (O, False), "engine.connection.credentials": (O, False),
    "engine.connection.node_data_listener": (O, False), "engine.connection.health": (O, False),
    "needs.driver_min": (O, False), "needs.ram_gb": (O, False), "needs.disk_gb": (O, False), "needs.ram_disk_basis": (O, False),
    "variants.0.profile_kind": (T, False), "variants.0.max_opening_bytes": (T, False), "variants.0.limits": (O, False),
    "support.0.card": (D, True), "support.0.profile_version": (T, False), "support.0.chain_model_id": (T, False), "support.0.manifest_url": (T, False),
    "support.0.manifest_sha256": (T, False), "support.0.registry_url": (T, True), "support.0.registry_sha256": (T, True), "support.0.registry_entry": (T, True),
    "support.0.env_class_id": (T, True), "support.0.min_price_bid": (T, False), "support.0.calibrated_evidence": (O, True), "support.0.cross_host_evidence": (O, True), "support.0.cpu_model": (O, True), "support.0.ask_first_reason": (D, True),
    "support.0.free_vram_mib": (O, False), "support.0.share_card": (NEVER, False), "support.0.vram_peak_mib": (O, False), "support.0.vram_peak_method": (O, False),
    "support.0.cold_start_s": (O, False), "support.0.longest_order_s": (O, False),
    "safety.required_components": (O, True), "safety.removal_is_detected": (O, True),
    "privacy.input_encrypted": (T, False), "privacy.logs_without_content": (O, False), "privacy.telemetry_off": (O, False), "privacy.evidence": (O, False), "self_test": (O, False),
}


# Objects whose keys are not fields of the format; evidence has tests of its own.
FREE_FORM = (("limits",), ("telemetry_env",), ("evidence",), ("calibrated_evidence",), ("cross_host_evidence",))


class Fields(Repo):
    def setUp(self):
        super().setUp()
        self.pin(self.p["support"][0], NEW, self.registry, self.manifest)

    def shape(self, state=O):
        """Only the walk over the fields; what the values say to each other is tested below."""
        p = check.Package(self.root, self.root / "packages/dream-3-video.json")
        p.state, p.data = state, self.p
        p.fields(self.p, check.PACKAGE, "")
        return p

    def paths(self):
        for path in list(objects(self.p)):
            for key in get(self.p, path):
                if path[-1:] not in FREE_FORM and not key.endswith("_none"):
                    yield path + (key,)

    def test_every_field_is_required(self):
        for path in list(self.paths()):
            before = copy.deepcopy(self.p)
            del get(self.p, path[:-1])[path[-1]]
            self.assertTrue(any(x.endswith(f"{path[-1]}: is missing") for x in self.shape().problems), path)
            self.p = before

    def test_when_a_value_may_be_unknown_or_none(self):
        order = [D, T, O]
        for path in list(self.paths()):
            name = ".".join(map(str, path)).replace("components.1.", "components.0.").replace("components.2.", "components.0.").replace("engine.licences.0.", "components.0.").replace("packages.0.", "packages.1.").replace("sources.1.", "sources.0.")
            known_from, none_ok = MAY_BE_NULL.get(name, (D, False))
            for state in (*order, "retired"):
                strict = T if state == "retired" else state
                for end in ("_unknown", "_none"):
                    before = copy.deepcopy(self.p)
                    holder = get(self.p, path[:-1])
                    holder.pop(path[-1] + "_none", None)
                    holder[path[-1]], holder[path[-1] + end] = None, "Because."
                    result = self.shape(state)
                    fine = none_ok if end == "_none" else known_from is NEVER or order.index(strict) < order.index(known_from)
                    self.assertEqual(not result.problems, fine, (path, state, end, result.problems))
                    self.assertEqual(len(result.unknowns), int(fine and end == "_unknown"), (path, state, end))
                    self.p = before

    def test_null_needs_exactly_one_reason(self):
        self.p["needs"]["ram_gb"] = None
        self.assertIn("needs.ram_gb: is null and needs a reason", self.shape(D).problems[0])
        self.p["needs"].update(ram_gb_unknown="x", ram_gb_none="y")
        self.assertIn("needs.ram_gb: is null and needs a reason", self.shape(D).problems[0])
        self.p["needs"].update(ram_gb=64)
        self.assertEqual(["gives a reason for a missing value" in x for x in self.shape(D).problems], [True, True])
        self.p["needs"].update(ram_gb=None, ram_gb_unknown=" ")
        self.p["needs"].pop("ram_gb_none")
        self.assertIn("needs.ram_gb_unknown: must be a non-empty text", self.shape(D).problems)

    def test_unknown_fields(self):
        for path in list(objects(self.p)):
            if path[-1:] in FREE_FORM:
                continue
            before = copy.deepcopy(self.p)
            get(self.p, path)["surprise"] = 1
            self.assertEqual([x.split(": ")[1] for x in self.shape().problems], ["is not a field of this format"], path)
            self.p = before
        self.p["needs"]["note"] = "A remark."
        self.assertEqual(self.shape().problems, [])
        self.p["needs"]["note"] = 3
        self.assertEqual(self.shape().problems, ["needs.note: must be a non-empty text"])

    def test_wrong_types(self):
        for path in list(self.paths()):
            if get(self.p, path) is None:
                continue
            for wrong in (1.5, {"a": {}}, [[]], "", True):
                now = get(self.p, path)
                if wrong is True and isinstance(now, bool):
                    continue
                if wrong == "" and path[-1] in ("path_prefix", "says"):
                    continue
                before = copy.deepcopy(self.p)
                put(self.p, path, wrong)
                self.assertTrue(self.shape().problems, (path, wrong))
                self.p = before
        for path, wrong in ((("needs", "ram_gb"), "64"), (("privacy", "telemetry_env"), []), (("variants", 0, "limits"), []), (("privacy", "telemetry_env"), {"A": 1}),
                            (("variants", 0, "limits"), {"a": -1}), (("privacy", "telemetry_off"), "yes")):
            before = copy.deepcopy(self.p)
            put(self.p, path, wrong)
            self.assertEqual(len(self.shape().problems), 1, path)
            self.p = before

    def test_malformed_values(self):
        c, e, s = ("components", 0), ("engine",), ("support", 0)
        for path, wrongs in {
            ("id",): ["Dream", "a b", "../x"], ("format",): [0], ("label",): [" x", "a\nb"],
            ("lifecycle", "state_date"): ["2030-1-2", "2030-02-30", "20300102", "soon"], ("lifecycle", "state"): ["ready"],
            ("lifecycle", "on_replacement", "old_nodes"): ["ignore"], ("lifecycle", "on_replacement", "notice_days"): [-1],
            (*c, "role"): ["unet"], (*c, "repo"): ["dream", "a/b/c"], (*c, "revision"): ["main", "d" * 39, "D" * 40], (*c, "path_prefix"): ["/x/", "x", "a b/"],
            (*c, "extra_files"): [[{"path": "a", "sha256": "0x12"}]],
            (*c, "licence", "status"): ["ok"], (*c, "licence", "text_url"): ["http://example.org", "https://"], (*c, "licence", "sources"): [[]],
            (*c, "licence", "terms", "revenue_limit_usd"): [0],
            (*e, "packages"): [[]], (*e, "packages", 0, "url"): ["file:///x", "http://example.org/x"], (*e, "packages", 0, "sha256"): ["A" * 64], (*e, "packages", 0, "env_class_ids"): [[], ["x"]], (*e, "packages", 0, "chain_model_ids"): [[], ["x"]], (*c, "licence", "sources", 0, "says"): ["a\nb"],
            (*e, "on_withdrawal"): ["ignore"], (*e, "connection", "link"): ["socket"], (*e, "connection", "credentials"): [["../key"]], (*e, "connection", "health", "path"): ["status"],
            (*e, "licences"): [[]], ("needs", "os"): ["windows"], ("needs", "arch"): ["riscv"], ("needs", "driver_min"): ["580", "v580.1"], ("needs", "ram_disk_basis"): ["guess"], ("needs", "disk_gb"): [0],
            ("variants",): [[]], ("variants", 0, "task_type"): ["video"], ("variants", 0, "output_media_type"): ["mp4"], ("variants", 0, "input_media_types"): [[]],
            ("cards", 0, "vram_mib"): [[96000], [0, 1]], ("support",): [[]], (*s, "chain_model_id"): ["0x" + "a" * 64], (*s, "profile_version"): [0], (*s, "onboarding"): ["closed"],
            (*s, "min_price_bid"): [0], ("safety", "required_components"): [[]], ("components",): [[]],
            ("self_test", "cases"): [[]], ("self_test", "cases", 0, "pass_if"): [[], [{"measure": "s", "op": "lt", "value": 1}], [{"measure": "s", "op": "le", "value": -1}]],
        }.items():
            for wrong in wrongs:
                before = copy.deepcopy(self.p)
                self.assertNotEqual(get(self.p, path), wrong)
                put(self.p, path, wrong)
                get(self.p, path[:-1]).pop(path[-1] + "_none", None)
                self.assertEqual(len(self.shape().problems), 1, (path, wrong, self.shape().problems))
                self.p = before

    def test_json_itself(self):
        good = json.dumps(self.p)
        for raw, expected in ((good.replace('"format": 1', '"format": 1, "format": 1'), "duplicate key 'format'"),
                              (good.replace('"ram_gb": 64', '"ram_gb": 64, "ram_gb": 64'), "duplicate key 'ram_gb'"),
                              (good.replace('"ram_gb": 64', '"ram_gb": NaN'), "NaN is not JSON"), (good + "}", "not valid JSON"), ("[]", "must be an object"), ("[" * 100000, "not valid JSON")):
            self.broken("dream-3-video.json: " + expected, raw=raw.encode())
        self.broken("not valid JSON", raw=good.encode("utf-16"))

    def test_a_malformed_package_is_checked_as_far_as_possible(self):
        self.p["components"][0]["licence"] = 7
        self.p["support"][0]["min_price_bid"] = 4999
        self.p["lifecycle"]["state"] = []
        found = self.run_check().problems
        for text in ("components[0].licence: must be an object", "components[0].licence: not checked further", "lifecycle.state: must be one of", "support[0].min_price_bid: is 4999"):
            self.assertTrue(any(text in x for x in found), (text, found))
        self.p = {"lifecycle": 3}
        self.assertIn("support: is missing", self.run_check(pin=False).problems)

    def test_numbers_start_at_one(self):
        for path in list(self.paths()):
            if type(get(self.p, path)) is int and path[-1] not in ("notice_days", "value"):
                before = copy.deepcopy(self.p)
                put(self.p, path, 0)
                self.assertEqual(len(self.shape().problems), 1, path)
                self.p = before

    def test_unknown_state(self):
        self.p["needs"].update(ram_gb=None, ram_gb_unknown="Not measured.")
        for state in ("ready", []):
            self.p["lifecycle"]["state"] = state
            self.broken("lifecycle.state: must be one of draft, testnet, open, retired", "needs.ram_gb: must be known")

    def test_a_fault_of_the_checker_is_not_hidden(self):
        with self.assertRaises(KeyError):
            check.Package(self.root, self.root).guarded(lambda: {}["x"])


class ReviewedCases(Repo):
    """Ways to reach the state open that a reviewer found, and what each gives now."""

    def test_refused(self):
        def drop_safety(p):
            p["components"] = [c for c in p["components"] if c["role"] != "safety"]
            missing(p["safety"], "required_components", "not needed")
            missing(p["safety"], "removal_is_detected")

        def rename_safety(p):
            p["components"][2]["role"] = "other"
            missing(p["safety"], "required_components", "not needed")
            missing(p["safety"], "removal_is_detected")

        def past(p):
            p["lifecycle"]["retire_on"] = "2001-01-01"
            del p["lifecycle"]["retire_on_none"]

        def without_page(p):
            for c in p["components"][:2]:
                c["licence"]["sources"] = [s for s in c["licence"]["sources"] if "huggingface" not in s["url"]]
        for change, expected in (
                (lambda p: p["variants"][0].update(limits={}), "limits.width: is missing"),
                (lambda p: p["variants"][0].update(limits={"width": 1280}), "limits.steps: is missing"),
                (lambda p: missing(p["safety"], "removal_is_detected", "not detected"), "safety.removal_is_detected: must be true"),
                (drop_safety, "needs a component with the role safety"), (rename_safety, "needs a component with the role safety"),
                (lambda p: put(p, ("engine", "licences", 0, "licence", "terms", "redistribution"), False), "redistribution: an open package needs it"),
                (past, "lifecycle.retire_on: must be later"), (without_page, "none is the page of dream-lab/Dream-3"),
                (lambda p: put(p, ("self_test", "cases", 0, "pass_if"), [{"measure": "seconds", "op": "ge", "value": 0}]), "is always true"),
                (lambda p: put(p, ("support", 0, "network"), "trueopen-mainnet-1"), "support[0].network: must be one of"),
                (lambda p: put(p, ("cards", 0, "vram_mib"), [1, 99999999]), "cards[0].vram_mib: must be"),
                (lambda p: put(p, ("components", 0, "licence", "check", "on"), "2999-01-01"), "is in the future"),
                (lambda p: put(p, ("engine", "packages", 0, "version"), "1.1"), "engine.packages.version: appears more than once"),
                (lambda p: put(p, ("engine", "packages", 1, "sha256"), p["engine"]["packages"][0]["sha256"]), "engine.packages.sha256: appears more than once"),
                (lambda p: p.update(note="works in /usr/share and /etc/ssl, fe80::1"), "looks like an address or path of a machine"),
                (lambda p: put(p, ("engine", "packages", 1, "url"), "http://x"), "must be an https address")):
            self.fresh()
            change(self.p)
            found = self.run_check().problems
            self.assertTrue(found and all(expected in x or "limits." in x for x in found), (expected, found))
            self.assertTrue(any(expected in x for x in found), (expected, found))

    def test_accepted_and_left_to_the_review(self):
        """The README says so: the checker cannot judge these."""
        self.p["engine"]["licences"][0]["covers"] = "a logo"
        self.clean()
        self.fresh()
        self.p["engine"]["packages"][1]["url"] = "https://example.org/latest"  # its content is fixed by the SHA-256
        self.clean()
        self.fresh()
        self.p["note"] = "port 18464, price 3 USD"
        self.clean()

    def test_an_empty_licence_on_the_chain_stays_visible(self):
        self.manifest["metadata"]["license_ref"] = ""
        for c in self.p["components"][:2]:
            c["licence"]["sources"][1]["says"] = ""
        result = self.run_check()
        self.clean(result)
        self.assertEqual(result.conflicts, [f"components[{i}].licence: the sources disagree: '', 'dream-1.0'" for i in (0, 1)])


class Rules(Repo):
    """Each rule broken once. Nothing but the expected problem may be reported."""

    def test_names(self):
        self.p["format"] = 2
        self.p["id"] = "dream-4"
        self.broken("format: must be 1", "id: is 'dream-4', but the file name says 'dream-3-video'")
        for group in ("components", "variants", "cards"):
            self.fresh()
            self.p[group].append(copy.deepcopy(self.p[group][0]))
            self.assertTrue(any(f"{group}.id: appears more than once" in x for x in self.run_check().problems), group)
        self.fresh()
        self.p["self_test"]["cases"] *= 2
        self.broken("self_test.cases.id: appears more than once: 'boat'")
        self.fresh()
        self.p["support"] = [self.p["support"][0], self.p["support"][0]]
        self.broken("support (card, variant, network, profile_version, cpu_model): appears more than once")

    def test_cards(self):
        self.p["cards"].append({"id": "spare", "gpu_name": "Spare", "vram_mib": [10, 11]})
        self.broken("cards[1]: is used by no support row")
        self.fresh()
        for wrong in ([96000, 97000, 99500], [90910, 100002]):
            self.p["cards"][0]["vram_mib"] = wrong
            self.broken("cards[0].vram_mib: must be [lowest, highest], within 10 percent")
        self.registry["env_class"]["hardware"]["total_vram_mib_range"] = [97000, 97000]
        self.p["cards"][0]["vram_mib"] = [97000, 97000]
        self.clean()
        self.fresh()
        self.p["cards"][0]["vram_mib"] = [99500, 96000]
        self.broken("cards[0].vram_mib: must be [lowest, highest]", "support[0].card: has [99500, 96000] MiB")

    def test_the_page_of_the_component(self):
        """A conflict cannot be removed by removing the source that disagrees."""
        source = self.p["components"][0]["licence"]["sources"][0]
        for url in ("https://huggingface.co/dream-lab/Dream-3", "https://huggingface.co/dream-lab/Dream-3/blob/main/README.md", f"https://huggingface.co/dream-lab/Dream/blob/{'d' * 40}/README.md",
                    f"https://example.org/dream-lab/Dream-3/blob/{'d' * 40}/README.md", f"https://huggingface.co/dream-lab/Dream-3/blob/{'f' * 40}/README.md", f"https://huggingface.co/dream-lab/Dream-3/blob/{'d' * 40}0"):
            source["url"] = url
            self.broken("components[0].licence.sources: none is the page of dream-lab/Dream-3 at the pinned revision")
        source["url"] = f"https://huggingface.co/dream-lab/Dream-3/tree/{'d' * 40}"
        self.clean()
        missing(source, "says", "Not readable.", "_unknown")
        self.broken("components[0].licence.sources[0].says: must be known in state open")
        self.p["lifecycle"]["state"] = "testnet"
        self.clean()

    def test_evidence(self):
        def places():
            row, privacy = self.p["support"][0], self.p["privacy"]
            return [("support[0].calibrated_evidence", row, "calibrated_evidence"), ("support[0].cross_host_evidence", row, "cross_host_evidence"), ("privacy.evidence", privacy, "evidence"),
                    ("components[0].licence.check.evidence", self.p["components"][0]["licence"]["check"], "evidence")]
        for i, (where, holder, key) in enumerate(places()):
            self.fresh()
            where, holder, key = places()[i]
            missing(holder, key, "Not linked.", "_unknown")
            self.broken(where + ": must be known in state open")
            self.p["lifecycle"]["state"] = "testnet"
            self.clean()
            self.p["lifecycle"]["state"] = "open"
            del holder[key + "_unknown"]
            for wrong in ("see the report", {}, {"url": "https://example.org/report"}, {"url": "https://example.org/" + "a" * 39}, {"url": "https://example.org/" + "a" * 41},
                          {"url": "http://example.org/" + "a" * 40}, {"url": 3}, {"path": "x"}, {**PINNED, "path": "x"}):
                holder[key] = wrong
                self.broken(where + ": must be a file of this repository (path, sha256) or an https address (url) pinned to a full commit")
            holder[key] = {"path": "packages/evidence/none.md", "sha256": h("report")}
            self.broken(where + ": no such file")
            holder[key] = {"path": "packages/evidence/dream.md", "sha256": h("other")}
            self.broken(where + ": sha256 of")
            holder[key] = {"path": 1, "sha256": "x"}
            self.assertIn(where + ".sha256: must be 64 lower-case hex digits", self.run_check().problems)
        for claim, key in (("calibrated", "calibrated_evidence"), ("cross_host_checked", "cross_host_evidence")):
            self.fresh()
            self.p["lifecycle"]["state"] = "testnet"
            row = self.p["support"][0]
            missing(row, key)
            self.broken(f"support[0].{key}: is _none exactly when {claim} is false")
            row.update(onboarding="ask_first", ask_first_reason="Ask.", **{claim: False})
            del row["ask_first_reason_none"]
            self.clean()
            del row[key + "_none"]
            row[key] = PINNED
            self.broken(f"support[0].{key}: is _none exactly when {claim} is false")

    def test_networks_and_their_folders(self):
        row = self.p["support"][0]
        row["network"] = "trueopen-localnet-1"
        self.broken("support[0].manifest_url: is not under models/devnet/ or models/registered/", "support[0].registry_url: is not under models/devnet/")
        self.pin(row, "models/devnet/dream/", self.registry, self.manifest)
        for c in self.p["components"][:2]:
            c["licence"]["sources"][1]["url"] = row["manifest_url"]
        self.clean(self.run_check(pin=False))
        row["network"] = "trueopen-testnet-2"
        self.broken("support[0].manifest_url: is not under models/trueopen-testnet-2/", "support[0].registry_url: is not under models/trueopen-testnet-2/", pin=False)
        self.pin(row, "models/trueopen-testnet-2/dream/", self.registry, self.manifest)
        for c in self.p["components"][:2]:
            c["licence"]["sources"][1]["url"] = row["manifest_url"]
        self.clean(self.run_check(pin=False))

    def test_dates(self):
        life = self.p["lifecycle"]
        del life["retire_on_none"]
        for day in ("2001-01-01", DAY):
            life["retire_on"] = day
            self.broken("lifecycle.retire_on: must be later than state_date in state open")
        life["retire_on"] = "2999-01-01"
        self.clean()
        for path in (("lifecycle", "state_date"), ("components", 0, "licence", "sources", 0, "read_on"), ("components", 0, "licence", "check", "on"), ("engine", "packages", 0, "published_on"),
                     ("engine", "packages", 0, "withdrawn", "on")):
            self.fresh()
            put(self.p, path, "2999-01-01")
            self.assertEqual([x.split(": ", 1)[1] for x in self.run_check().problems], ["is in the future: 2999-01-01"], path)

        self.fresh()
        tomorrow = datetime.date.today() + datetime.timedelta(days=1)
        self.p["lifecycle"]["state_date"] = tomorrow.isoformat()
        self.clean()
        self.p["lifecycle"]["state_date"] = (tomorrow + datetime.timedelta(days=2)).isoformat()
        self.broken("lifecycle.state_date: is in the future")

    def test_engine_packages_are_never_reused(self):
        for key in ("version", "sha256"):
            self.fresh()
            old, new = self.p["engine"]["packages"]
            new[key] = old[key]
            self.broken(f"engine.packages.{key}: appears more than once")

    def test_redistribution(self):
        self.assertFalse(self.p["components"][0]["licence"]["terms"]["redistribution"])
        self.clean()
        self.p["engine"]["licences"].append(copy_of(self.p["engine"]["licences"][0]))
        self.p["engine"]["licences"][1]["licence"]["terms"]["redistribution"] = False
        self.broken("engine.licences[1].licence.terms.redistribution: an open package needs it")
        self.p["lifecycle"]["state"] = "testnet"
        self.clean()

    def test_components(self):
        self.p["components"][2]["extra_files"] = []
        self.broken("components[2]: needs either registered_files or extra_files")
        self.fresh()
        self.p["components"][0]["extra_files"] = [{"path": "x", "sha256": h("x")}]
        self.broken("components[0]: needs either registered_files or extra_files")

    def test_licences(self):
        def lic(i=0):
            return self.p["components"][i]["licence"]
        lic()["name"] = "mit"
        self.broken("components[0].licence.name: 'mit' is said by none of the sources")
        for key in ("name", "text_url", "terms", "check"):
            self.fresh()
            lic()[key], lic()[key + "_unknown"] = None, "Not looked at."
            self.p["lifecycle"]["state"] = "testnet"
            self.broken(f"components[0].licence.{key}: a verified licence needs it")
        self.fresh()
        lic()["status"] = "unverified"
        self.broken("components[0].licence.status: an open package needs every licence verified", "components[0].licence.check: is there, but the status is unverified")
        self.fresh()
        lic(2).update(status="unverified", check=None, check_unknown="No.")
        self.p["lifecycle"]["state"] = "testnet"
        self.clean()
        self.fresh()
        lic(2)["terms"]["commercial_use"] = False
        self.broken("components[2].licence.terms.commercial_use: an open package needs it")
        self.fresh()
        self.p["engine"]["licences"][0]["licence"]["terms"]["commercial_use"] = False
        self.broken("engine.licences[0].licence.terms.commercial_use: an open package needs it")
        self.fresh()
        lic()["sources"].append({"url": "https://example.org", "says": "other", "read_on": DAY})
        self.assertEqual(self.run_check().conflicts, ["components[0].licence: the sources disagree: 'dream-1.0', 'other'"])

    def test_licence_source_from_the_registration(self):
        self.p["components"][1]["licence"]["sources"][1]["says"] = "mit"
        self.broken("says 'dream-1.0'")
        self.fresh()
        for c in self.p["components"][:2]:
            del c["licence"]["sources"][1]
        lacks = "its licence sources lack the license_ref of the manifest of support[0]"
        self.broken("component denoiser: " + lacks, "component text: " + lacks)
        self.fresh()
        del self.p["components"][1]["licence"]["sources"][1]
        self.broken("component text: " + lacks)
        self.fresh()
        self.manifest["metadata"]["license_ref"] = ""
        self.broken("is 'dream-1.0', but the manifest says ''")

    def test_safety(self):
        role = "safety.required_components: a package that makes images or video needs a component with the role safety"
        for required in (["text"], ["frame-check", "text"]):
            self.p["safety"]["required_components"] = required
            self.broken("safety.required_components: is")
        missing(self.p["safety"], "required_components")
        self.broken("safety.required_components: is []")
        self.fresh()
        self.p["components"][2]["role"] = "other"
        self.broken("safety.required_components: is ['frame-check']", role)
        for medium in ("image/png", "video/webm"):
            self.p["variants"][0]["output_media_type"] = medium
            for state in ("draft", "testnet", "open"):
                self.p["lifecycle"]["state"] = state
                missing(self.p["safety"], "required_components")
                missing(self.p["safety"], "removal_is_detected")
                self.broken(role)
        self.p["lifecycle"]["state"] = "testnet"
        missing(self.p["safety"], "required_components", end="_unknown")
        self.clean()
        self.p["lifecycle"]["state"] = "open"
        missing(self.p["safety"], "required_components", "Decided for speech.")
        for medium in ("audio/wav", "application/mp4", "application/octet-stream"):
            self.p["variants"][0]["output_media_type"] = medium
            self.broken(role)
        self.manifest["profile_spec"]["task_types"] = ["IMAGE_GENERATION"]
        self.p["variants"][0]["task_type"] = "IMAGE_GENERATION"
        self.broken(role)
        self.manifest["profile_spec"]["task_types"] = ["SPEECH_GENERATION"]
        self.p["variants"][0].update(task_type="SPEECH_GENERATION", output_media_type="audio/wav")
        self.clean()
        self.p["variants"][0]["output_media_type"] = "video/mp4"
        self.broken(role)

    def test_removal_of_safety_components(self):
        text = "safety.removal_is_detected: must be true where safety components are required"
        missing(self.p["safety"], "removal_is_detected")
        for state in ("testnet", "open"):
            self.p["lifecycle"]["state"] = state
            self.broken(text)
        del self.p["safety"]["removal_is_detected_none"]
        self.p["safety"]["removal_is_detected"] = False
        self.broken(text)
        self.p["lifecycle"]["state"] = "testnet"
        self.clean()
        missing(self.p["safety"], "removal_is_detected", "Not published yet.", "_unknown")
        self.clean()

    def test_self_test(self):
        case = self.p["self_test"]["cases"][0]
        case["variant"] = "dream-9"
        self.broken("self_test.cases[0].variant: no such variant: dream-9", "self_test: no case for variant dream-3-720p")
        case["variant"] = "dream-3-720p"
        case["pass_if"].append({"measure": "seconds", "op": "ge", "value": 0})
        self.broken("self_test.cases[0].pass_if[1]: is always true")
        for op, value in (("eq", 0), ("ge", 1)):
            case["pass_if"][1].update(op=op, value=value)
            self.clean()
        case["inputs"][0]["sha256"] = h("noise")
        self.broken("self_test.cases[0].inputs[0]: sha256 of packages/selftest/sound.wav is")
        case["inputs"] = []
        for path, what in (("../secret", "leaves the repository"), ("/hostname", "leaves the repository"), ("packages/../../secret", "leaves the repository"), ("packages//x", "leaves the repository"),
                           ("packages/./selftest/boat.json", "leaves the repository"), ("packages\\x", "leaves the repository"), ("packages/\0", "leaves the repository"),
                           ("packages/link", "leaves the repository"), ("packages/none.json", "no such file"), ("packages/selftest", "no such file")):
            secret = self.root.parent / "secret"
            secret.write_text("boat")
            if not (self.root / "packages/link").is_symlink():
                (self.root / "packages/link").symlink_to(secret)
            case["request"]["path"] = path
            self.broken("self_test.cases[0].request: " + what)

    def test_record_addresses(self):
        row = self.p["support"][0]
        self.run_check()
        elsewhere = "support[0].manifest_url: is not under models/testnet/"
        for url, *what in ((check.RAW + "%2e%2e/secret", "leaves the repository", elsewhere), (check.RAW + NEW + "../../../../secret", "leaves the repository"),
                           (check.RAW, "leaves the repository", elsewhere), ("https://example.org/manifest.json", "must start with", elsewhere), (check.RAW + NEW + "gone.json", "no such file")):
            row["manifest_url"] = url
            self.broken("support[0].manifest_url: " + what[0], *what[1:], pin=False)
        self.fresh()
        self.run_check()
        self.p["support"][0]["registry_url"] = check.RAW + "../registry.json"
        self.broken("support[0].registry_url: leaves the repository", "support[0].registry_url: is 'http", "support[0].registry_url: is not under models/testnet/", pin=False)

    def test_record_hashes(self):
        for what in ("manifest", "registry"):
            self.fresh()
            self.run_check()
            self.p["support"][0][what + "_sha256"] = h("other")
            extra = ["support[0].registry_sha256: is"] if what == "registry" else []
            self.broken(f"support[0].{what}_url: sha256 of", *extra, pin=False)

    def test_records_that_are_not_what_they_should_be(self):
        row = self.p["support"][0]
        self.run_check()
        row["manifest_sha256"] = self.write(NEW + "manifest.json", b'{"a": 1, "a": 2}')
        self.broken("support[0].manifest_url: duplicate key 'a'", pin=False)
        row["manifest_sha256"] = self.write(NEW + "manifest.json", b"{}")
        self.broken("support[0].manifest_url: the manifest is not laid out as expected", pin=False)
        self.fresh()
        self.run_check()
        self.p["support"][0]["registry_sha256"] = self.write(NEW + "registry.json", b"{}")
        self.broken("support[0].registry_url: the registry is not laid out as expected", "support[0].registry_sha256: is", pin=False)

    def test_repeated_values_against_the_registration(self):
        row = self.p["support"][0]
        for key, wrong, expected in (
                ("chain_model_id", h("x"), ["manifest says"]), ("profile_version", 2, ["manifest says 1"]), ("min_price_bid", 4999, ["manifest says 5000"]),
                ("env_class_id", h("x"), ["registry says", "manifest says", "support[0].env_class_id: no engine package"]),
                ("cpu_model", "Some CPU", ["registry says None"])):
            good = row[key]
            row[key] = wrong
            reason = row.pop(key + "_none", None)
            found = self.run_check().problems
            self.assertEqual(len(found), len(expected), found)
            for text in expected:
                self.assertTrue(any(f"support[0].{key}: " in x and text in x for x in found), (key, text, found))
            row[key] = good
            if reason:
                row[key + "_none"] = reason
        row["registry_entry"] = "dream-1080p"
        self.broken("support[0].registry_entry: the registry has no entry dream-1080p", "support[0].registry_entry: is 'dream-1080p', but the manifest says 'dream-720p'")

    def test_registration_changed_under_the_package(self):
        """The same comparisons from the other side: the package stays, the record differs."""
        env = ("env_class",)
        entry = ("models", "dream-720p")
        for which, path, new, expected in (
                ("registry", ("format",), "ivc-registry-2", ["support[0].registry_url: is 'ivc-registry-2'"]),
                ("registry", (*env, "gpu_name"), "Other", ["support[0].card: is"]),
                ("registry", (*env, "hardware", "gpu_name"), "Other", ["support[0].card: is"]),
                ("registry", (*env, "gpu"), {"name": "Other"}, ["support[0].card: is"]),
                ("registry", (*env, "hardware", "cpu_model"), "Some CPU", ["support[0].cpu_model: is None, but the registry says 'Some CPU'"]),
                ("registry", (*env, "hardware", "total_vram_mib_range"), [95999, 99000], ["support[0].card: has"]),
                ("registry", (*env, "hardware", "total_vram_mib_range"), [96000, 99501], ["support[0].card: has"]),
                ("registry", ("model_ids", "dream-720p"), h("x"), ["support[0].registry_entry: is '0x"]),
                ("registry", (*entry, "source", "revision"), "f" * 40, ["registry of support[0] says ['fff"]),
                ("registry", (*entry, "source", "repo"), "dream-lab/Other", ["components: none comes from dream-lab/Other, which the registry of support[0] names"]),
                ("registry", (*entry, "weights", "unet", "sha256"), h("x"), ["registered file unet/dream.safetensors of support[0], in the registry: is"]),
                ("registry", (*entry, "weights", "unet", "bytes"), 901, ["registered file unet/dream.safetensors of support[0], in the registry: is"]),
                ("registry", (*entry, "specs", 1, "width"), 1920, ["limits.width: is 1280, but the registration of support[0] (largest value) says 1920"]),
                ("manifest", ("source", "revision"), "f" * 40, ["manifest of support[0] says ['fff"]),
                ("manifest", ("source", "repo_id"), "dream-lab/Other", ["none comes from dream-lab/Other, which the manifest of support[0] names"]),
                ("manifest", ("profile_spec", "require_encrypted"), True, ["privacy.input_encrypted: is False"]),
                ("manifest", ("profile_spec", "task_types"), ["CHAT"], ["variant dream-3-720p: task_type"]),
                ("manifest", ("ivc_registry", "entry"), "x", ["support[0].registry_entry: is 'dream-720p', but the manifest says 'x'"])):
            self.fresh()
            put({"registry": self.registry, "manifest": self.manifest}[which], path, new)
            with self.subTest(which=which, path=path):
                self.broken(*expected)
        self.fresh()
        self.run_check()
        self.manifest["ivc_registry"]["registry_uri"] = check.RAW + "models/x.json"
        self.p["support"][0]["manifest_sha256"] = self.write(NEW + "manifest.json", json.dumps(self.manifest).encode())
        self.broken("support[0].registry_url: is", pin=False)
        self.fresh()
        self.run_check()
        del self.manifest["ivc_registry"]
        self.p["support"][0]["manifest_sha256"] = self.write(NEW + "manifest.json", json.dumps(self.manifest).encode())
        self.assertTrue(any("support[0].registry_url: is" in x and "manifest says None" in x for x in self.run_check(pin=False).problems))

    def test_registry_layouts(self):
        """The image registry lists files as path -> [size, hash]; the others name the card under gpu."""
        entry = self.registry["models"]["dream-720p"]
        entry["files"] = {w["file"]: [w["bytes"], w["sha256"]] for w in entry.pop("weights").values()}
        entry.update(entry.pop("source"))
        self.registry["env_class"] = {"gpu": {"name": CARD, "memory_total_mib": 97887}}
        self.clean()
        self.registry["env_class"] = {"gpu": {"name": CARD, "total_memory_mib": 97249}}
        self.clean()
        self.registry["env_class"] = {"gpu": {"name": CARD, "total_memory_mib": 48000}}
        self.broken("support[0].card: has [96000, 99500] MiB, but the registry says 48000 to 48000")

    def test_unregistered_files_of_the_same_repository_have_their_own_revision(self):
        c = self.p["components"][2]
        c["repo"] = "dream-lab/Dream-3"
        c["licence"]["sources"][0]["url"] = f"https://huggingface.co/dream-lab/Dream-3/tree/{'e' * 40}"
        self.clean()

    def test_variants(self):
        v = self.p["variants"][0]
        v["max_opening_bytes"] = 2000
        self.broken("variant dream-3-720p: max_opening_bytes: is 2000, but the manifest of support[0] says 3000")
        v["max_opening_bytes"] = 3000
        v["limits"].update(steps=8, colour=3)
        self.broken("limits.steps: is 8, but the registration of support[0] (largest value) says 30", "limits.colour: is 3, but the registration of support[0] (largest value) says None")
        self.fresh()
        self.registry["models"]["dream-720p"]["specs"][0].update(loras=0, references=1, tiled=True, frames=None)
        self.broken("limits.loras: is missing; the registration of support[0] says 0", "limits.references: is missing; the registration of support[0] says 1")
        self.p["variants"][0]["limits"].update(loras=0, references=1)
        self.clean()
        self.fresh()
        self.p["support"][0]["variant"] = "dream-9"
        self.broken("support[0].variant: no such variant: dream-9")

    def test_registered_files(self):
        c = self.p["components"]
        c[1]["registered_files"].append("vae/*")
        self.broken("component text: vae/* matches no file registered for support[0]")
        c[1]["registered_files"] = ["*"]
        self.broken("registered file unet/dream.safetensors of support[0]: belongs to denoiser and text")
        c[1]["registered_files"] = ["unet/*"]
        self.broken("registered file text/encoder.safetensors of support[0]: belongs to no component", "belongs to denoiser and text")
        self.fresh()
        self.p["components"][2]["extra_files"][0]["sha256"] = h("unet")
        self.broken("components[2].extra_files: model.onnx is registered for support[0]")
        self.fresh()
        for c in self.p["components"][:2]:
            c["revision"] = "f" * 40
        self.p["components"][2].update(repo="dream-lab/Dream-3")
        self.broken("registry of support[0] says", "manifest of support[0] says", *[f"components[{i}].licence.sources: none is the page of dream-lab/Dream-3 at the pinned" for i in range(3)])

    def test_rows(self):
        def row():
            return self.p["support"][0]
        row()["card"] = "rtx-9090"
        self.broken("support[0].card: no such card: rtx-9090", "cards[0]: is used by no support row", "support[0].card: is None")
        for key in ("calibrated", "cross_host_checked"):
            self.fresh()
            row()[key] = False
            missing(row(), "calibrated_evidence" if key == "calibrated" else "cross_host_evidence")
            self.broken("support[0].onboarding: open needs the row calibrated and cross_host_checked", *(["support[0].calibrated: an open package"] if key == "calibrated" else []))
        self.fresh()
        row()["onboarding"] = "ask_first"
        self.p["lifecycle"]["state"] = "testnet"
        self.broken("support[0].ask_first_reason: is given for ask_first rows, and only for them")
        self.fresh()
        row()["ask_first_reason"] = "Ask."
        del row()["ask_first_reason_none"]
        self.broken("support[0].ask_first_reason: is given for ask_first rows, and only for them")
        for state in ("testnet", "open"):
            self.fresh()
            self.p["lifecycle"]["state"] = state
            row()["registered"] = False
            self.broken(f"support[0].registered: must be true in state {state}")
        self.fresh()
        row()["free_vram_mib"] = 51999
        self.broken("support[0].free_vram_mib: 51999 is less than the measured peak of 52000")
        for edge in (52000, 99500):
            row()["free_vram_mib"] = edge
            self.clean()
        row()["free_vram_mib"] = 99501
        self.broken("support[0].free_vram_mib: is more than the card has")
        row().update(free_vram_mib=None, free_vram_mib_unknown="?", vram_peak_mib=99501)
        self.p["lifecycle"]["state"] = "testnet"
        self.broken("support[0].free_vram_mib: is more than the card has")
        self.fresh()
        row().update(registry_entry=None, registry_entry_none="No registry.")
        self.assertTrue(any("registry_entry and env_class_id go together" in x for x in self.run_check().problems))

    def test_open(self):
        self.p["support"][0].update(onboarding="ask_first", ask_first_reason="Ask.")
        del self.p["support"][0]["ask_first_reason_none"]
        self.broken("support: an open package needs a row with onboarding open")
        self.fresh()
        self.p["support"][0].update(onboarding="ask_first", ask_first_reason="Ask.", calibrated=False)
        missing(self.p["support"][0], "calibrated_evidence")
        del self.p["support"][0]["ask_first_reason_none"]
        self.broken("support: an open package needs a row with onboarding open", "support[0].calibrated: an open package needs every row calibrated")
        for key in ("logs_without_content", "telemetry_off"):
            self.fresh()
            self.p["privacy"][key] = False
            self.broken(f"privacy.{key}: must be true in an open package")
            self.p["lifecycle"]["state"] = "testnet"
            self.clean()

    def test_open_needs_a_published_engine_package(self):
        self.p["engine"].update(packages=None, packages_none="No engine package is published.")
        self.broken("engine.packages: an open package needs a published engine package", "support[0].env_class_id: no engine package in use names it")
        self.p["lifecycle"]["state"] = "testnet"
        self.clean()
        self.fresh()
        last = self.p["engine"]["packages"][1]
        last["withdrawn"] = {"on": DAY, "reason": "Wrong results."}
        del last["withdrawn_none"]
        self.broken("support[0].env_class_id: no engine package in use names it")
        self.fresh()
        self.p["engine"]["packages"][1]["env_class_ids"] = [h("another build")]
        self.broken("support[0].env_class_id: no engine package in use names it")
        self.p["engine"]["packages"][1].update(env_class_ids=None, env_class_ids_none="Forgotten.")
        self.broken("support[0].env_class_id: no engine package in use names it")

    def test_retired(self):
        self.p["lifecycle"]["state"] = "retired"
        self.broken("lifecycle.retire_on: a retired package needs the date")
        del self.p["lifecycle"]["retire_on_none"]
        self.p["lifecycle"]["retire_on"] = DAY
        self.clean()

    def test_language_and_machines(self):
        self.p["needs"]["note"] = "\u9700\u8981"
        self.broken("needs.note: this repository is English only")
        for text in ("see /home/me/x", "/usr/share/x", "/etc/ssl", "at fe80::1", "2001:db8:1::", "/root/x", "at 10.1.2.3", "http://localhost:80", "node.example.internal"):
            self.p["needs"]["note"] = text
            self.broken("needs.note: looks like an address or path of a machine")
        del self.p["needs"]["note"]
        self.p["components"][2]["licence"]["terms"]["forbidden_regions"] = ["\u706b\u661f"]
        self.broken("components[2].licence.terms.forbidden_regions[0]: this repository is English only")
        self.fresh()
        self.p["needs"]["note"] = "https://example.org/data/x and driver 570.26, 12:30"
        self.clean()
        self.p["privacy"]["telemetry_env"] = {"/home/me/x": "1"}
        self.broken("privacy.telemetry_env: looks like an address or path of a machine")

    def test_between_packages(self):
        self.pin(self.p["support"][0], NEW, self.registry, self.manifest)

        def other(change):
            p = copy.deepcopy(self.p)
            p["id"] = "another"
            p["variants"][0]["id"] = p["support"][0]["variant"] = p["self_test"]["cases"][0]["variant"] = "another-720p"
            change(p)
            self.write("packages/another.json", json.dumps(p).encode())

        def draft(p):
            p["lifecycle"]["state"] = "draft"
            for key in ("chain_model_id", "manifest_url", "manifest_sha256"):
                missing(p["support"][0], key, end="_unknown")
        other(draft)
        self.clean()
        registered = copy.deepcopy(self.p)
        draft(self.p)
        self.clean(self.run_check(pin=False))
        self.p = registered
        other(lambda p: None)
        self.broken("support[0].chain_model_id: the same chain profile is also in another.json")

        def card(p):
            draft(p)
            p["cards"][0]["vram_mib"] = [95000, 99500]
        other(card)
        self.broken("card rtx-pro-6000-server: is described differently in another package")

        def name(p):
            draft(p)
            p["variants"][0]["id"] = "dream-3-720p"
        other(name)
        self.broken("variant dream-3-720p: is also in another.json")
        other(draft)
        del self.p["lifecycle"]["successor_none"]
        for successor in ("nothing", "dream-3-video"):
            self.p["lifecycle"]["successor"] = successor
            self.broken(f"lifecycle.successor: no other package {successor}")
        self.p["lifecycle"]["successor"] = "another"
        self.clean()


if __name__ == "__main__":
    unittest.main()
