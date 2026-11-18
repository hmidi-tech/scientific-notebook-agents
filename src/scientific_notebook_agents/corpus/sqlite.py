"""No production table names are assumed."""

import hashlib
import json
import re
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path


def quote_identifier(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


@contextmanager
def readonly_database(path: Path, *, seconds: float = 5):
    """Require an existing file and open SQLite with mode=ro + query_only."""
    path = path.resolve(strict=True)
    connection = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=1)
    try:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA query_only=ON")
        connection.execute("PRAGMA trusted_schema=OFF")
        connection.execute("BEGIN")
        deadline = time.monotonic() + seconds
        connection.set_progress_handler(lambda: int(time.monotonic() > deadline), 1000)
        yield connection
    finally:
        connection.close()


def _connection_schema(connection: sqlite3.Connection) -> dict:
    """Fingerprint the actually observed schema, excluding the SQLite tool version."""
    objects = []
    rows = connection.execute(
        "SELECT type, name, tbl_name, sql FROM sqlite_master "
        "WHERE name NOT LIKE 'sqlite_%' ORDER BY type, name"
    ).fetchall()
    for row in rows:
        item = dict(row)
        if row["type"] == "table":
            name = quote_identifier(row["name"])
            item["columns"] = [dict(r) for r in connection.execute(f"PRAGMA table_info({name})")]
            item["foreign_keys"] = [
                dict(r) for r in connection.execute(f"PRAGMA foreign_key_list({name})")
            ]
            item["indexes"] = [dict(r) for r in connection.execute(f"PRAGMA index_list({name})")]
        objects.append(item)
    canonical = json.dumps(objects, sort_keys=True, separators=(",", ":")).encode()
    return {
        "sqlite_version": sqlite3.sqlite_version,
        "objects": objects,
        "schema_sha256": hashlib.sha256(canonical).hexdigest(),
    }


def inspect_schema(path: Path) -> dict:
    """Inspect sqlite_master, columns, foreign keys, indexes; do not count data rows."""
    with readonly_database(path) as connection:
        return _connection_schema(connection)


def _database_hash(path: Path) -> str:
    """Hash a stable exported database; a live WAL is not an immutable corpus artifact."""
    if any(Path(str(path) + suffix).exists() for suffix in ("-wal", "-journal")):
        raise ValueError("Database must be a stable export without an active WAL/journal")
    digest, deadline = hashlib.sha256(), time.monotonic() + 60
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            if time.monotonic() > deadline:
                raise TimeoutError("Database hash exceeded the 60-second inspection budget")
            digest.update(chunk)
    return digest.hexdigest()


def inspect_database(path: Path, *, seconds: float = 60) -> dict:
    """Fingerprint a stable export, check integrity and count observed tables.

    All SQL shares one bounded read transaction. Counts describe stored rows, not
    scientific success. A timeout or integrity failure leaves counts unmeasured.
    """
    if not 0 < seconds <= 120:
        raise ValueError("Inspection SQL budget must be positive and <=120 seconds")
    if path.is_symlink():
        raise ValueError("Database symlink requires explicit provenance review")
    before = path.stat()
    started = time.monotonic()
    digest = _database_hash(path)
    result = {
        "database_sha256": digest,
        "database_size_bytes": before.st_size,
        "sql_budget_seconds": seconds,
        "integrity": {"status": "NOT_RUN", "sql": "PRAGMA integrity_check"},
        "tables": [],
    }
    with readonly_database(path, seconds=seconds) as connection:
        result["schema"] = _connection_schema(connection)
        tables = [o for o in result["schema"]["objects"] if o["type"] == "table"]
        for table in tables:
            result["tables"].append({"name": table["name"], "status": "NOT_RUN", "row_count": None})
        try:
            messages = [row[0] for row in connection.execute("PRAGMA integrity_check")]
            result["integrity"].update(
                status="PASS" if messages == ["ok"] else "FAIL", messages=messages
            )
        except sqlite3.Error as exc:
            result["integrity"].update(status="ERROR", error=str(exc))
        if result["integrity"]["status"] == "PASS":
            for table in result["tables"]:
                sql = f"SELECT COUNT(*) FROM {quote_identifier(table['name'])}"
                table["sql"] = sql
                try:
                    table["row_count"] = connection.execute(sql).fetchone()[0]
                    table["status"] = "MEASURED"
                except sqlite3.Error as exc:
                    table.update(status="ERROR", error=str(exc))
                    break
    after = path.stat()
    if any(Path(str(path) + suffix).exists() for suffix in ("-wal", "-journal")) or (
        before.st_size,
        before.st_mtime_ns,
        before.st_ino,
    ) != (after.st_size, after.st_mtime_ns, after.st_ino):
        raise ValueError("DATABASE_CHANGED: corpus changed during inspection")
    result["file_unchanged"] = True
    result["elapsed_seconds"] = round(time.monotonic() - started, 6)
    return result


