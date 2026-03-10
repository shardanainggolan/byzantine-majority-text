#!/usr/bin/env python3
"""
Build SQLite database from Byzantine Majority Text CSV files (no-variants).
Source: Robinson-Pierpont 2018 (RP2018)
"""

import csv
import sqlite3
import os
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_DIR = os.path.join(BASE_DIR, "csv-unicode", "ccat", "no-variants")
DB_PATH = os.path.join(BASE_DIR, "byzantine-majority-text.db")

# 27 canonical NT books in canonical order
# (book_code, book_name_greek, book_name_en, testament, book_order)
BOOKS = [
    ("MAT", "Κατὰ Ματθαῖον",          "Matthew",         "NT",  1),
    ("MAR", "Κατὰ Μάρκον",            "Mark",            "NT",  2),
    ("LUK", "Κατὰ Λουκᾶν",            "Luke",            "NT",  3),
    ("JOH", "Κατὰ Ἰωάννην",           "John",            "NT",  4),
    ("ACT", "Πράξεις Ἀποστόλων",      "Acts",            "NT",  5),
    ("ROM", "Πρὸς Ῥωμαίους",          "Romans",          "NT",  6),
    ("1CO", "Πρὸς Κορινθίους Αʹ",     "1 Corinthians",   "NT",  7),
    ("2CO", "Πρὸς Κορινθίους Βʹ",     "2 Corinthians",   "NT",  8),
    ("GAL", "Πρὸς Γαλάτας",           "Galatians",       "NT",  9),
    ("EPH", "Πρὸς Ἐφεσίους",          "Ephesians",       "NT", 10),
    ("PHP", "Πρὸς Φιλιππησίους",      "Philippians",     "NT", 11),
    ("COL", "Πρὸς Κολοσσαεῖς",        "Colossians",      "NT", 12),
    ("1TH", "Πρὸς Θεσσαλονικεῖς Αʹ", "1 Thessalonians", "NT", 13),
    ("2TH", "Πρὸς Θεσσαλονικεῖς Βʹ", "2 Thessalonians", "NT", 14),
    ("1TI", "Πρὸς Τιμόθεον Αʹ",       "1 Timothy",       "NT", 15),
    ("2TI", "Πρὸς Τιμόθεον Βʹ",       "2 Timothy",       "NT", 16),
    ("TIT", "Πρὸς Τίτον",             "Titus",           "NT", 17),
    ("PHM", "Πρὸς Φιλήμονα",          "Philemon",        "NT", 18),
    ("HEB", "Πρὸς Ἑβραίους",          "Hebrews",         "NT", 19),
    ("JAM", "Ἰάκωβος",                "James",           "NT", 20),
    ("1PE", "Πέτρου Αʹ",              "1 Peter",         "NT", 21),
    ("2PE", "Πέτρου Βʹ",              "2 Peter",         "NT", 22),
    ("1JO", "Ἰωάννου Αʹ",             "1 John",          "NT", 23),
    ("2JO", "Ἰωάννου Βʹ",             "2 John",          "NT", 24),
    ("3JO", "Ἰωάννου Γʹ",             "3 John",          "NT", 25),
    ("JUD", "Ἰούδας",                 "Jude",            "NT", 26),
    ("REV", "Ἀποκάλυψις Ἰωάννου",    "Revelation",      "NT", 27),
]


