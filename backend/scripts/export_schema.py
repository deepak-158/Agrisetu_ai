"""Regenerate database/schema.sql (PostgreSQL DDL) from the ORM models.   cd backend && python scripts/export_schema.py"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(HERE, "..", "..", "ml", "src"))

from sqlalchemy.dialects import postgresql  # noqa: E402
from sqlalchemy.schema import CreateIndex, CreateTable  # noqa: E402

import app.models  # noqa: E402,F401
from app.db import Base  # noqa: E402

out = ["-- AgriSetu AI - PostgreSQL schema (generated from backend/app/models.py; do not edit by hand)",
       "-- Regenerate: cd backend && python scripts/export_schema.py", ""]
d = postgresql.dialect()
for t in Base.metadata.sorted_tables:
    out.append(str(CreateTable(t).compile(dialect=d)).strip() + ";")
    for ix in sorted(t.indexes, key=lambda i: i.name):
        out.append(str(CreateIndex(ix).compile(dialect=d)).strip() + ";")
    out.append("")
path = os.path.join(HERE, "..", "..", "database", "schema.sql")
with open(path, "w") as f:
    f.write("\n".join(out))
print("wrote", os.path.abspath(path))