def execute_funnel(path: Path, definition_path: Path) -> dict:
    """Execute documented ID-set queries; report join duplication and denominators.

    Definitions are supplied after schema inspection. Each query must return one
    column named notebook_id. Stages must be nested; no target-count assertions.
    """
    definition_bytes = definition_path.read_bytes()
    definition = json.loads(definition_bytes)
    if (
        not isinstance(definition, dict)
        or not isinstance(definition.get("evidence_type"), str)
        or definition["evidence_type"] not in {"SYNTHETIC", "REAL"}
    ):
        raise ValueError("Explicit evidence_type required")
    if definition["evidence_type"] == "REAL":
        if (
            type(definition.get("definition_version")) is not int
            or definition["definition_version"] < 1
            or not isinstance(definition.get("definition_id"), str)
            or not definition["definition_id"].strip()
            or not isinstance(definition.get("schema_sha256"), str)
            or not re.fullmatch(r"[a-f0-9]{64}", definition["schema_sha256"])
            or not isinstance(definition.get("database_sha256"), str)
            or not re.fullmatch(r"[a-f0-9]{64}", definition["database_sha256"])
            or not isinstance(definition.get("database_provenance_url"), str)
            or not definition["database_provenance_url"].startswith("https://")
        ):
            raise ValueError(
                "REAL analyses require a versioned definition, provenance, "
                "database and schema hashes"
            )
    stages = definition.get("stages", [])
    if (
        not isinstance(stages, list)
        or not stages
        or any(
            not isinstance(s, dict)
            or not all(
                isinstance(s.get(k), str) and s[k].strip() for k in ("name", "definition", "sql")
            )
            for s in stages
        )
    ):
        raise ValueError("Each stage needs name, definition and SQL")
    if len({s["name"] for s in stages}) != len(stages):
        raise ValueError("Stage names must be unique")
    previous = None
    total = None
    results = []
    before = path.stat()
    database_sha256 = _database_hash(path) if "database_sha256" in definition else None
    if database_sha256 is not None and database_sha256 != definition["database_sha256"]:
        raise ValueError("DATABASE_MISMATCH: definition refers to a different corpus artifact")
    with readonly_database(path) as connection:
        observed_schema = _connection_schema(connection)
        if (
            "schema_sha256" in definition
            and definition["schema_sha256"] != observed_schema["schema_sha256"]
        ):
            raise ValueError("SCHEMA_MISMATCH: definition does not match the inspected database")
        allowed = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION}
        connection.set_authorizer(
            lambda action, *_: sqlite3.SQLITE_OK if action in allowed else sqlite3.SQLITE_DENY
        )
        for stage in stages:
            cursor = connection.execute(stage["sql"])
            if [d[0] for d in cursor.description or []] != ["notebook_id"]:
                raise ValueError("Queries must return exactly one notebook_id column")
            rows = cursor.fetchmany(1_000_001)
            if len(rows) > 1_000_000:
                raise ValueError("Query exceeded row budget")
            ids = [row[0] for row in rows]
            if any(v is None or type(v) not in (str, int) for v in ids):
                raise ValueError("Notebook IDs must be nonnull strings or integers")
            if len({type(v) for v in ids}) > 1:
                raise ValueError("Mixed notebook ID types would make distinct counts ambiguous")
            unique = set(ids)
            if previous is not None and not unique <= previous:
                raise ValueError("Funnel stage is not a subset of its denominator")
            denominator = len(previous) if previous is not None else len(unique)
            if total is None:
                total = len(unique)
            results.append(
                {
                    **stage,
                    "raw_rows": len(ids),
                    "distinct_notebooks": len(unique),
                    "duplicate_rows": len(ids) - len(unique),
                    "denominator_previous": denominator,
                    "fraction_previous": len(unique) / denominator if denominator else None,
                    "denominator_total": total,
                }
            )
            previous = unique
    after = path.stat()
    if database_sha256 is not None and any(
        Path(str(path) + suffix).exists() for suffix in ("-wal", "-journal")
    ):
        raise ValueError("DATABASE_CHANGED: WAL/journal appeared during analysis")
    if (before.st_size, before.st_mtime_ns, before.st_ino) != (
        after.st_size,
        after.st_mtime_ns,
        after.st_ino,
    ):
        raise ValueError("DATABASE_CHANGED: corpus changed during analysis")
    return {
        "evidence_type": definition["evidence_type"],
        "stages": results,
        "schema_sha256": observed_schema["schema_sha256"],
        "definition_id": definition.get("definition_id"),
        "definition_version": definition.get("definition_version"),
        "definition_sha256": hashlib.sha256(definition_bytes).hexdigest(),
        "database_sha256": database_sha256,
        "database_provenance_url": definition.get("database_provenance_url"),
    }
