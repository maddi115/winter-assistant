"""Opens, writes and queries the graph file (LadybugDB, the maintained Kuzu fork).

  pip install ladybug

The graph is generated from your evidence, so rebuilding it is safe:
tools/graph_build.py writes a fresh file next to the old one, then swaps it in.
Your evidence, chats and cabinet are only ever READ.
"""
import json
import os
import shutil
from typing import Any, Dict, List

import numpy as np
import pandas as pd

from graph_memory.graph_schema import NODES, RELS, COLUMNS, REL_COLUMNS

VECTORS = "graph_fact_vectors.npy"
META = "graph_meta.json"


def _lb():
    import ladybug as lb
    return lb


class GraphStore:
    def __init__(self, path: str, read_only: bool = False):
        self.path = os.path.expanduser(path)
        lb = _lb()
        if read_only:
            self.db = lb.Database(self.path, read_only=True)
        else:
            os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
            self.db = lb.Database(self.path)
        self.conn = lb.Connection(self.db)

    @property
    def folder(self) -> str:
        return os.path.dirname(self.path) or "."

    # ---------- writing ----------
    def create_schema(self):
        for name, spec in NODES.items():
            self.conn.execute(f"CREATE NODE TABLE IF NOT EXISTS {name}({spec})")
        for name, spec in RELS.items():
            self.conn.execute(f"CREATE REL TABLE IF NOT EXISTS {name}({spec})")

    def write(self, graph: Dict[str, Any]):
        """graph = {"nodes": {table: [rows]}, "rels": {table: [(from, to, {props})]}}"""
        self.create_schema()
        for name in NODES:
            rows = graph["nodes"].get(name, [])
            if rows:
                df = pd.DataFrame(rows)[COLUMNS[name]]  # noqa: F841 (COPY reads it by name)
                self.conn.execute(f"COPY {name} FROM df")
        for name in RELS:
            rows = graph["rels"].get(name, [])
            if rows:
                cols = REL_COLUMNS[name]
                df = pd.DataFrame([{"from": a, "to": b, **{c: p.get(c) for c in cols}}
                                   for a, b, p in rows])  # noqa: F841
                self.conn.execute(f"COPY {name} FROM df")

    def save_extras(self, vectors: np.ndarray, meta: Dict):
        np.save(os.path.join(self.folder, VECTORS), vectors.astype(np.float32))
        with open(os.path.join(self.folder, META), "w") as f:
            json.dump(meta, f, indent=2)

    # ---------- reading ----------
    def rows(self, cypher: str, params: Dict = None) -> List[Dict]:
        res = self.conn.execute(cypher, params or {})
        return res.get_as_df().to_dict("records")

    def meta(self) -> Dict:
        p = os.path.join(self.folder, META)
        if not os.path.exists(p):
            return {}
        with open(p) as f:
            return json.load(f)

    def vectors(self):
        p = os.path.join(self.folder, VECTORS)
        return np.load(p) if os.path.exists(p) else None


def build_fresh(path: str, graph: Dict, vectors: np.ndarray, meta: Dict):
    """Write to <path>.building, then swap it in (the old graph stays until the new one is done)."""
    path = os.path.expanduser(path)
    tmp_dir = os.path.join(os.path.dirname(path) or ".", ".building")
    if os.path.isdir(tmp_dir):
        shutil.rmtree(tmp_dir)          # only ever our own half-built folder
    os.makedirs(tmp_dir)
    tmp_path = os.path.join(tmp_dir, os.path.basename(path))
    store = GraphStore(tmp_path)
    store.write(graph)
    store.save_extras(vectors, meta)
    del store
    folder = os.path.dirname(path) or "."
    os.makedirs(folder, exist_ok=True)
    base = os.path.basename(path)
    for name in os.listdir(folder):     # old graph file + its .wal (generated, safe to replace)
        if name.startswith(base) or name in (VECTORS, META):
            os.remove(os.path.join(folder, name))
    for name in os.listdir(tmp_dir):
        dst = os.path.join(folder, name)
        if os.path.isdir(dst):
            shutil.rmtree(dst)
        elif os.path.exists(dst):
            os.remove(dst)
        shutil.move(os.path.join(tmp_dir, name), dst)
    os.rmdir(tmp_dir)
