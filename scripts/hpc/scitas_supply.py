"""Acquire scientific sources under a persistent, bounded download ledger."""

from __future__ import annotations

import fnmatch
import re
import time
import tomllib
from collections import Counter
from pathlib import PurePosixPath
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request, build_opener

from scripts import zenodo_factory_rights as rights
from scripts import zenodo_task_factory as factory
from scripts.hpc.scitas_discovery import NoRedirect
from scripts.hpc.scitas_intake import CREDENTIAL
from scripts.zenodo_factory_recipes import valid_input
from scripts.zenodo_static_subflows import RIGHTS

MAX_BODY_BYTES = 180_000_000
MAX_DOWNLOAD_ATTEMPTS = 480
RETRYABLE = {408, 425, 429, 500, 502, 503, 504}
PINNED_REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
PINNED_COMMIT = re.compile(r"[a-f0-9]{40}")
CONTENT_TYPES = {".csv", ".tsv", ".txt", ".mot", ".frc", ".dat"}


class DownloadBudget:
    """Reserve maximum response bytes before each request and cache pinned evidence."""

    def __init__(
        self,
        root,
        deadline,
        *,
        byte_limit=MAX_BODY_BYTES,
        request_limit=MAX_DOWNLOAD_ATTEMPTS,
        settle_completed=False,
    ):
        self.root = root
        self.deadline = deadline
        self.byte_limit = byte_limit
        self.request_limit = request_limit
        self.settle_completed = settle_completed
        self.path = root / "download-budget.json"
        self.ledger = (
            factory.read(self.path)
            if self.path.exists()
            else {"byte_limit": byte_limit, "request_limit": request_limit, "requests": {}}
        )
        if (self.ledger["byte_limit"], self.ledger["request_limit"]) != (byte_limit, request_limit):
            raise ValueError("Download limits changed across resume")
        if self.ledger.get("settle_completed", False) != settle_completed:
            if self.path.exists():
                raise ValueError("Download accounting changed across resume")
            self.ledger["settle_completed"] = settle_completed

    def fetch(self, url, limit):
        endpoint = urlsplit(url)
        if (
            endpoint.scheme != "https"
            or endpoint.netloc not in {"zenodo.org", "raw.githubusercontent.com"}
            or endpoint.fragment
            or limit < 1
        ):
            raise ValueError("Download URL or response size outside the approved envelope")
        key = factory.recipe_key([url, limit])
        requests = self.ledger["requests"]
        prior = requests.get(key)
        if prior and prior["status"] == "CACHED":
            raw = (self.root / "blobs" / prior["sha256"]).read_bytes()
            if len(raw) != prior["bytes"] or factory.batch.sha(raw) != prior["sha256"]:
                raise ValueError("Acquisition cache differs from its receipt")
            return raw
        if prior and "http_status" in prior and prior["http_status"] not in RETRYABLE:
            raise HTTPError(url, prior["http_status"], "Cached upstream disposition", {}, None)
        used_bytes = sum(x["reserved_bytes"] for x in requests.values())
        used_calls = sum(x["attempts"] for x in requests.values())
        if (
            time.time() + 2 >= self.deadline
            or used_bytes + limit + 1 > self.byte_limit
            or used_calls >= self.request_limit
            or (prior and prior["attempts"] >= 2)
        ):
            raise ValueError("Acquisition time, byte, request or retry budget exhausted")
        row = {
            "url": url,
            "limit": limit,
            "attempts": (prior or {}).get("attempts", 0) + 1,
            "reserved_bytes": (prior or {}).get("reserved_bytes", 0) + limit + 1,
            "status": "RESERVED",
        }
        requests[key] = row
        factory.atomic_json(self.path, self.ledger)
        try:
            request = Request(url, headers={"User-Agent": "ScientificNotebookAgents/1.0"})
            with build_opener(NoRedirect()).open(
                request, timeout=min(12, max(1, self.deadline - time.time()))
            ) as response:
                if int(response.headers.get("Content-Length", 0)) > limit:
                    raise ValueError("Upstream content length exceeds the reservation")
                raw = response.read(limit + 1)
            if len(raw) > limit:
                raise ValueError("Upstream response exceeds the reservation")
            digest = factory.batch.sha(raw)
            factory.save_blob(self.root / "blobs" / digest, raw)
            row.update(status="CACHED", sha256=digest, bytes=len(raw))
            if self.settle_completed:
                row["reserved_bytes"] -= limit + 1 - len(raw)
            return raw
        except HTTPError as exc:
            row.update(status="HTTP_ERROR", http_status=exc.code)
            raise
        except (URLError, TimeoutError, OSError, ValueError) as exc:
            row.update(status="FETCH_FAILED", reason=type(exc).__name__)
            raise
        finally:
            factory.atomic_json(self.path, self.ledger)

    def summary(self):
        rows = self.ledger["requests"].values()
        return {
            "requests_reserved": sum(row["attempts"] for row in rows),
            "request_limit": self.request_limit,
            "response_bytes_reserved": sum(row["reserved_bytes"] for row in rows),
            "response_byte_limit": self.byte_limit,
            "cached_response_bytes": sum(row.get("bytes", 0) for row in rows),
        }


