#!/usr/bin/env python3
"""Checks the model packages in this directory. Standard library only, no network.

    python3 packages/check.py [packages/<id>.json ...]

Prints every problem, unknown value and licence conflict it finds. The exit code
is 1 if there is a problem; unknown values that the package's state allows and
recorded licence conflicts are listed but are not problems.
"""
from __future__ import annotations

import datetime
import fnmatch
import hashlib
import json
import pathlib
import re
import sys
from typing import Any, Dict, Iterator, List, NamedTuple, Optional, Tuple
from urllib.parse import unquote

FORMAT = 1
ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = "https://raw.githubusercontent.com/TrueOpen/public-model-registry/main/"

# ---------------------------------------------------------------- the fields


class Text(NamedTuple):
    pattern: str = r"\S(.*\S)?"
    what: str = "a non-empty text"


class Choice(NamedTuple):
    values: Tuple[str, ...]


class Many(NamedTuple):
    item: Any
    least: int = 1


class Mapping(NamedTuple):
    item: Any


class Number(NamedTuple):
    least: int = 1


class Field(NamedTuple):
    kind: Any
    known_from: Optional[str] = "draft"  # the first state in which "unknown" is refused; None: never refused
    none_ok: bool = False                # may be null because there is no such thing


BOOL, DATE, PAST, EVIDENCE = object(), object(), object(), object()  # PAST: a date that is not in the future
SLUG = Text(r"[a-z0-9]+([._-][a-z0-9]+)*", "a lower-case name")
SHA = Text(r"[0-9a-f]{64}", "64 lower-case hex digits")
COMMIT = Text(r"[0-9a-f]{40}", "a full 40-digit commit")
URL = Text(r"https://[^\s/]+(/\S*)?", "an https address")
VERSION = Text(r"\d+(\.\d+)+", "a version such as 570.26")
MEDIA = Text(r"[a-z]+/[a-z0-9.+-]+", "a media type")
TEXT = Text()

