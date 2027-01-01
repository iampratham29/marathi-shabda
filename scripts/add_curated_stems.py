"""
Add hand-checked base words to dictionary.db and drop tables that do not belong.

Reads data/curated/godwa_stems.csv (devanagari, pos, gender). Words already in
the dictionary get their word type and gender; missing words are added with a
meaning only when data/processed has one. Safe to run again.

    python scripts/add_curated_stems.py [--db PATH] [--sql PATH]
"""

import argparse
import csv
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).parent.parent
SOURCE = "godwa_stems"
KEEP_TABLES = {"MarathiEnglish", "EnglishMarathi"}


def load_meanings() -> dict:
    """Meanings already collected in the repository, by word."""
    meanings: dict = {}
    for path in sorted((ROOT / "data" / "processed").glob("*.json")):
        for entry in json.loads(path.read_text(encoding="utf-8")):
            if entry.get("meaning2"):
                meanings.setdefault(entry["devanagari"], (entry["meaning2"], entry.get("source")))
    return meanings


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=ROOT / "src/marathi_shabda/data/dictionary.db")
    parser.add_argument("--sql", default=ROOT / "data/marathi_dictionary.sql")
    args = parser.parse_args()

    meanings = load_meanings()
    with open(ROOT / "data/curated/godwa_stems.csv", encoding="utf-8", newline="") as f:
        stems = list(csv.DictReader(f))

    conn = sqlite3.connect(args.db)
    # Overwrite deleted content, so dropped rows cannot be recovered from the file.
    conn.execute("PRAGMA secure_delete = ON")
    columns = {row[1] for row in conn.execute("PRAGMA table_info(MarathiEnglish)")}
    if "gender" not in columns:
        conn.execute("ALTER TABLE MarathiEnglish ADD COLUMN gender TEXT")
    if "verified" not in columns:
        conn.execute("ALTER TABLE MarathiEnglish ADD COLUMN verified INTEGER DEFAULT 0")

    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
    dropped = [t for t in tables if t not in KEEP_TABLES and not t.startswith("sqlite_")]
    for table in dropped:
        conn.execute(f'DROP TABLE "{table}"')

    updated = added = with_meaning = 0
    for stem in stems:
        word, pos, gender = stem["devanagari"], stem["pos"], stem["gender"]
        cursor = conn.execute(
            "UPDATE MarathiEnglish SET pos = ?, gender = ?, verified = 1 "
            "WHERE TRIM(Meaning1) = ? AND (pos IS NULL OR pos IN ('unknown', ?))",
            (pos, gender or None, word, pos),
        )
        if cursor.rowcount:
            updated += 1
            continue
        exists = conn.execute(
            "SELECT 1 FROM MarathiEnglish WHERE TRIM(Meaning1) = ?", (word,)
        ).fetchone()
        if exists:  # listed under another word type: keep that and add ours
            meaning, source = None, SOURCE
        else:
            meaning, source = meanings.get(word, (None, SOURCE))
            added += 1
            with_meaning += bool(meaning)
        conn.execute(
            "INSERT INTO MarathiEnglish "
            "(Key, Meaning1, Meaning2, devanagari, pos, source, is_stem, gender, verified) "
            "VALUES (NULL, ?, ?, ?, ?, ?, 1, ?, 1)",
            (word, meaning, word, pos, source, gender or None),
        )
    conn.commit()
    conn.execute("VACUUM")

    with open(args.sql, "w", encoding="utf-8", newline="\n") as f:
        for line in conn.iterdump():
            f.write(f"{line}\n")
    conn.close()
    print(f"Added {added} words ({with_meaning} with a meaning), updated {updated}")
    print(f"Dropped tables: {dropped or 'none'}")


if __name__ == "__main__":
    main()