def pinned_url(source, path):
    repo = source["repository_key"]
    commit = source["commit"]
    relative = PurePosixPath(path)
    if (
        not PINNED_REPO.fullmatch(repo)
        or not PINNED_COMMIT.fullmatch(commit)
        or relative.is_absolute()
        or ".." in relative.parts
        or "\\" in path
        or any(key in path for key in ("\n", "\r"))
    ):
        raise ValueError("Expected a commit-pinned repository-relative path")
    return f"https://raw.githubusercontent.com/{repo}/{commit}/{quote(path, safe='/')}"


def code_notice(source, cache):
    """Require a separate pinned code notice consistent with the archival SPDX."""
    receipt = source["code_license"]
    digest = receipt["sha256"]
    raw = (cache / "licenses" / digest).read_bytes()
    if receipt["status"] != "NOTICE_ACQUIRED" or factory.batch.sha(raw) != digest:
        raise ValueError("Code notice is missing or differs from its checksum")
    url = urlsplit(receipt["url"])
    expected_url = urlsplit(pinned_url(source, PurePosixPath(url.path).name))
    if (
        (url.scheme, url.netloc) != (expected_url.scheme, expected_url.netloc)
        or url.path.casefold() != expected_url.path.casefold()
        or url.query
        or url.fragment
    ):
        raise ValueError("Code notice is outside the pinned repository")
    spdx = receipt["archived_spdx"].casefold()
    text = " ".join(raw.decode("utf-8-sig").casefold().split())
    if spdx in rights.CONTENT_LICENSES:
        designation = re.search(
            r"creativecommons\.org/(?:licenses|publicdomain)/[a-z-]+/[0-9.]+", text
        )
        license_type, version = spdx.rsplit("-", 1)
        segment = "zero" if license_type == "cc0" else license_type.removeprefix("cc-")
        comparable = designation and designation.group().rstrip(".").endswith(
            f"/{segment}/{version}"
        )
    else:
        markers = {
            "mit": "permission is hereby granted, free of charge",
            "bsd-2-clause": "redistribution and use in source and binary forms",
            "bsd-3-clause": "redistribution and use in source and binary forms",
            "apache-2.0": "apache license version 2.0",
        }
        comparable = spdx in markers and markers[spdx] in text
        if comparable and spdx.startswith("bsd-"):
            comparable = ("neither the name" in text) == (spdx == "bsd-3-clause")
    if not comparable:
        raise ValueError("Pinned code notice requires manual license classification")
    return raw


def exact_reuse_annotation(raw, path):
    """Read a REUSE declaration for an exact path, withholding conflicting matches."""
    doc = tomllib.loads(raw.decode("utf-8"))
    if doc.get("version") != 1:
        raise ValueError("Unknown REUSE declaration version")
    matched = []
    for annotation in doc.get("annotations", []):
        patterns = annotation.get("path", [])
        if isinstance(patterns, str):
            patterns = [patterns]
        if any(fnmatch.fnmatchcase(path, pattern) for pattern in patterns):
            matched.append((annotation, path in patterns))
    if len(matched) != 1 or not matched[0][1]:
        raise ValueError("No unambiguous exact-path license in REUSE.toml")
    row = matched[0][0]
    names = row.get("SPDX-FileCopyrightText", "")
    if isinstance(names, list) and all(isinstance(item, str) for item in names):
        names = "; ".join(names)
    spdx = row.get("SPDX-License-Identifier", "")
    if not isinstance(names, str) or not isinstance(spdx, str):
        raise ValueError("Malformed REUSE SPDX annotation")
    if any("\n" in value or "\r" in value for value in (names, spdx)):
        raise ValueError("Multiline REUSE license annotation requires review")
    return rights.explicit_file_license(
        f"SPDX-License-Identifier: {spdx}\nSPDX-FileCopyrightText: {names}\n".encode()
    )