PINNED_URL = re.compile(r"https://\S+/[0-9a-f]{40}(/\S*)?")
PINNED = {"path": Field(TEXT), "sha256": Field(SHA)}
LICENCE = {
    "name": Field(TEXT, "open"),
    "text_url": Field(URL, "open"),
    "status": Field(Choice(("unverified", "verified"))),
    "sources": Field(Many({"url": Field(URL), "says": Field(Text(r".*", "a text"), "open"), "read_on": Field(PAST)})),
    "terms": Field({
        "commercial_use": Field(BOOL),
        "revenue_limit_usd": Field(Number(), "draft", True),
        "forbidden_regions": Field(Many(TEXT, 0)),
        "redistribution": Field(BOOL),
        "attribution": Field(BOOL),
        "use_restrictions": Field(TEXT, "draft", True),
        "pass_on_restrictions": Field(BOOL),
    }, "open"),
    "check": Field({"by": Field(TEXT), "on": Field(PAST), "conclusion": Field(TEXT), "evidence": Field(EVIDENCE, "open")}, "open"),
}
PACKAGE = {
    "format": Field(Number()),
    "id": Field(SLUG),
    "label": Field(TEXT),
    "lifecycle": Field({
        "state": Field(Choice(("draft", "testnet", "open", "retired"))),
        "state_date": Field(PAST),
        "retire_on": Field(DATE, "open", True),
        "successor": Field(SLUG, "open", True),
        "on_replacement": Field({
            "old_nodes": Field(Choice(("keep_serving", "finish_then_stop", "must_upgrade"))),
            "notice_days": Field(Number(0)),
        }, "open"),
    }),
    "components": Field(Many({
        "id": Field(SLUG),
        "role": Field(Choice(("model", "text_encoder", "vae", "lora", "config", "safety", "other"))),
        "repo": Field(Text(r"[\w.-]+/[\w.-]+", "owner/name")),
        "revision": Field(COMMIT),
        "path_prefix": Field(Text(r"([\w.-]+/)*", "a folder ending in /, or empty")),
        "registered_files": Field(Many(TEXT, 0)),
        "extra_files": Field(Many(PINNED, 0)),
        "licence": Field(LICENCE),
    })),
    "engine": Field({
        "name": Field(SLUG),
        "publisher": Field(TEXT, "open"),
        "packages": Field(Many({
            "version": Field(TEXT),
            "url": Field(URL),
            "sha256": Field(SHA),
            "published_on": Field(PAST),
            "env_class_ids": Field(Many(SHA), "testnet", True),
            "chain_model_ids": Field(Many(SHA), "testnet", True),
            "withdrawn": Field({"on": Field(PAST), "reason": Field(TEXT)}, "draft", True),
        }), "open", True),
        "on_withdrawal": Field(Choice(("finish_then_stop", "stop_now")), "open"),
        "connection": Field({
            "protocol": Field(SLUG),
            "link": Field(Choice(("plain_loopback", "mutual_tls_tunnel")), "open"),
            "credentials": Field(Many(SLUG, 0), "open"),
            "node_data_listener": Field(BOOL, "open"),
            "health": Field({"path": Field(Text(r"/\S*", "a path starting with /")), "passes": Field(TEXT)}, "open"),
        }),
        "licences": Field(Many({"covers": Field(TEXT), "licence": Field(LICENCE)})),
    }),
    "needs": Field({
        "os": Field(Choice(("linux",))),
        "arch": Field(Choice(("x86_64", "aarch64"))),
        "driver_min": Field(VERSION, "open"),
        "ram_gb": Field(Number(), "open"),
        "disk_gb": Field(Number(), "open"),
        "ram_disk_basis": Field(Choice(("planned", "measured")), "open"),
    }),
    "variants": Field(Many({
        "id": Field(SLUG),
        "label": Field(TEXT),
        "profile_kind": Field(SLUG, "testnet"),
        "task_type": Field(Text(r"[A-Z]+(_[A-Z]+)*", "a task type")),
        "input_media_types": Field(Many(MEDIA)),
        "output_media_type": Field(MEDIA),
        "max_opening_bytes": Field(Number(), "testnet"),
        "limits": Field(Mapping(Number(0)), "open"),
    })),
    "cards": Field(Many({
        "id": Field(SLUG),
        "gpu_name": Field(TEXT),
        "vram_mib": Field(Many(Number(), 2)),
    }, 0)),
    "support": Field(Many({
        "card": Field(SLUG, "draft", True),
        "variant": Field(SLUG),
        "network": Field(SLUG),
        "profile_version": Field(Number(), "testnet"),
        "chain_model_id": Field(SHA, "testnet"),
        "manifest_url": Field(URL, "testnet"),
        "manifest_sha256": Field(SHA, "testnet"),
        "registry_url": Field(URL, "testnet", True),
        "registry_sha256": Field(SHA, "testnet", True),
        "registry_entry": Field(TEXT, "testnet", True),
        "env_class_id": Field(SHA, "testnet", True),
        "min_price_bid": Field(Number(), "testnet"),
        "cpu_model": Field(TEXT, "open", True),
        "registered": Field(BOOL),
        "calibrated": Field(BOOL),
        "calibrated_evidence": Field(EVIDENCE, "open", True),
        "cross_host_checked": Field(BOOL),
        "cross_host_evidence": Field(EVIDENCE, "open", True),
        "onboarding": Field(Choice(("open", "ask_first"))),
        "ask_first_reason": Field(TEXT, "draft", True),
        "free_vram_mib": Field(Number(), "open"),
        "share_card": Field(BOOL, None),
        "vram_peak_mib": Field(Number(), "open"),
        "vram_peak_method": Field(TEXT, "open"),
        "cold_start_s": Field(Number(), "open"),
        "longest_order_s": Field(Number(), "open"),
    })),
    "safety": Field({
        "required_components": Field(Many(SLUG), "open", True),
        "removal_is_detected": Field(BOOL, "open", True),
    }),
    "privacy": Field({
        "input_encrypted": Field(BOOL, "testnet"),
        "logs_without_content": Field(BOOL, "open"),
        "telemetry_off": Field(BOOL, "open"),
        "telemetry_env": Field(Mapping(TEXT)),
        "evidence": Field(EVIDENCE, "open"),
    }),
    "self_test": Field({
        "cases": Field(Many({
            "id": Field(SLUG),
            "variant": Field(SLUG),
            "request": Field(PINNED),
            "inputs": Field(Many(PINNED, 0)),
            "pass_if": Field(Many({"measure": Field(SLUG), "op": Field(Choice(("eq", "le", "ge"))), "value": Field(Number(0))})),
        })),
    }, "open"),
}

# Where the files of a chain lie in this repository.
NETWORKS = {
    "trueopen-testnet-1": ("models/testnet/",),
    "trueopen-testnet-2": ("models/trueopen-testnet-2/",),
    "trueopen-localnet-1": ("models/devnet/", "models/registered/"),
}

# How strict a state is. A retired package may keep the gaps a testnet one may have.
STRICT = {"draft": 0, "testnet": 1, "retired": 1, "open": 2}
CJK = re.compile("[\u2e80-\u9fff\uac00-\ud7af\uf900-\ufaff\uff00-\uffef]")
MACHINE = re.compile(r"(?<![\w.])/(home|root|data|srv|opt|mnt|tmp|var|usr|etc)/|\b[0-9a-f]{1,4}(:[0-9a-f]{1,4})*::|\b\d{1,3}(\.\d{1,3}){3}\b|\blocalhost\b|\.internal\b")


