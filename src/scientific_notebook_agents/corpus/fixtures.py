"""Tiny authored SQLite fixture. These tables are NOT the Zenodo schema."""

import sqlite3
from pathlib import Path

from ..safety import project_output


def create_miniature_database(path: Path) -> None:
    path = project_output(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError("Refusing to overwrite a database")
    connection = sqlite3.connect(path)
    try:
        with connection:
            connection.executescript("""
                CREATE TABLE fixture_notebooks (
                    notebook_key TEXT PRIMARY KEY, code_license TEXT NOT NULL
                );
                CREATE TABLE fixture_attempts (
                    attempt_id INTEGER PRIMARY KEY, notebook_key TEXT NOT NULL,
                    deps_ok INTEGER NOT NULL, clean INTEGER NOT NULL, identical INTEGER NOT NULL,
                    FOREIGN KEY(notebook_key) REFERENCES fixture_notebooks(notebook_key)
                );
                CREATE INDEX fixture_attempt_lookup ON fixture_attempts(notebook_key);
            """)
            connection.executemany(
                "INSERT INTO fixture_notebooks VALUES (?, ?)",
                [
                    ("n1", "MIT"),
                    ("n2", "BSD-3-Clause"),
                    ("n3", "GPL-3.0"),
                    ("n4", "MIT"),
                    ("n5", "MIT"),
                    ("n6", "UNKNOWN"),
                ],
            )
            connection.executemany(
                "INSERT INTO fixture_attempts VALUES (?, ?, ?, ?, ?)",
                [
                    (1, "n1", 1, 1, 1),
                    (2, "n1", 1, 1, 1),
                    (3, "n2", 1, 1, 1),
                    (4, "n3", 1, 1, 1),
                    (5, "n4", 1, 1, 0),
                    (6, "n5", 1, 0, 0),
                    (7, "n6", 0, 0, 0),
                ],
            )
    finally:
        connection.close()
