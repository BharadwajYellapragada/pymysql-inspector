#!/usr/bin/env python3
"""Inspect MySQL schemas: list tables, describe columns, row counts, run quick queries."""

import argparse
import sys
import json
import os

import pymysql
import pymysql.cursors


def connect(args) -> pymysql.Connection:
    return pymysql.connect(
        host=args.host,
        port=args.port,
        user=args.user,
        password=args.password or os.environ.get("MYSQL_PASSWORD", ""),
        database=args.database if args.database else None,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
    )


def cmd_databases(conn, args):
    with conn.cursor() as cur:
        cur.execute("SHOW DATABASES")
        for row in cur.fetchall():
            print(list(row.values())[0])


def cmd_tables(conn, args):
    with conn.cursor() as cur:
        cur.execute("SHOW TABLES")
        for row in cur.fetchall():
            print(list(row.values())[0])


def cmd_describe(conn, args):
    with conn.cursor() as cur:
        cur.execute(f"DESCRIBE `{args.table}`")
        rows = cur.fetchall()
    if args.json:
        print(json.dumps(rows, default=str, indent=2))
    else:
        fmt = "{:<30} {:<20} {:<8} {:<8} {:<15} {}"
        print(fmt.format("Field", "Type", "Null", "Key", "Default", "Extra"))
        print("-" * 90)
        for r in rows:
            print(fmt.format(
                r.get("Field", ""), r.get("Type", ""), r.get("Null", ""),
                r.get("Key", ""), str(r.get("Default", "")), r.get("Extra", "")
            ))


def cmd_count(conn, args):
    with conn.cursor() as cur:
        if args.table:
            cur.execute(f"SELECT COUNT(*) AS cnt FROM `{args.table}`")
            print(cur.fetchone()["cnt"])
        else:
            cur.execute("SHOW TABLES")
            tables = [list(r.values())[0] for r in cur.fetchall()]
            fmt = "{:<40} {:>12}"
            print(fmt.format("Table", "Rows"))
            print("-" * 54)
            for t in tables:
                cur.execute(f"SELECT COUNT(*) AS cnt FROM `{t}`")
                cnt = cur.fetchone()["cnt"]
                print(fmt.format(t, cnt))


def cmd_query(conn, args):
    with conn.cursor() as cur:
        cur.execute(args.sql)
        rows = cur.fetchall()
    if args.json:
        print(json.dumps(rows, default=str, indent=2))
    else:
        if not rows:
            print("(no rows)")
            return
        keys = list(rows[0].keys())
        widths = [max(len(k), max(len(str(r.get(k, ""))) for r in rows)) for k in keys]
        fmt = "  ".join(f"{{:<{w}}}" for w in widths)
        print(fmt.format(*keys))
        print("-" * (sum(widths) + 2 * (len(keys) - 1)))
        for r in rows:
            print(fmt.format(*[str(r.get(k, "")) for k in keys]))


def cmd_summary(conn, args):
    with conn.cursor() as cur:
        cur.execute("SHOW TABLES")
        tables = [list(r.values())[0] for r in cur.fetchall()]
        summary = []
        for t in tables:
            cur.execute(f"SELECT COUNT(*) AS cnt FROM `{t}`")
            cnt = cur.fetchone()["cnt"]
            cur.execute(f"DESCRIBE `{t}`")
            cols = cur.fetchall()
            summary.append({"table": t, "rows": cnt, "columns": len(cols)})
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        fmt = "{:<40} {:>8} {:>8}"
        print(fmt.format("Table", "Rows", "Cols"))
        print("-" * 60)
        for s in summary:
            print(fmt.format(s["table"], s["rows"], s["columns"]))


def main():
    parser = argparse.ArgumentParser(description="MySQL schema inspector")
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", type=int, default=3306)
    parser.add_argument("--user", required=True)
    parser.add_argument("--password", default=None, help="Or set MYSQL_PASSWORD env var")
    parser.add_argument("--database", "-d", default=None)
    parser.add_argument("--json", action="store_true", help="Output as JSON")

    sub = parser.add_subparsers(dest="command")

    sub.add_parser("databases", help="List all databases")
    sub.add_parser("tables", help="List tables in database")

    p_desc = sub.add_parser("describe", help="Describe a table's columns")
    p_desc.add_argument("table")

    p_count = sub.add_parser("count", help="Row count (all tables or one)")
    p_count.add_argument("table", nargs="?", default=None)

    p_query = sub.add_parser("query", help="Run a SQL query")
    p_query.add_argument("sql")

    sub.add_parser("summary", help="Table summary: name, row count, column count")

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(1)

    conn = connect(args)
    dispatch = {
        "databases": cmd_databases,
        "tables": cmd_tables,
        "describe": cmd_describe,
        "count": cmd_count,
        "query": cmd_query,
        "summary": cmd_summary,
    }
    dispatch[args.command](conn, args)
    conn.close()


if __name__ == "__main__":
    main()
