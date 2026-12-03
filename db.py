import sqlite3
from contextlib import closing


def init_db(path):
    with closing(sqlite3.connect(path)) as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS imports (
                id INTEGER PRIMARY KEY,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY,
                import_id INTEGER NOT NULL REFERENCES imports(id),
                date TEXT NOT NULL,
                category TEXT NOT NULL,
                amount_huf INTEGER NOT NULL CHECK (amount_huf > 0)
            );
        """)


def save_import(path, expenses):
    with closing(sqlite3.connect(path)) as conn, conn:
        conn.execute("PRAGMA foreign_keys = ON")
        import_id = conn.execute("INSERT INTO imports DEFAULT VALUES").lastrowid
        conn.executemany(
            """
            INSERT INTO expenses (import_id, date, category, amount_huf)
            VALUES (?, ?, ?, ?)
            """,
            [(import_id, *expense) for expense in expenses],
        )

    return import_id

def get_summary(path, import_id: int) -> dict[str, int]:
    totals = {}

    with closing(sqlite3.connect(path)) as conn:
        rows = conn.execute(
            "SELECT category, amount_huf FROM expenses WHERE import_id = ?",
            (import_id,),
        )
        for category, amount in rows:
            totals[category] = totals.get(category, 0) + amount

    return totals