def data_notice(source, path, download):
    url = pinned_url(source, path + ".license")
    try:
        raw = download.fetch(url, 16_384)
    except HTTPError as exc:
        if exc.code != 404:
            raise
        url = pinned_url(source, "REUSE.toml")
        raw = download.fetch(url, 65_536)
        license_id, attribution = exact_reuse_annotation(raw, path)
    else:
        license_id, attribution = rights.explicit_file_license(raw)
    return url, raw, license_id, attribution


def scoped_content_license(raw):
    """Identify a content grant independently of the project's code SPDX."""
    text = raw.decode("utf-8-sig")
    ids = {
        re.sub(r"[\s-]+", "-", match).lower()
        for match in re.findall(r"\bCC(?:0|[- ]BY(?:[- ]SA)?)[- ](?:3\.0|4\.0|1\.0)\b", text, re.I)
    }
    for family, version in re.findall(
        r"creativecommons\.org/(?:licenses|publicdomain)/(by-sa|by|zero)/([0-9]+\.[0-9]+)",
        text,
        re.I,
    ):
        ids.add(f"{'cc0' if family.lower() == 'zero' else 'cc-' + family.lower()}-{version}")
    if len(ids) != 1 or not ids <= rights.CONTENT_LICENSES.keys():
        raise ValueError("No single supported content grant in the scoped notice")
    return rights.CONTENT_LICENSES[ids.pop()]


def repository_data_notice(source, path, download):
    """Use a pinned data-directory notice or an explicit repository data grant."""
    top = PurePosixPath(path).parts[0]
    directories = (
        [str(parent) for parent in PurePosixPath(path).parents if str(parent) != "."][:3]
        if top.casefold() in {"data", "datasets", "dataset", "inputs"}
        else []
    )
    candidates = [
        (f"{directory}/{name}", True)
        for directory in directories
        for name in ("LICENSE", "LICENSE.md", "LICENSE.txt")
    ] + [("README.md", False), ("LICENSE", False)]
    for name, directory_scope in candidates:
        url = pinned_url(source, name)
        try:
            raw = download.fetch(url, 50_000)
        except HTTPError as exc:
            if exc.code == 404:
                continue
            raise
        document = raw.decode("utf-8-sig")
        if re.search(
            r"\b(?:third[- ]party|except where|unless otherwise|all rights reserved|"
            r"non[- ]commercial|restricted access)\b",
            document,
            re.I,
        ):
            continue
        if not directory_scope:
            statements = re.split(r"\n\s*\n", document)
            declarations = [
                paragraph
                for paragraph in statements
                if re.search(
                    r"\b(?:all (?:the |of the )?(?:research )?(?:data(?:sets)?|contents|files)"
                    r"|(?:code|software) and (?:the )?data(?:sets)?"
                    r"|(?:the|our) (?:research )?data(?:sets)?)\b.{0,140}"
                    r"\b(?:licen[cs]ed|released|distributed|available|covered)\b",
                    " ".join(paragraph.split()),
                    re.I,
                )
            ]
        else:
            declarations = [document]
        for declaration in declarations:
            try:
                license_id = scoped_content_license(declaration.encode())
            except ValueError:
                continue
            location = f"{source['repository_key']} at {source['commit']}"
            return url, raw, license_id, f"{location}. Dataset terms in {name}."
    raise ValueError("No explicit data-directory or repository data grant")


def references(source):
    original = source.get("resolved_path", source["path"])
    for reference in source["analysis"].get("data_paths", []):
        path = rights.resolve(original, reference)
        if path and PurePosixPath(path).suffix.lower() in CONTENT_TYPES:
            yield path


