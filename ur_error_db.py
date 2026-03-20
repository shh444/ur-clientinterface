from __future__ import annotations

import argparse
import json
import re
import sqlite3
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Iterator


SECTION_HEADER_RE = re.compile(r'^(\d+\.\d+)\.\s+(C\d+)\s+(.+?)$')
VARIANT_RE = re.compile(r'^(C\d+A\d+)\s+(.+?)$')
IGNORE_LINE_PATTERNS = [
    re.compile(r'^Copyright © '),
    re.compile(r'^All Robots$'),
    re.compile(r'^Error Codes Directory$'),
    re.compile(r'^All Robots Error Codes Directory$'),
    re.compile(r'^Error Codes Directory All Robots$'),
    re.compile(r'^Software Name:'),
    re.compile(r'^Software Version:'),
    re.compile(r'^Document Version:'),
]


@dataclass
class Variant:
    code: str
    description: str


@dataclass
class Batch:
    variants: list[Variant] = field(default_factory=list)
    explanation_parts: list[str] = field(default_factory=list)
    suggestion_parts: list[str] = field(default_factory=list)
    pages: set[int] = field(default_factory=set)

    @property
    def explanation(self) -> str | None:
        value = ' '.join(self.explanation_parts).strip()
        return value or None

    @property
    def suggestion(self) -> str | None:
        value = ' '.join(self.suggestion_parts).strip()
        return value or None


@dataclass
class Section:
    section_no: str
    group_code: str
    title: str
    page_start: int
    pages: set[int] = field(default_factory=set)
    default_explanation_parts: list[str] = field(default_factory=list)
    default_suggestion_parts: list[str] = field(default_factory=list)
    batches: list[Batch] = field(default_factory=list)

    @property
    def page_end(self) -> int:
        return max(self.pages) if self.pages else self.page_start

    @property
    def default_explanation(self) -> str | None:
        value = ' '.join(self.default_explanation_parts).strip()
        return value or None

    @property
    def default_suggestion(self) -> str | None:
        value = ' '.join(self.default_suggestion_parts).strip()
        return value or None


def _clean_line(line: str) -> str:
    line = line.replace('\u00a0', ' ')
    line = line.strip()
    line = re.sub(r'\s+', ' ', line)
    return line


def _iter_pdf_lines(pdf_path: Path, start_page: int = 12) -> Iterator[tuple[int, str]]:
    text = subprocess.check_output([
        'pdftotext',
        '-layout',
        str(pdf_path),
        '-',
    ], text=True)
    pages = text.split('\f')
    for page_no, page_text in enumerate(pages[start_page - 1 :], start=start_page):
        if not page_text.strip():
            continue
        for raw in page_text.splitlines():
            line = _clean_line(raw)
            if not line:
                continue
            if any(pattern.match(line) for pattern in IGNORE_LINE_PATTERNS):
                continue
            yield page_no, line


