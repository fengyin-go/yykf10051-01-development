"""Durable module records; a write transaction holds its snapshot through validation."""

from contextlib import closing, contextmanager
from contextvars import ContextVar
import json
import os
from pathlib import Path
import sqlite3

from app.seed import SEED_ROWS


class Store:
    def __init__(self):
        self.path = Path(os.environ.get("WORKBENCH_DB", "runtime/workbench.sqlite3"))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.active = ContextVar("workbench_transaction", default=None)
        self.init_schema()

    def init_schema(self):
        """建表并写入示例集合；更换数据库文件后可再次调用。"""
        with closing(self.connect()) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS modules (name TEXT PRIMARY KEY, records TEXT NOT NULL)"
            )
            db.executemany(
                "INSERT OR IGNORE INTO modules VALUES (?,?)",
                [
                    (name, json.dumps(rows, ensure_ascii=False))
                    for name, rows in SEED_ROWS.items()
                ],
            )

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    @contextmanager
    def edit(self, module):
        with self.edit_modules(module) as records:
            yield records

    @contextmanager
    def edit_modules(self, *modules):
        """跨模块事务：一次写入要同时改多个集合（如领办与待派工清单）。

        事务期间各模块拿到同一份可变记录，统一在提交时落库，保证并发领办
        的校验与写入基于同一快照，不会把同一段尚待处置桩号发两次。
        """
        names = list(modules)
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            snapshots = {name: self.read(db, name) for name in names}
            token = self.active.set((db, names, snapshots))
            try:
                yield snapshots if len(names) != 1 else snapshots[names[0]]
                db.executemany(
                    "UPDATE modules SET records=? WHERE name=?",
                    [
                        (json.dumps(records, ensure_ascii=False), name)
                        for name, records in snapshots.items()
                    ],
                )
            finally:
                self.active.reset(token)

    def ensure_collection(self, name):
        """为没有示例数据的领域对象建空集合（施工区看板等）。"""
        with closing(self.connect()) as db, db:
            db.execute("INSERT OR IGNORE INTO modules VALUES (?,?)", (name, "[]"))

    @staticmethod
    def read(db, module):
        row = db.execute(
            "SELECT records FROM modules WHERE name=?", (module,)
        ).fetchone()
        return json.loads(row[0]) if row else []

    def module_names(self):
        return sorted(SEED_ROWS)

    def rows(self, module):
        active = self.active.get()
        if active:
            db, current, records = active
            if isinstance(current, str):
                return records if module == current else self.read(db, module)
            if module in current:
                return records[module]
            return self.read(db, module)
        with closing(self.connect()) as db:
            return self.read(db, module)

    def find(self, module, entry_id):
        return next((row for row in self.rows(module) if row["id"] == entry_id), None)

    def overview(self):
        with closing(self.connect()) as db:
            modules = []
            # 只汇总业务模块，施工区看板等内部集合不进运营概览。
            for key, encoded in db.execute(
                "SELECT name, records FROM modules ORDER BY name"
            ):
                if key not in SEED_ROWS:
                    continue
                rows = json.loads(encoded)
                modules.append(
                    dict(
                        name=key,
                        created=len(rows),
                        pending=sum(bool(r.get("pending")) for r in rows),
                        abnormal=sum(bool(r.get("abnormal")) for r in rows),
                    )
                )
        cards = [{"label": "业务模块", "value": len(modules)}]
        for field, label in [
            ("created", "记录总数"),
            ("pending", "待处理"),
            ("abnormal", "异常量"),
        ]:
            cards.append({"label": label, "value": sum(row[field] for row in modules)})
        return {"cards": cards, "modules": modules}


store = Store()