def admit(source, source_cache, path, target, download, *, repository_grants=False):
    code = code_notice(source, source_cache)
    scope = "FILE_DECLARATION"
    try:
        license_url, evidence, license_id, attribution = data_notice(source, path, download)
    except HTTPError as exc:
        if not repository_grants or exc.code != 404:
            raise
        license_url, evidence, license_id, attribution = repository_data_notice(
            source, path, download
        )
        scope = "EXPLICIT_REPOSITORY_DATA_GRANT"
    input_url = pinned_url(source, path)
    payload = download.fetch(input_url, 2_000_000)
    source_raw = (source_cache / "notebooks" / f"{source['sha256']}.ipynb").read_bytes()
    if factory.batch.sha(source_raw) != source["sha256"]:
        raise ValueError("Acquired notebook checksum changed")
    if any(CREDENTIAL.search(data) for data in (code, evidence, payload, source_raw)):
        raise ValueError("Content requires sensitive-data review")
    if b"\0" in payload:
        raise ValueError("Binary payload requires format and rights review")
    payload.decode("utf-8-sig")
    evidence_sha = factory.batch.sha(evidence)
    digest = factory.batch.sha(payload)
    asset = {
        "url": input_url,
        "sha256": digest,
        "bytes": len(payload),
        "filename": PurePosixPath(path).name.replace(" ", "_"),
        "license": license_id,
        "license_url": license_url,
        "attribution": attribution,
        "source_path": path,
    }
    valid_input(asset)
    factory.save_blob(target / "inputs" / digest, payload)
    if fmt := rights.tabular_format(target / "inputs" / digest, asset["filename"]):
        asset.update(fmt)
    factory.save_blob(target / "right-notices" / evidence_sha, evidence)
    factory.save_blob(target / "notebooks" / f"{source['sha256']}.ipynb", source_raw)
    factory.save_blob(target / "licenses" / source["code_license"]["sha256"], code)
    source_path = target / "sources" / f"{source['id']}.json"
    if source_path.exists() and factory.read(source_path)["sha256"] != source["sha256"]:
        raise ValueError("Notebook ID is already bound to another source")
    if not source_path.exists():
        factory.atomic_json(source_path, source)
    return {
        "notebook_id": source["id"],
        "notebook_sha256": source["sha256"],
        "path": path,
        "asset": asset,
        "data_rights": "CONTENT_LICENSE_COVERS_DATA",
        "data_license_evidence_sha256": evidence_sha,
        "data_license_scope": scope,
        "code_license_evidence_sha256": source["code_license"]["sha256"],
    }


def approved_bundle(path, target):
    """Load one reviewed Omar input receipt after verifying local artifact bytes."""
    from scripts.zenodo_import_recovered import import_recovered

    rows = factory.read(path)
    if not isinstance(rows, list) or len(rows) > 24:
        raise ValueError("Expected a bounded list of approved notebook records")
    import_result = import_recovered(path, target, dry_run=False, intake_root=path.parent)
    claims = []
    for row in rows:
        source = factory.read(target / "sources" / f"{int(row['notebook_id'])}.json")
        if source["sha256"] != row["sha256"]:
            raise ValueError("Approved input receipt does not match the notebook")
        notebook = target / "notebooks" / f"{source['sha256']}.ipynb"
        notice = target / "licenses" / source["code_license"]["sha256"]
        for artifact, expected in (
            (notebook, source["sha256"]),
            (notice, source["code_license"]["sha256"]),
        ):
            raw = artifact.read_bytes()
            if factory.batch.sha(raw) != expected or CREDENTIAL.search(raw):
                raise ValueError("Approved notebook or code notice fails payload verification")
        for item in row.get("approved_inputs", []):
            claim = item["rights"]
            asset = claim["asset"]
            valid_input(asset)
            if (
                not row.get("notebook_path")
                or not row.get("license_notice_path")
                or claim["data_rights"] not in RIGHTS
                or claim["notebook_id"] != source["id"]
                or claim["path"] not in set(references(source))
                or not claim.get("review_reference")
            ):
                raise ValueError("Input is missing separately reviewed, source-bound rights")
            for field, digest, folder, limit in (
                ("data_file", asset["sha256"], "inputs", 8_000_000),
                (
                    "license_receipt_file",
                    claim["data_license_evidence_sha256"],
                    "right-notices",
                    65_536,
                ),
            ):
                artifact = (path.parent / item[field]).resolve(strict=True)
                if not artifact.is_relative_to(path.parent) or artifact.stat().st_size > limit:
                    raise ValueError("Asset is outside the approved intake or size envelope")
                payload = artifact.read_bytes()
                if factory.batch.sha(payload) != digest or CREDENTIAL.search(payload):
                    raise ValueError("Asset fails its checksum or sensitive-content check")
                if field == "data_file" and len(payload) != asset["bytes"]:
                    raise ValueError("Reviewed asset size differs")
                factory.save_blob(target / folder / digest, payload)
            claims.append({**claim, "notebook_sha256": source["sha256"]})
    return import_result, claims


def outcome_summary(decisions):
    return dict(Counter(row["status"] for row in decisions))