def create_schema(conn):
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS books (
            id             INTEGER PRIMARY KEY,
            book_code      TEXT UNIQUE NOT NULL,
            book_name      TEXT NOT NULL,
            book_name_en   TEXT NOT NULL,
            testament      TEXT NOT NULL,
            book_order     INTEGER NOT NULL,
            total_chapters INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS chapters (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            book_id        INTEGER NOT NULL,
            chapter_number INTEGER NOT NULL,
            total_verses   INTEGER DEFAULT 0,
            FOREIGN KEY (book_id) REFERENCES books(id),
            UNIQUE(book_id, chapter_number)
        );

        CREATE TABLE IF NOT EXISTS verses (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            chapter_id   INTEGER NOT NULL,
            verse_number INTEGER NOT NULL,
            verse_text   TEXT NOT NULL,
            FOREIGN KEY (chapter_id) REFERENCES chapters(id),
            UNIQUE(chapter_id, verse_number)
        );

        CREATE TABLE IF NOT EXISTS metadata (
            key   TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_books_order     ON books(book_order);
        CREATE INDEX IF NOT EXISTS idx_books_testament ON books(testament);
        CREATE INDEX IF NOT EXISTS idx_chapters_book   ON chapters(book_id);
        CREATE INDEX IF NOT EXISTS idx_verses_chapter  ON verses(chapter_id);
        CREATE INDEX IF NOT EXISTS idx_verses_text     ON verses(verse_text);
    """)
    conn.commit()


def load_csv(csv_path):
    """Return list of (chapter, verse, text) tuples from a CSV file."""
    rows = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rows.append((int(row["chapter"]), int(row["verse"]), row["text"]))
    return rows


def insert_book(conn, book_id, book_code, book_name, book_name_en,
                testament, book_order, rows):
    """Insert a book and all its chapters/verses. Returns total chapter count."""
    chapters = {}
    for chapter_num, verse_num, text in rows:
        chapters.setdefault(chapter_num, []).append((verse_num, text))

    total_chapters = max(chapters.keys()) if chapters else 0

    conn.execute(
        "INSERT INTO books "
        "(id, book_code, book_name, book_name_en, testament, book_order, total_chapters) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (book_id, book_code, book_name, book_name_en, testament, book_order, total_chapters)
    )

    for chapter_num in sorted(chapters.keys()):
        verse_rows = sorted(chapters[chapter_num], key=lambda x: x[0])
        conn.execute(
            "INSERT INTO chapters (book_id, chapter_number, total_verses) VALUES (?, ?, ?)",
            (book_id, chapter_num, len(verse_rows))
        )
        chapter_id = conn.execute(
            "SELECT id FROM chapters WHERE book_id=? AND chapter_number=?",
            (book_id, chapter_num)
        ).fetchone()[0]

        for verse_num, text in verse_rows:
            conn.execute(
                "INSERT INTO verses (chapter_id, verse_number, verse_text) VALUES (?, ?, ?)",
                (chapter_id, verse_num, text)
            )

    return total_chapters


def verify_database(conn):
    """Run integrity checks and print a per-book summary."""
    print("\n=== VERIFICATION ===")
    errors = 0

    books = conn.execute("SELECT id, book_code, book_name_en, total_chapters FROM books ORDER BY book_order").fetchall()
    for book_id, book_code, book_name_en, total_chapters in books:
        ch_count = conn.execute("SELECT COUNT(*) FROM chapters WHERE book_id=?", (book_id,)).fetchone()[0]
        vs_count = conn.execute(
            "SELECT COUNT(*) FROM verses WHERE chapter_id IN "
            "(SELECT id FROM chapters WHERE book_id=?)", (book_id,)
        ).fetchone()[0]

        # Verify total_chapters matches actual highest chapter number
        max_ch = conn.execute(
            "SELECT MAX(chapter_number) FROM chapters WHERE book_id=?", (book_id,)
        ).fetchone()[0] or 0

        # Verify total_verses per chapter is consistent
        bad_chapters = conn.execute(
            "SELECT chapter_number, total_verses, "
            "(SELECT COUNT(*) FROM verses WHERE chapter_id=chapters.id) as actual "
            "FROM chapters WHERE book_id=? AND total_verses != "
            "(SELECT COUNT(*) FROM verses WHERE chapter_id=chapters.id)",
            (book_id,)
        ).fetchall()

        status = "OK"
        if total_chapters != max_ch or bad_chapters:
            status = "ERROR"
            errors += 1

        print(f"  {book_code:<6} {book_name_en:<30} {ch_count:2} ch  {vs_count:4} vv  {status}")
        if bad_chapters:
            for ch_num, stored, actual in bad_chapters:
                print(f"    MISMATCH ch{ch_num}: stored={stored} actual={actual}")

    total_books = conn.execute("SELECT COUNT(*) FROM books").fetchone()[0]
    total_chapters = conn.execute("SELECT COUNT(*) FROM chapters").fetchone()[0]
    total_verses = conn.execute("SELECT COUNT(*) FROM verses").fetchone()[0]

    print(f"\n  Total books:    {total_books}")
    print(f"  Total chapters: {total_chapters}")
    print(f"  Total verses:   {total_verses}")
    print(f"  Errors found:   {errors}")
    return errors


def main():
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")

    create_schema(conn)

    total_verses = 0

    print("=== LOADING BOOKS ===")
    for book_id, (book_code, book_name, book_name_en, testament, book_order) in enumerate(BOOKS, start=1):
        csv_file = os.path.join(CSV_DIR, f"{book_code}.csv")
        if not os.path.exists(csv_file):
            raise FileNotFoundError(f"Missing CSV: {csv_file}")

        rows = load_csv(csv_file)
        n_chapters = insert_book(
            conn, book_id, book_code, book_name, book_name_en,
            testament, book_order, rows
        )
        print(f"  [{book_order:2d}] {book_code:<6} {book_name_en:<30} {n_chapters:2} ch  {len(rows):4} vv")
        total_verses += len(rows)

    # Metadata
    metadata = [
        ("version_code",  "RP2018"),
        ("version_name",  "Byzantine Robinson-Pierpont 2018"),
        ("source",        "Byzantine Majority Text (Robinson-Pierpont 2018)"),
        ("variant_type",  "no-variants"),
        ("language",      "Greek (Unicode)"),
        ("testament",     "New Testament"),
        ("total_books",   str(len(BOOKS))),
        ("total_verses",  str(total_verses)),
        ("created_at",    datetime.utcnow().isoformat() + "Z"),
    ]
    conn.executemany("INSERT INTO metadata (key, value) VALUES (?, ?)", metadata)

    conn.commit()

    errors = verify_database(conn)
    conn.close()

    if errors:
        raise RuntimeError(f"Database verification failed with {errors} error(s).")

    size_kb = os.path.getsize(DB_PATH) / 1024
    print(f"\nDatabase created: {DB_PATH}  ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