def parse_error_code_pdf(pdf_path: str | Path, start_page: int = 12) -> list[Section]:
    pdf_path = Path(pdf_path)
    sections: list[Section] = []
    current_section: Section | None = None
    current_batch: Batch | None = None
    current_mode: str | None = None
    last_item: str | None = None

    def flush_batch() -> None:
        nonlocal current_batch
        if current_section and current_batch and current_batch.variants:
            current_section.batches.append(current_batch)
        current_batch = None

    def flush_section() -> None:
        nonlocal current_section, current_mode, last_item
        if current_section is not None:
            flush_batch()
            sections.append(current_section)
        current_section = None
        current_mode = None
        last_item = None

    for page_no, line in _iter_pdf_lines(pdf_path, start_page=start_page):
        match = SECTION_HEADER_RE.match(line)
        if match:
            flush_section()
            section_no, group_code, title = match.groups()
            current_section = Section(
                section_no=section_no,
                group_code=group_code,
                title=title.strip(),
                page_start=page_no,
                pages={page_no},
            )
            last_item = 'section_header'
            continue

        if current_section is None:
            continue

        current_section.pages.add(page_no)

        if line == 'EXPLANATION':
            current_mode = 'EXPLANATION'
            last_item = 'label'
            continue
        if line == 'SUGGESTION':
            current_mode = 'SUGGESTION'
            last_item = 'label'
            continue
        if line.startswith('If you unable to resolve the issue'):
            current_mode = None
            last_item = 'contact'
            continue

        variant_match = VARIANT_RE.match(line)
        if variant_match:
            code, description = variant_match.groups()
            if current_batch and current_batch.variants and (
                current_batch.explanation_parts or current_batch.suggestion_parts
            ):
                flush_batch()
            if current_batch is None:
                current_batch = Batch(variants=[Variant(code=code, description=description.strip())], pages={page_no})
            else:
                current_batch.variants.append(Variant(code=code, description=description.strip()))
                current_batch.pages.add(page_no)
            current_mode = None
            last_item = 'variant'
            continue

        if last_item == 'section_header' and current_mode is None:
            current_section.title += ' ' + line
            last_item = 'section_header'
            continue

        if last_item == 'variant' and current_mode is None and current_batch and current_batch.variants:
            current_batch.variants[-1].description += ' ' + line
            continue

        if current_mode == 'EXPLANATION':
            if current_batch and current_batch.variants:
                current_batch.explanation_parts.append(line)
                current_batch.pages.add(page_no)
            else:
                current_section.default_explanation_parts.append(line)
            last_item = 'explanation'
            continue

        if current_mode == 'SUGGESTION':
            if current_batch and current_batch.variants:
                current_batch.suggestion_parts.append(line)
                current_batch.pages.add(page_no)
            else:
                current_section.default_suggestion_parts.append(line)
            last_item = 'suggestion'
            continue

        if last_item == 'explanation':
            if current_batch and current_batch.variants:
                current_batch.explanation_parts.append(line)
            else:
                current_section.default_explanation_parts.append(line)
            continue
        if last_item == 'suggestion':
            if current_batch and current_batch.variants:
                current_batch.suggestion_parts.append(line)
            else:
                current_section.default_suggestion_parts.append(line)
            continue

        last_item = 'other'

    flush_section()
    return sections


def _create_schema(con: sqlite3.Connection) -> None:
    con.executescript(
        """
        PRAGMA journal_mode=WAL;
        PRAGMA foreign_keys=ON;

        DROP VIEW IF EXISTS error_codes_resolved;
        DROP TABLE IF EXISTS meta;
        DROP TABLE IF EXISTS source_documents;
        DROP TABLE IF EXISTS error_code_groups;
        DROP TABLE IF EXISTS error_codes;
        DROP TABLE IF EXISTS observed_events;
        DROP TABLE IF EXISTS observed_code_summary;
        DROP TABLE IF EXISTS error_code_search;

        CREATE TABLE source_documents (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            version TEXT,
            source_url TEXT,
            local_path TEXT,
            notes TEXT
        );

        CREATE TABLE meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        CREATE TABLE error_code_groups (
            group_code TEXT PRIMARY KEY,
            section_no TEXT NOT NULL,
            title TEXT NOT NULL,
            page_start INTEGER NOT NULL,
            page_end INTEGER NOT NULL,
            default_explanation TEXT,
            default_suggestion TEXT,
            source_document_id INTEGER NOT NULL REFERENCES source_documents(id)
        );

        CREATE TABLE error_codes (
            code TEXT PRIMARY KEY,
            group_code TEXT NOT NULL REFERENCES error_code_groups(group_code),
            description TEXT NOT NULL,
            page_start INTEGER NOT NULL,
            page_end INTEGER NOT NULL,
            explanation TEXT,
            suggestion TEXT,
            is_group_entry INTEGER NOT NULL CHECK (is_group_entry IN (0,1)),
            source_document_id INTEGER NOT NULL REFERENCES source_documents(id)
        );

        CREATE VIEW error_codes_resolved AS
        SELECT
            c.code,
            c.group_code,
            c.description,
            COALESCE(c.explanation, g.default_explanation) AS explanation,
            COALESCE(c.suggestion, g.default_suggestion) AS suggestion,
            c.page_start,
            c.page_end,
            c.is_group_entry,
            g.title AS group_title,
            g.section_no
        FROM error_codes c
        JOIN error_code_groups g ON g.group_code = c.group_code;

        CREATE VIRTUAL TABLE error_code_search USING fts5(
            code,
            group_code,
            description,
            explanation,
            suggestion,
            group_title,
            content=''
        );

        CREATE TABLE observed_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            observed_at TEXT NOT NULL,
            code TEXT NOT NULL,
            category TEXT,
            source_name TEXT,
            title TEXT,
            text TEXT,
            raw_json TEXT NOT NULL
        );

        CREATE TABLE observed_code_summary (
            code TEXT PRIMARY KEY,
            seen_count INTEGER NOT NULL,
            first_seen TEXT NOT NULL,
            last_seen TEXT NOT NULL
        );
        """
    )


