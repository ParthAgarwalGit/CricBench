"""
SQLite query execution with timeout.
Read-only connection. Per-query execution timeout (20 s by default): SQLite aborts the
query at the deadline through a progress handler, so a timed-out query does not keep
running in the background.
"""

import sqlite3
import threading
import time
from typing import Optional, List, Tuple, Any

# The results are scored with SQLite 3.55.0. Versions before MIN_SQLITE can score the same
# query differently.
MIN_SQLITE = (3, 53, 0)


def require_sqlite() -> None:
    """Stop if Python's SQLite is too old to give the published scores."""
    if sqlite3.sqlite_version_info < MIN_SQLITE:
        raise SystemExit(
            f"Scoring needs SQLite {'.'.join(map(str, MIN_SQLITE))} or newer; this Python uses "
            f"{sqlite3.sqlite_version}. See \"SQLite version\" in README.md."
        )


def execute_sql(
    db_path: str,
    sql_query: str,
    timeout_sec: float = 20.0
) -> Optional[List[Tuple[Any, ...]]]:
    """
    Execute SQL query against SQLite database with timeout.

    - Read-only connection
    - Timeout: a progress handler interrupts the statement at the deadline
    - Any error or timeout, or SQL without a result set (empty, only a comment) -> return None
      (execution failure)

    Args:
        db_path: Path to SQLite database
        sql_query: SQL query string
        timeout_sec: Execution timeout in seconds (default 20)

    Returns:
        List of result tuples, or None if execution failed
    """
    try:
        result = [None]  # Shared container for result
        error = [None]

        def execute_with_timeout():
            try:
                # Create connection inside thread (thread-safe)
                conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=2.0)
                conn.isolation_level = None  # Autocommit mode
                # Abort at the deadline: a nonzero return interrupts the running statement.
                # Without this, a timed-out query kept running in its thread and slowed
                # every query after it.
                conn.set_progress_handler(lambda: time.monotonic() > deadline, 10_000)
                try:
                    cursor = conn.execute(sql_query)
                    if cursor.description is None:  # e.g. only a comment: SQLite runs it, but it is no query
                        raise ValueError("the SQL returns no result set")
                    result[0] = cursor.fetchall()
                finally:
                    conn.close()
            except Exception as e:
                error[0] = e

        # Run query in thread with timeout; the join waits a little longer than the
        # deadline so the interrupted query can return first
        deadline = time.monotonic() + timeout_sec
        thread = threading.Thread(target=execute_with_timeout, daemon=True)
        thread.start()
        thread.join(timeout=timeout_sec + 5)

        if thread.is_alive():
            # Timeout occurred
            return None

        if error[0]:
            return None

        return result[0]

    except Exception:
        return None