class Wrong(ValueError):
    """A file that cannot be read as it should."""


def read_json(raw: bytes) -> Any:
    def once(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
        seen: Dict[str, Any] = {}
        for key, value in pairs:
            if key in seen:
                raise Wrong(f"duplicate key {key!r}")
            seen[key] = value
        return seen

    def constant(name: str) -> None:
        raise Wrong(f"{name} is not JSON")

    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=once, parse_constant=constant)
    except Wrong:
        raise
    except (ValueError, RecursionError) as err:
        raise Wrong(f"not valid JSON: {err}") from None


def strings(value: Any, path: str = "") -> Iterator[Tuple[str, str]]:
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield path, key
            yield from strings(item, f"{path}.{key}" if path else key)
    elif isinstance(value, list):
        for i, item in enumerate(value):
            yield from strings(item, f"{path}[{i}]")


class Package:
    def __init__(self, root: pathlib.Path, path: pathlib.Path):
        self.root, self.path = root.resolve(), path
        self.problems: List[str] = []
        self.unknowns: List[str] = []
        self.conflicts: List[str] = []
        self.shape_ok = True
        self.data: Any = None
        self.state = "open"

    def problem(self, where: str, what: str) -> None:
        self.problems.append(f"{where}: {what}")

    # ------------------------------------------------------------ the shape

    def shape(self, where: str, what: str) -> None:
        self.shape_ok = False
        self.problem(where, what)

    def value(self, value: Any, kind: Any, where: str) -> None:
        if isinstance(kind, dict):
            if isinstance(value, dict):
                self.fields(value, kind, where)
            else:
                self.shape(where, "must be an object")
        elif isinstance(kind, Many):
            if not isinstance(value, list):
                self.shape(where, "must be a list")
                return
            if len(value) < kind.least:
                self.shape(where, f"needs at least {kind.least} item(s)")
            for i, item in enumerate(value):
                self.value(item, kind.item, f"{where}[{i}]")
        elif isinstance(kind, Mapping):
            if not isinstance(value, dict):
                self.shape(where, "must be an object")
                return
            for key, item in value.items():
                self.value(item, kind.item, f"{where}.{key}")
        elif isinstance(kind, Choice):
            if not isinstance(value, str) or value not in kind.values:
                self.shape(where, f"must be one of {', '.join(kind.values)}")
        elif isinstance(kind, Number):
            if type(value) is not int or value < kind.least:
                self.shape(where, f"must be a whole number of at least {kind.least}")
        elif kind is BOOL:
            if type(value) is not bool:
                self.shape(where, "must be true or false")
        elif kind is DATE or kind is PAST:
            try:
                if not isinstance(value, str) or datetime.date.fromisoformat(value).isoformat() != value:
                    raise ValueError
            except ValueError:
                self.shape(where, "must be a date, YYYY-MM-DD")
                return
            # One day of slack: it may already be tomorrow where the file was written.
            if kind is PAST and value > (datetime.date.today() + datetime.timedelta(days=1)).isoformat():
                self.problem(where, f"is in the future: {value}")
        elif kind is EVIDENCE:
            if isinstance(value, dict) and set(value) == {"path", "sha256"}:
                self.fields(value, PINNED, where)
                self.guarded(self.local, where, value["path"], value["sha256"])
            elif not isinstance(value, dict) or set(value) != {"url"} or not isinstance(value["url"], str) or not PINNED_URL.fullmatch(value["url"]):
                self.shape(where, "must be a file of this repository (path, sha256) or an https address (url) pinned to a full commit")
        elif not isinstance(value, str) or not re.fullmatch(kind.pattern, value):
            self.shape(where, f"must be {kind.what}")

    def fields(self, value: Dict[str, Any], fields: Dict[str, Field], where: str) -> None:
        def at(key: str) -> str:
            return f"{where}.{key}" if where else key

        reasons = {key + end: key for key in fields for end in ("_unknown", "_none")}
        for key in value:
            if key == "note":
                self.value(value[key], TEXT, at(key))
            elif key in reasons:
                self.value(value[key], TEXT, at(key))
                if value.get(reasons[key]) is not None:
                    self.problem(at(key), "gives a reason for a missing value, but the value is there")
            elif key not in fields:
                self.shape(at(key), "is not a field of this format")
        for key, field in fields.items():
            if key not in value:
                self.shape(at(key), "is missing")
            elif value[key] is not None:
                self.value(value[key], field.kind, at(key))
            else:
                self.missing_value(value, key, field, at(key))

    def missing_value(self, value: Dict[str, Any], key: str, field: Field, where: str) -> None:
        unknown, none = value.get(key + "_unknown"), value.get(key + "_none")
        if (unknown is None) == (none is None):
            self.problem(where, f"is null and needs a reason: either {key}_unknown or {key}_none")
        elif none is not None:
            if not field.none_ok:
                self.problem(where, f"cannot be null for {key}_none; there is always such a value")
        elif field.known_from is not None and STRICT[self.state] >= STRICT[field.known_from]:
            self.problem(where, f"must be known in state {self.state}; still unknown: {unknown}")
        else:
            self.unknowns.append(f"{where}: {unknown}")

    # ------------------------------------------------------------ the rules

    def local(self, where: str, name: str, sha256: str) -> Optional[bytes]:
        """The bytes of a file of this repository, if the path stays inside and the hash is right."""
        parts = name.split("/")
        target = self.root.joinpath(*parts).resolve() if "\0" not in name else self.root
        if "\\" in name or "\0" in name or any(p in ("", ".", "..") for p in parts) or not target.is_relative_to(self.root):
            self.problem(where, f"leaves the repository: {name}")
            return None
        if not target.is_file():
            self.problem(where, f"no such file in this repository: {name}")
            return None
        raw = target.read_bytes()
        got = hashlib.sha256(raw).hexdigest()
        if got != sha256:
            self.problem(where, f"sha256 of {name} is {got}, the package says {sha256}")
            return None
        return raw

    def record(self, row: Dict[str, Any], what: str, where: str) -> Optional[Dict[str, Any]]:
        """The manifest or registry a row names."""
        url, sha256 = row[what + "_url"], row[what + "_sha256"]
        if url is None or sha256 is None:
            return None
        if not url.startswith(RAW):
            self.problem(f"{where}.{what}_url", f"must start with {RAW}")
            return None
        raw = self.local(f"{where}.{what}_url", unquote(url[len(RAW):]), sha256)
        if raw is None:
            return None
        try:
            return read_json(raw)
        except Wrong as err:
            self.problem(f"{where}.{what}_url", str(err))
            return None

    def same(self, where: str, mine: Any, theirs: Any, source: str) -> None:
        if mine != theirs:
            self.problem(where, f"is {mine!r}, but the {source} says {theirs!r}")

    def rules(self) -> None:
        d = self.data
        self.guarded(self.names)
        for where, licence in self.licences():
            self.guarded(self.licence, where, licence)
        for i, item in enumerate(d["engine"]["licences"]):
            terms = item["licence"]["terms"] if isinstance(item["licence"], dict) else None
            if self.state == "open" and terms and not terms["redistribution"]:
                self.problem(f"engine.licences[{i}].licence.terms.redistribution", "an open package needs it: the engine package is handed out")
        for i, component in enumerate(d["components"]):
            self.guarded(self.own_page, f"components[{i}].licence.sources", component)
            if bool(component["registered_files"]) == bool(component["extra_files"]):
                self.problem(f"components[{i}]", "needs either registered_files or extra_files")
        self.guarded(self.safety)
        self.guarded(self.self_test)
        for i, row in enumerate(d["support"]):
            self.guarded(self.row, f"support[{i}]", row)
        if self.state == "open":
            self.guarded(self.open)
        if self.state == "retired" and d["lifecycle"]["retire_on"] is None:
            self.problem("lifecycle.retire_on", "a retired package needs the date")

    def guarded(self, rule: Any, *args: Any) -> None:
        """Runs a rule; on a malformed package it may find no footing, and says so."""
        try:
            rule(*args)
        except (KeyError, TypeError, AttributeError, IndexError, ValueError):
            if self.shape_ok:
                raise
            self.problem(args[0] if args else rule.__name__, "not checked further, because of the malformed fields above")

    def names(self) -> None:
        d = self.data
        if d["format"] != FORMAT:
            self.problem("format", f"must be {FORMAT}")
        self.same("id", d["id"], self.path.stem, "file name")
        for group in ("components", "variants", "cards"):
            self.unique(f"{group}.id", [item["id"] for item in d[group]])
        if d["self_test"]:
            self.unique("self_test.cases.id", [c["id"] for c in d["self_test"]["cases"]])
        self.unique("support (card, variant, network, profile_version, cpu_model)",
                    [(r["card"], r["variant"], r["network"], r["profile_version"], r["cpu_model"]) for r in d["support"]])
        for key in ("version", "sha256"):
            self.unique(f"engine.packages.{key}", [p[key] for p in d["engine"]["packages"] or []])
        dates = d["lifecycle"]
        if dates["state"] != "retired" and dates["retire_on"] is not None and dates["retire_on"] <= dates["state_date"]:
            self.problem("lifecycle.retire_on", f"must be later than state_date in state {dates['state']}")
        used = {r["card"] for r in d["support"]}
        for i, card in enumerate(d["cards"]):
            if len(card["vram_mib"]) != 2 or not card["vram_mib"][0] <= card["vram_mib"][1] <= 1.1 * card["vram_mib"][0]:
                self.problem(f"cards[{i}].vram_mib", "must be [lowest, highest], within 10 percent")
            if card["id"] not in used:
                self.problem(f"cards[{i}]", "is used by no support row")

    def unique(self, what: str, values: List[Any]) -> None:
        for value in sorted({repr(v) for v in values if values.count(v) > 1}):
            self.problem(what, f"appears more than once: {value}")

    def licences(self) -> Iterator[Tuple[str, Any]]:
        for i, component in enumerate(self.data["components"]):
            yield f"components[{i}].licence", component["licence"]
        for i, item in enumerate(self.data["engine"]["licences"]):
            yield f"engine.licences[{i}].licence", item["licence"]

    def licence(self, where: str, licence: Dict[str, Any]) -> None:
        said = sorted({s["says"] for s in licence["sources"] if s["says"] is not None})
        if len(said) > 1:
            self.conflicts.append(f"{where}: the sources disagree: " + ", ".join(repr(s) for s in said))
        if licence["name"] is not None and licence["name"] not in said:
            self.problem(f"{where}.name", f"{licence['name']!r} is said by none of the sources")
        if licence["status"] == "verified":
            for key in ("name", "text_url", "terms", "check"):
                if licence[key] is None:
                    self.problem(f"{where}.{key}", "a verified licence needs it")
        elif licence["check"] is not None:
            self.problem(f"{where}.check", "is there, but the status is unverified")
        if self.state == "open":
            if licence["status"] != "verified":
                self.problem(f"{where}.status", "an open package needs every licence verified")
            if licence["terms"] and not licence["terms"]["commercial_use"]:
                self.problem(f"{where}.terms.commercial_use", "an open package needs it: nodes are paid for their work")

    def own_page(self, where: str, component: Dict[str, Any]) -> None:
        page = re.compile(rf"https://huggingface\.co/{re.escape(component['repo'])}/(blob|raw|resolve|tree)/{component['revision']}(/\S*)?")
        if not any(page.fullmatch(s["url"]) for s in component["licence"]["sources"]):
            self.problem(where, f"none is the page of {component['repo']} at the pinned revision")

    def safety(self) -> None:
        d = self.data
        required = d["safety"]["required_components"]
        have = {c["id"] for c in d["components"] if c["role"] == "safety"}
        if required is not None or have:
            self.same("safety.required_components", sorted(required or []), sorted(have), "list of components with the role safety")
        # The media type is only claimed here; the task type is compared with the manifest.
        visual = any(v["output_media_type"].startswith(("image/", "video/")) or v["task_type"].startswith(("IMAGE_", "VIDEO_"))
                     for v in d["variants"])
        if visual and not have and (self.state == "open" or "required_components_none" in d["safety"]):
            self.problem("safety.required_components", "a package that makes images or video needs a component with the role safety")
        if required and ("removal_is_detected_none" in d["safety"] or self.state == "open" and d["safety"]["removal_is_detected"] is False):
            self.problem("safety.removal_is_detected", "must be true where safety components are required")

    def self_test(self) -> None:
        test, variants = self.data["self_test"], [v["id"] for v in self.data["variants"]]
        if not test:
            return
        for i, case in enumerate(test["cases"]):
            where = f"self_test.cases[{i}]"
            if case["variant"] not in variants:
                self.problem(f"{where}.variant", f"no such variant: {case['variant']}")
            for j, pin in enumerate([case["request"], *case["inputs"]]):
                self.local(where + (f".inputs[{j - 1}]" if j else ".request"), pin["path"], pin["sha256"])
            for j, test_ in enumerate(case["pass_if"]):
                if test_["op"] == "ge" and test_["value"] == 0:
                    self.problem(f"{where}.pass_if[{j}]", "is always true")
        for name in variants:
            if name not in [c["variant"] for c in test["cases"]]:
                self.problem("self_test", f"no case for variant {name}")

    def open(self) -> None:
        d = self.data
        rows = d["support"]
        if not any(r["onboarding"] == "open" for r in rows):
            self.problem("support", "an open package needs a row with onboarding open")
        for key in ("logs_without_content", "telemetry_off"):
            if d["privacy"][key] is False:
                self.problem(f"privacy.{key}", "must be true in an open package")
        if d["engine"]["packages"] is None:
            self.problem("engine.packages", "an open package needs a published engine package")
        usable = [p for p in d["engine"]["packages"] or [] if p["withdrawn"] is None]
        for i, row in enumerate(rows):
            if row["card"] is None:
                self.problem(f"support[{i}].card", "an open package needs a named card in every row")
            if not row["calibrated"]:
                self.problem(f"support[{i}].calibrated", "an open package needs every row calibrated")
            # A row without an environment class matches only a package that names its chain model.
            key, value = ("chain_model_id", row["chain_model_id"]) if row["env_class_id"] is None else ("env_class_id", row["env_class_id"])
            if not any(value in (p[key + "s"] or []) for p in usable):
                self.problem(f"support[{i}].{key}", "no engine package in use names it")

    # -------------------------------------- a row against manifest and registry

    def row(self, where: str, row: Dict[str, Any]) -> None:
        d = self.data
        variant = next((v for v in d["variants"] if v["id"] == row["variant"]), None)
        card = next((c for c in d["cards"] if c["id"] == row["card"]), None)
        if variant is None:
            self.problem(f"{where}.variant", f"no such variant: {row['variant']}")
        if row["card"] is not None and card is None:
            self.problem(f"{where}.card", f"no such card: {row['card']}")
        if (row["onboarding"] == "ask_first") != (row["ask_first_reason"] is not None):
            self.problem(f"{where}.ask_first_reason", "is given for ask_first rows, and only for them")
        if row["onboarding"] == "open" and not (row["calibrated"] and row["cross_host_checked"]):
            self.problem(f"{where}.onboarding", "open needs the row calibrated and cross_host_checked")
        if self.state in ("testnet", "open") and not row["registered"]:
            self.problem(f"{where}.registered", f"must be true in state {self.state}")
        for claim, evidence in (("calibrated", "calibrated_evidence"), ("cross_host_checked", "cross_host_evidence")):
            if row[claim] == (evidence + "_none" in row):
                self.problem(f"{where}.{evidence}", f"is _none exactly when {claim} is false")
        folders = NETWORKS.get(row["network"])
        if folders is None:
            self.problem(f"{where}.network", f"must be one of {', '.join(NETWORKS)}")
        for key in ("manifest_url", "registry_url"):
            if folders and row[key] is not None and not row[key].startswith(tuple(RAW + f for f in folders)):
                self.problem(f"{where}.{key}", f"is not under {' or '.join(folders)}, where the files of {row['network']} are")
        free, peak = row["free_vram_mib"], row["vram_peak_mib"]
        if free and peak and free < peak:
            self.problem(f"{where}.free_vram_mib", f"{free} is less than the measured peak of {peak}")
        if card and max(free or 0, peak or 0) > card["vram_mib"][-1]:
            self.problem(f"{where}.free_vram_mib", "is more than the card has")
        parts = [row[k] is None for k in ("registry_url", "registry_sha256", "registry_entry", "env_class_id")]
        if any(parts) and not all(parts):
            self.problem(where, "registry_url, registry_sha256, registry_entry and env_class_id go together")
        manifest, registry = self.record(row, "manifest", where), self.record(row, "registry", where)
        try:
            entry = self.against_registry(where, row, card, registry) if registry is not None else None
        except (KeyError, TypeError, AttributeError) as err:
            self.problem(f"{where}.registry_url", f"the registry is not laid out as expected: {err!r}")
            entry = None
        if manifest is None:
            return
        try:
            self.against_manifest(where, row, variant, manifest)
            files = {f["path"]: (f["size_bytes"], f["digest"].removeprefix("sha256:")) for f in manifest["artifacts"]["files"]}
            if entry is not None:
                listed = registered_files(entry)
                for name in sorted({*listed, *files}):
                    self.same(f"registered file {name} of {where}, in the registry", listed.get(name), files.get(name), "manifest")
                self.same(f"{where}.registry_entry", "0x" + registry["model_ids"][row["registry_entry"]], manifest["ivc_registry"]["model_id"], "manifest")
            self.against_files(where, files)
            if variant and variant["limits"] is not None and (entry is not None or row["registry_url"] is None):
                self.against_limits(where, variant["limits"], entry, manifest)
        except (KeyError, TypeError, AttributeError) as err:
            self.problem(f"{where}.manifest_url", f"the manifest is not laid out as expected: {err!r}")

    def against_registry(self, where: str, row: Dict[str, Any], card: Optional[Dict[str, Any]], registry: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        self.same(f"{where}.registry_url", registry["format"], "ivc-registry-1", "format this checker reads")
        self.same(f"{where}.env_class_id", row["env_class_id"], registry["env_class_id"], "registry")
        env = registry["env_class"]
        hardware, gpu = env.get("hardware", {}), env.get("gpu", {})
        names = {n for n in (env.get("gpu_name"), hardware.get("gpu_name"), gpu.get("name")) if n is not None}
        self.same(f"{where}.card", {card["gpu_name"]} if card else None, names, "registry's environment class")
        vram = hardware.get("total_vram_mib_range")
        if vram is None:
            raw_vram = gpu.get("total_memory_mib", gpu.get("memory_total_mib"))
            vram = raw_vram if isinstance(raw_vram, list) else [raw_vram, raw_vram]
        if not (isinstance(vram, list) and len(vram) == 2 and all(type(x) is int for x in vram)):
            self.problem(f"{where}.registry_url", f"unexpected VRAM bounds in registry: {vram!r}")
        else:
            low, high = vram
            if card and not card["vram_mib"][0] <= low <= high <= card["vram_mib"][-1]:
                self.problem(f"{where}.card", f"has {card['vram_mib']} MiB, but the registry says {low} to {high}")
        self.same(f"{where}.cpu_model", row["cpu_model"], hardware.get("cpu_model"), "registry")
        if row["registry_entry"] not in registry["models"]:
            self.problem(f"{where}.registry_entry", f"the registry has no entry {row['registry_entry']}")
            return None
        entry = registry["models"][row["registry_entry"]]
        source = entry.get("source", entry)
        self.main_repo(where, source["repo"], source["revision"], "registry")
        return entry

    def main_repo(self, where: str, repo: str, revision: str, source: str) -> None:
        mine = {c["revision"] for c in self.data["components"] if c["repo"] == repo and c["registered_files"]}
        if not mine:
            self.problem("components", f"none comes from {repo}, which the {source} of {where} names")
        else:
            self.same(f"components from {repo}: revision", sorted(mine), [revision], f"{source} of {where}")

    def against_manifest(self, where: str, row: Dict[str, Any], variant: Optional[Dict[str, Any]], m: Dict[str, Any]) -> None:
        def same(key: str, theirs: Any) -> None:
            self.same(f"{where}.{key}", row[key], theirs, "manifest")

        same("chain_model_id", m["identity"]["model_id"].removeprefix("0x"))
        same("profile_version", m["identity"]["profile_version"])
        same("min_price_bid", m["pricing_profile"]["initial_output_price"])
        ivc = m.get("ivc_registry", {})
        same("registry_url", ivc.get("registry_uri"))
        same("registry_entry", ivc.get("entry"))
        same("env_class_id", ivc.get("env_class_id"))
        same("registry_sha256", ivc["registry_sha256"].removeprefix("0x") if ivc else None)
        self.same("privacy.input_encrypted", self.data["privacy"]["input_encrypted"], m["profile_spec"]["require_encrypted"], f"manifest of {where}")
        source = m["source"]
        self.main_repo(where, source["repo_id"], source["revision"], "manifest")
        for c in self.data["components"]:
            if c["repo"] == source["repo_id"] and c["registered_files"]:
                said = [s["says"] for s in c["licence"]["sources"] if s["url"] == row["manifest_url"]]
                if not said:
                    self.problem(f"component {c['id']}", f"its licence sources lack the license_ref of the manifest of {where}")
                for words in said:
                    self.same(f"component {c['id']}: licence source {row['manifest_url']}", words, m["metadata"]["license_ref"], "manifest")
        if variant:
            name = f"variant {variant['id']}"
            if variant["task_type"] not in m["profile_spec"]["task_types"]:
                self.problem(f"{name}: task_type", f"is {variant['task_type']!r}, but the manifest of {where} says {m['profile_spec']['task_types']}")
            evidence = m["verification_profile"]["evidence_schema"]["required_infer_evidence"]
            self.same(f"{name}: max_opening_bytes", variant["max_opening_bytes"], max(e["max_encoded_size_bytes"] for e in evidence), f"manifest of {where}")

    def against_files(self, where: str, files: Dict[str, Any]) -> None:
        """Every registered file belongs to exactly one component, and no pattern is idle."""
        patterns = [(c["id"], p) for c in self.data["components"] for p in c["registered_files"]]
        for component, pattern in patterns:
            if not fnmatch.filter(files, pattern):
                self.problem(f"component {component}", f"{pattern} matches no file registered for {where}")
        for name in files:
            owners = {c for c, p in patterns if fnmatch.fnmatchcase(name, p)}
            if len(owners) != 1:
                self.problem(f"registered file {name} of {where}", "belongs to " + (" and ".join(sorted(owners)) or "no component"))
        for i, component in enumerate(self.data["components"]):
            for pin in component["extra_files"]:
                if pin["sha256"] in {sha for _, sha in files.values()}:
                    self.problem(f"components[{i}].extra_files", f"{pin['path']} is registered for {where}; name it in registered_files")

    def against_limits(self, where: str, limits: Dict[str, int], entry: Optional[Dict[str, Any]], manifest: Dict[str, Any]) -> None:
        """Exactly the whole-number quantities of the registration, each with its largest value."""
        specs = entry["specs"] if entry is not None else [{"context_length": manifest["model_config_summary"]["context_length"]}]
        largest: Dict[str, int] = {}
        for spec in specs:
            for key, value in spec.items():
                if type(value) is int:
                    largest[key] = max(value, largest.get(key, value))
        for key in sorted({*limits, *largest}):
            if key not in limits:
                self.problem(f"limits.{key}", f"is missing; the registration of {where} says {largest[key]}")
            else:
                self.same(f"limits.{key}", limits[key], largest.get(key), f"registration of {where} (largest value)")

    # ------------------------------------------------------------------ all

    def check(self) -> "Package":
        try:
            self.data = read_json(self.path.read_bytes())
        except (OSError, Wrong) as err:
            self.shape(self.path.name, str(err))
            return self
        if not isinstance(self.data, dict):
            self.shape(self.path.name, "must be an object")
            return self
        lifecycle = self.data.get("lifecycle")
        state = lifecycle.get("state") if isinstance(lifecycle, dict) else None
        if isinstance(state, str) and state in STRICT:
            self.state = state
        self.fields(self.data, PACKAGE, "")
        for where, text in strings(self.data):
            if CJK.search(text):
                self.problem(where, "this repository is English only")
            if MACHINE.search(text):
                self.problem(where, f"looks like an address or path of a machine: {text!r}")
        self.guarded(self.rules)
        return self


def registered_files(entry: Dict[str, Any]) -> Dict[str, Tuple[int, str]]:
    if "weights" in entry:
        return {w["file"]: (w["bytes"], w["sha256"]) for w in entry["weights"].values()}
    return {path: (size, sha) for path, (size, sha) in entry["files"].items()}


def across(packages: List[Package]) -> None:
    """What must agree between packages. Problems go to the later file."""
    cards: Dict[str, Any] = {}
    variants: Dict[str, str] = {}
    profiles: Dict[Any, str] = {}
    ids = {p.path.stem for p in packages}
    for p in packages:
        if not p.shape_ok:
            continue
        for card in p.data["cards"]:
            if cards.setdefault(card["id"], card) != card:
                p.problem(f"card {card['id']}", "is described differently in another package")
        for v in p.data["variants"]:
            if variants.setdefault(v["id"], p.path.name) != p.path.name:
                p.problem(f"variant {v['id']}", f"is also in {variants[v['id']]}")
        for i, r in enumerate(p.data["support"]):
            key = (r["network"], r["chain_model_id"], r["profile_version"])
            if r["chain_model_id"] and profiles.setdefault(key, p.path.name) != p.path.name:
                p.problem(f"support[{i}].chain_model_id", f"the same chain profile is also in {profiles[key]}")
        successor = p.data["lifecycle"]["successor"]
        if successor is not None and (successor not in ids or successor == p.path.stem):
            p.problem("lifecycle.successor", f"no other package {successor}")


def check(root: pathlib.Path, names: Optional[List[str]] = None) -> List[Package]:
    """Checks all packages; returns those named, or all."""
    paths = sorted((root / "packages").glob("*.json"))
    wanted = {pathlib.Path(n).resolve() for n in names or []}
    paths += sorted(w for w in wanted if w not in {p.resolve() for p in paths})
    packages = [Package(root, p).check() for p in paths]
    across(packages)
    return [p for p in packages if not wanted or p.path.resolve() in wanted]


def main(argv: List[str]) -> int:
    packages = check(ROOT, argv)
    if not packages:
        print("No package found.")
        return 1
    bad = 0
    for p in packages:
        print(f"{p.path.name}: {'state ' + p.state if p.shape_ok else 'malformed'}, {len(p.problems)} problem(s), "
              f"{len(p.unknowns)} unknown, {len(p.conflicts)} licence conflict(s)")
        for title, lines in (("PROBLEM", p.problems), ("conflict", p.conflicts), ("unknown", p.unknowns)):
            for line in lines:
                print(f"  {title}  {line}")
        bad += len(p.problems)
    print(f"{bad} problem(s) in {len(packages)} package(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