def build_database(
    pdf_path: str | Path,
    sqlite_path: str | Path,
    *,
    source_url: str,
    source_name: str = 'UR All Robots Error Codes Directory',
    version: str = '2025',
    observed_messages_path: str | Path | None = None,
) -> Path:
    pdf_path = Path(pdf_path)
    sqlite_path = Path(sqlite_path)
    sqlite_path.parent.mkdir(parents=True, exist_ok=True)
    sections = parse_error_code_pdf(pdf_path)

    con = sqlite3.connect(sqlite_path)
    con.row_factory = sqlite3.Row
    _create_schema(con)

    con.execute(
        'INSERT INTO source_documents(id, name, version, source_url, local_path, notes) VALUES (1, ?, ?, ?, ?, ?)',
        (
            source_name,
            version,
            source_url,
            str(pdf_path),
            'Parsed from the official Universal Robots ErrorCodes.pdf directory.',
        ),
    )

    for section in sections:
        con.execute(
            '''
            INSERT INTO error_code_groups(
                group_code, section_no, title, page_start, page_end,
                default_explanation, default_suggestion, source_document_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 1)
            ''',
            (
                section.group_code,
                section.section_no,
                section.title,
                section.page_start,
                section.page_end,
                section.default_explanation,
                section.default_suggestion,
            ),
        )
        con.execute(
            '''
            INSERT INTO error_codes(
                code, group_code, description, page_start, page_end,
                explanation, suggestion, is_group_entry, source_document_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 1, 1)
            ''',
            (
                section.group_code,
                section.group_code,
                section.title,
                section.page_start,
                section.page_end,
                section.default_explanation,
                section.default_suggestion,
            ),
        )
        for batch in section.batches:
            page_start = min(batch.pages) if batch.pages else section.page_start
            page_end = max(batch.pages) if batch.pages else section.page_end
            for variant in batch.variants:
                con.execute(
                    '''
                    INSERT INTO error_codes(
                        code, group_code, description, page_start, page_end,
                        explanation, suggestion, is_group_entry, source_document_id
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, 1)
                    ''',
                    (
                        variant.code,
                        section.group_code,
                        variant.description,
                        page_start,
                        page_end,
                        batch.explanation,
                        batch.suggestion,
                    ),
                )

    con.execute(
        '''
        INSERT INTO meta(key, value) VALUES
        ('group_count', ?),
        ('code_count', (SELECT CAST(COUNT(*) AS TEXT) FROM error_codes)),
        ('source_pdf', ?),
        ('source_url', ?)
        ''',
        (str(len(sections)), str(pdf_path), source_url),
    )

    con.execute(
        '''
        INSERT INTO error_code_search(rowid, code, group_code, description, explanation, suggestion, group_title)
        SELECT
            row_number() OVER (ORDER BY code),
            code,
            group_code,
            description,
            COALESCE(explanation, ''),
            COALESCE(suggestion, ''),
            group_title
        FROM error_codes_resolved
        ORDER BY code
        '''
    )

    if observed_messages_path is not None:
        import_observed_messages(con, observed_messages_path)

    con.commit()
    con.close()
    return sqlite_path


def import_observed_messages(con: sqlite3.Connection, observed_messages_path: str | Path) -> None:
    observed_messages_path = Path(observed_messages_path)
    messages = json.loads(observed_messages_path.read_text(encoding='utf-8'))
    rows: list[tuple[str, str, str | None, str | None, str | None, str | None, str]] = []
    for message in messages:
        code = message.get('detected_error_code') or message.get('formatted_error_code')
        if not code:
            continue
        rows.append(
            (
                message.get('received_at') or '',
                code,
                message.get('category'),
                message.get('source_name'),
                message.get('title'),
                message.get('text'),
                json.dumps(message, ensure_ascii=False),
            )
        )
    if not rows:
        return
    con.executemany(
        '''
        INSERT INTO observed_events(
            observed_at, code, category, source_name, title, text, raw_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        ''',
        rows,
    )
    con.execute(
        '''
        INSERT INTO observed_code_summary(code, seen_count, first_seen, last_seen)
        SELECT code, COUNT(*), MIN(observed_at), MAX(observed_at)
        FROM observed_events
        GROUP BY code
        ORDER BY code
        '''
    )


class ErrorCodeDB:
    def __init__(self, sqlite_path: str | Path):
        self.sqlite_path = Path(sqlite_path)
        self.con = sqlite3.connect(self.sqlite_path)
        self.con.row_factory = sqlite3.Row

    def close(self) -> None:
        self.con.close()

    def __enter__(self) -> 'ErrorCodeDB':
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def lookup(self, code: str) -> dict[str, Any] | None:
        code = code.strip().upper()
        row = self.con.execute(
            'SELECT * FROM error_codes_resolved WHERE code = ?',
            (code,),
        ).fetchone()
        return dict(row) if row else None

    def search(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        rows = self.con.execute(
            '''
            SELECT ec.*
            FROM error_code_search fts
            JOIN error_codes_resolved ec ON ec.code = fts.code
            WHERE error_code_search MATCH ?
            LIMIT ?
            ''',
            (query, limit),
        ).fetchall()
        return [dict(row) for row in rows]

    def observed(self) -> list[dict[str, Any]]:
        rows = self.con.execute(
            'SELECT * FROM observed_code_summary ORDER BY seen_count DESC, code ASC'
        ).fetchall()
        return [dict(row) for row in rows]


def _cmd_build(args: argparse.Namespace) -> int:
    build_database(
        pdf_path=args.pdf,
        sqlite_path=args.sqlite,
        source_url=args.source_url,
        source_name=args.source_name,
        version=args.version,
        observed_messages_path=args.observed_messages,
    )
    print(f'Built SQLite database: {args.sqlite}')
    return 0


def _cmd_lookup(args: argparse.Namespace) -> int:
    with ErrorCodeDB(args.sqlite) as db:
        result = db.lookup(args.code)
    if result is None:
        print(f'Code not found: {args.code}')
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def _cmd_search(args: argparse.Namespace) -> int:
    with ErrorCodeDB(args.sqlite) as db:
        results = db.search(args.query, limit=args.limit)
    print(json.dumps(results, indent=2, ensure_ascii=False))
    return 0


def _cmd_observed(args: argparse.Namespace) -> int:
    with ErrorCodeDB(args.sqlite) as db:
        results = db.observed()
    print(json.dumps(results, indent=2, ensure_ascii=False))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='Build and query a UR error code SQLite database.')
    subparsers = parser.add_subparsers(dest='command', required=True)

    build_parser = subparsers.add_parser('build', help='Parse ErrorCodes.pdf and build SQLite DB.')
    build_parser.add_argument('--pdf', required=True, help='Path to ErrorCodes.pdf')
    build_parser.add_argument('--sqlite', required=True, help='Output SQLite path')
    build_parser.add_argument(
        '--source-url',
        default='https://www.universal-robots.com/manuals/EN/PDF/Shared/ErrorCodes/ErrorCodes.pdf',
    )
    build_parser.add_argument('--source-name', default='UR All Robots Error Codes Directory')
    build_parser.add_argument('--version', default='2025')
    build_parser.add_argument('--observed-messages', help='Optional messages.json from debug bundle')
    build_parser.set_defaults(func=_cmd_build)

    lookup_parser = subparsers.add_parser('lookup', help='Lookup one error code.')
    lookup_parser.add_argument('--sqlite', required=True)
    lookup_parser.add_argument('code')
    lookup_parser.set_defaults(func=_cmd_lookup)

    search_parser = subparsers.add_parser('search', help='Full-text search in the DB.')
    search_parser.add_argument('--sqlite', required=True)
    search_parser.add_argument('query')
    search_parser.add_argument('--limit', type=int, default=10)
    search_parser.set_defaults(func=_cmd_search)

    observed_parser = subparsers.add_parser('observed', help='Show observed code summary from debug bundle.')
    observed_parser.add_argument('--sqlite', required=True)
    observed_parser.set_defaults(func=_cmd_observed)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == '__main__':
    raise SystemExit(main())
