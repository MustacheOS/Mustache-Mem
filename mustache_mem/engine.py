"""mustache-mem engine.

Write: a fact has one canonical key, 3 to 5 aliases and one value, under one fact_id. Generic aliases are
blocked. A write replaces an old fact when (a) its key or one of its aliases already points to the old fact,
or exactly one old fact has the same one-word key ("phone number"; see _same_short_key), or (b) strict update merge: the full canonical key of exactly one old fact (owner word(s) and attribute word(s)) is in
the words of the new write near its value, the new key does not add words to that old key ("backup access code"
is another attribute), and the dense similarity of the two is >= merge_cos. Different
attributes of the same owner (for example "server IP" and "door PIN") do not merge, because the key words differ.
A replace gives the new value a new fact_id, tombstones the old fact (dead=1, replaced_by=new id), moves all its
aliases to the new fact and deletes its text-index row. A tombstoned fact is never read again.
Read: (1) fast path: exact lookup of the normalized candidate keys (O(1), SQLite primary key).
(2) fallback, only on a miss: dense (mustache-embed-1, static embeddings, CPU) and sparse (SQLite FTS5 BM25)
rankings, fused with RRF. 3 gates; if one fails, the read returns nothing:
  gate 1: drop common words from the query before scoring (stop list plus document frequency);
  gate 2: dense cosine of the top-1 fact >= tau;
  gate 3: margin: (c1 - c0) / (c2 - c0) >= margin, where c0 is the cosine floor of unrelated text.
On a pass, the read returns the top-k candidates (default 3) for the main model to check."""
from __future__ import annotations

import json
import os
import math
import re
import sqlite3
import time

import numpy as np

SCHEMA = 2
WORD = re.compile(r"[a-z0-9]+")
STOP = set("""a an the of for to in on at by with and or is are was were be been it its this that these those
what which who whom whose how when where why do does did can could would should will may might must shall
number value thing system please tell me my your our their his her them they you we i""".split())
GENERIC = set("""code codes pin pins password passcode key keys id number value server door access secret
lock combination digits digit unlock opens open main data info information""".split())


def words(s: str) -> list[str]:
    return WORD.findall(s.lower())


def norm_key(s: str) -> str:
    """Order-free normal form: 'Briselle access code' == 'access_code_briselle'."""
    return " ".join(sorted(set(w for w in words(s.replace("_", " ")) if w not in STOP)))


def drop_value(s: str, value: str) -> str:
    """The text s without the value in it, as full words only ("on" does not change "notification"). Case is ignored."""
    return " ".join(re.sub(r"(?<![^\W_])" + re.escape(value) + r"(?![^\W_])", " ", s, flags=re.I).split()) if value else s


def alias_ok(k: str) -> bool:
    w = k.split()
    return len(w) >= 2 and any(x not in GENERIC and not x.isdigit() for x in w)


BUNDLED_NAME = "mustache-embed-1"
BUNDLED_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "mustache-embed-1")
OLD_NAMES = {"minishlab/blink-8M"}    # the bundled model of versions 1.0.x: such a file is changed to the new model


class ModelDownloadError(RuntimeError):
    """The embedding model could not be loaded (a different model is downloaded from Hugging Face on the first run)."""


class Memory:
    def __init__(self, path: str = "mustache_mem.db", embed_model: str = BUNDLED_NAME, tau: float = 0.34,
                 margin: float = 1.5, c0: float = 0.15, rrf_k: int = 60, df_frac: float = 0.2,
                 merge_cos: float = 0.50, merge_window: int = 8):
        self.path = path
        self.db = sqlite3.connect(path, timeout=10.0)
        if path != ":memory:":
            self.db.execute("PRAGMA journal_mode=WAL")   # a reader does not stop a writer; a crash does not break the file
            self.db.execute("PRAGMA synchronous=NORMAL")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
            CREATE TABLE IF NOT EXISTS facts(id INTEGER PRIMARY KEY, key TEXT, value TEXT, text TEXT, updated REAL, vec BLOB);
            CREATE TABLE IF NOT EXISTS aliases(alias TEXT PRIMARY KEY, fact_id INTEGER);
            CREATE VIRTUAL TABLE IF NOT EXISTS fts USING fts5(body);
        """)
        cols = [r[1] for r in self.db.execute("PRAGMA table_info(facts)")]
        if "dead" not in cols:
            self.db.execute("ALTER TABLE facts ADD COLUMN dead INTEGER DEFAULT 0")
            self.db.execute("ALTER TABLE facts ADD COLUMN replaced_by INTEGER")
        self.embed_model, self._emb = embed_model, None
        # the stored vectors are correct for one embedding model only: keep its name in the file and check it
        r = self.db.execute("SELECT v FROM meta WHERE k='embed_model'").fetchone()
        if r is None:
            self.db.execute("INSERT INTO meta VALUES ('embed_model', ?), ('schema', ?)", (embed_model, str(SCHEMA)))
        elif r[0] != embed_model:
            if embed_model != BUNDLED_NAME or r[0] not in OLD_NAMES:
                raise ValueError(f"this memory file uses the embedding model {r[0]}, not {embed_model}")
            self._new_vectors()
        self.db.commit()
        self.merge_cos, self.merge_window = merge_cos, merge_window
        self.tau, self.margin, self.c0, self.rrf_k, self.df_frac = tau, margin, c0, rrf_k, df_frac
        self.last = {}

    # --- dense model (lazy, CPU) ---
    def _embed(self, texts: list[str]) -> np.ndarray:
        if self._emb is None:
            name = self.embed_model.rsplit("/", 1)[-1]
            if self.embed_model == BUNDLED_NAME:
                from .embedder import Embedder
                try:
                    self._emb = Embedder(BUNDLED_DIR)
                except Exception as e:  # a missing or damaged file
                    raise ModelDownloadError(f"Couldn't load the {name} model from the package. "
                                             "Install mustache-mem again.") from e
            else:
                try:
                    from model2vec import StaticModel
                except ImportError as e:
                    raise ModelDownloadError("A different embedding model needs the model2vec package. "
                                             "Run: pip install model2vec") from e
                try:
                    self._emb = StaticModel.from_pretrained(self.embed_model)
                except Exception as e:  # no network, proxy, missing repo, bad cache
                    raise ModelDownloadError(f"Couldn't download the {name} model from Hugging Face. "
                                             "Check your connection and run again.") from e
        v = np.asarray(self._emb.encode(texts), dtype=np.float32)
        return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-8)

    def _new_vectors(self) -> None:
        """Make the vectors of all live facts again with the current model (one time, for a file of version 1.0.x).
        The facts, the aliases and the history do not change. If a step fails, the file stays as it was."""
        rows = self.db.execute("SELECT f.id, f.value, t.body FROM facts f JOIN fts t ON t.rowid = f.id "
                               "WHERE f.dead=0").fetchall()
        for i in range(0, len(rows), 1000):
            part = rows[i:i + 1000]
            # the body of the text index is: text, key, aliases, value. The vector does not include the value.
            vecs = self._embed([b[:-len(v)].rstrip() if b.endswith(v) else b for _, v, b in part])
            self.db.executemany("UPDATE facts SET vec=? WHERE id=?", [(x.tobytes(), r[0]) for x, r in zip(vecs, part)])
        self.db.execute("UPDATE meta SET v=? WHERE k='embed_model'", (self.embed_model,))

    def close(self) -> None:
        self.db.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    # --- write ---
    def set(self, key: str, value: str, aliases: list[str] | None = None, text: str | None = None) -> int:
        value = str(value).strip()
        if not value:
            raise ValueError("the value is empty")
        # A model can put the value into the key ("Garrick access code 5678"). The value is not part of the name.
        # With the value in the key, an update has a new key, the old fact stays live, and the read sees both.
        key = drop_value(key, value) or key
        aliases = [a for a in (drop_value(x, value) for x in (aliases or [])) if a]
        cand = [norm_key(key)] + [norm_key(a) for a in (aliases or [])]
        cand = [k for k in dict.fromkeys(cand) if k and alias_ok(k)]
        if not cand:
            cand = [norm_key(key)] if norm_key(key) else []
        if not cand:
            raise ValueError("the key has no usable words")
        hit, how = None, None
        for k in cand:
            r = self.db.execute("SELECT fact_id FROM aliases WHERE alias=?", (k,)).fetchone()
            if r:
                hit, how = r[0], "alias"
                break
        body = " ".join([text or "", key, " ".join(aliases or []), value])
        vec = self._embed([" ".join([text or "", key, " ".join(aliases or [])])])[0]
        if hit is None:
            hit = self._same_short_key(key, cand)
            how = "key" if hit is not None else None
        if hit is None:
            hit = self._update_target(key, aliases or [], value, text or "")
            how = "merge" if hit is not None else None
        now = time.time()
        cur = self.db.execute("INSERT INTO facts(key, value, text, updated, vec, dead) VALUES (?,?,?,?,?,0)",
                              (key, value, text or "", now, vec.tobytes()))
        fid = cur.lastrowid
        if hit is not None:
            self.db.execute("UPDATE facts SET dead=1, replaced_by=? WHERE id=?", (fid, hit))
            self.db.execute("UPDATE aliases SET fact_id=? WHERE fact_id=?", (fid, hit))
            self.db.execute("DELETE FROM fts WHERE rowid=?", (hit,))
        self.db.execute("INSERT INTO fts(rowid, body) VALUES (?,?)", (fid, body))
        for k in cand:
            self.db.execute("INSERT OR REPLACE INTO aliases(alias, fact_id) VALUES (?,?)", (k, fid))
        self.db.commit()
        self.last_write = dict(fact_id=fid, replaced=hit, how=how)
        return fid

    def _near_value(self, text: str, value: str) -> list[str]:
        """The words of the text within merge_window words of the value (all words if the value is not in it)."""
        w = words(text)
        vw = words(value)
        pos = [i for i in range(len(w)) if vw and w[i:i + len(vw)] == vw]
        if not pos:
            return w
        n = self.merge_window
        return [x for p in pos for x in w[max(0, p - n):p + len(vw) + n]]

    def _same_short_key(self, key: str, cand: list[str]) -> int | None:
        """A key with one useful word ("phone number", "birthday") is not in the alias table if the fact also has
        longer aliases. Returns the one live fact with the same key, or None. If the old fact and the new write both
        have longer aliases and none agrees ("Rowan": access code, alarm code), they can be different attributes:
        do not replace."""
        def full(k: str) -> list[str]:       # stop words count: "phone number" is not "phone", "my birthday" is not "her birthday"
            return sorted(words(k.replace("_", " ")))

        nk = norm_key(key)
        if not nk or alias_ok(nk) or nk in GENERIC or nk.isdigit() or len(nk.split()) != 1:
            return None
        same = [r[0] for r in self.db.execute("SELECT id, key FROM facts WHERE dead=0") if full(r[1]) == full(key)]
        if len(same) != 1:
            return None                      # no old fact, or more than one: do not guess
        old = [r[0] for r in self.db.execute("SELECT alias FROM aliases WHERE fact_id=?", (same[0],))]
        return None if any(map(alias_ok, cand)) and any(map(alias_ok, old)) else same[0]

    def _update_target(self, key: str, aliases: list[str], value: str, text: str) -> int | None:
        """Strict update merge. Returns the one old fact that this write updates, or None."""
        near = self._near_value(text, value)
        have = set(words(key.replace("_", " "))) | set(near)
        hits = []
        for fid, okey, otext, oval in self.db.execute("SELECT id, key, text, value FROM facts WHERE dead=0"):
            kw = norm_key(okey).split()
            if not alias_ok(" ".join(kw)) or not set(kw) <= have:
                continue
            nk = set(norm_key(key).split())
            if set(kw) < nk:
                continue                     # the new key adds words ("backup access code"): another attribute
            if len(kw) < 3 and " ".join(kw) != norm_key(key):
                continue                     # a short old key ("rowan code") merges only on an equal key
            hits.append((fid, okey, otext, oval))
        if len(hits) != 1:
            return None                      # no old fact, or more than one: do not guess
        fid, okey, otext, oval = hits[0]
        a, b = self._embed([" ".join(self._near_value(otext, oval) + [okey]), " ".join(near)])
        return fid if float(a @ b) >= self.merge_cos else None

    def forget(self, key_or_id: str) -> bool:
        fid = int(key_or_id) if str(key_or_id).isdigit() else None
        if fid is None:
            r = self.db.execute("SELECT fact_id FROM aliases WHERE alias=?", (norm_key(key_or_id),)).fetchone()
            fid = r[0] if r else None
        if fid is None:
            return False
        self.db.execute("DELETE FROM aliases WHERE fact_id=?", (fid,))
        self.db.execute("DELETE FROM fts WHERE rowid=?", (fid,))
        for old in self.chain(fid):
            self.db.execute("DELETE FROM facts WHERE id=?", (old,))
        self.db.commit()
        return True

    # --- read ---
    def chain(self, fid: int) -> list[int]:
        """The fact_ids that this fact replaced, newest first (the update history)."""
        out = [fid]
        while True:
            r = self.db.execute("SELECT id FROM facts WHERE replaced_by=?", (out[-1],)).fetchone()
            if not r:
                return out
            out.append(r[0])

    def _fact(self, fid: int) -> dict:
        k, v, t, u = self.db.execute("SELECT key, value, text, updated FROM facts WHERE id=?", (fid,)).fetchone()
        return dict(fact_id=fid, key=k, value=v, text=t, updated=u)

    def get(self, query: str, keys: list[str] | None = None, top_k: int = 3) -> dict:
        t0 = time.perf_counter()
        for k in [norm_key(x) for x in (keys or [])] + [norm_key(query)]:
            if not k:
                continue
            r = self.db.execute("SELECT fact_id FROM aliases WHERE alias=?", (k,)).fetchone()
            if r:
                self.last = dict(path="alias", ms=(time.perf_counter() - t0) * 1e3)
                return dict(status="hit", path="alias", candidates=[self._fact(r[0])])
        n = self.db.execute("SELECT count(*) FROM facts WHERE dead=0").fetchone()[0]
        if n == 0:
            return dict(status="abstain", path="empty", candidates=[])
        # gate 1: drop stop words and words in more than df_frac of the facts
        qw = [w for w in dict.fromkeys(words(query + " " + " ".join(keys or []))) if w not in STOP]
        kept = []
        for w in qw:
            df = self.db.execute("SELECT count(*) FROM fts WHERE fts MATCH ?", (f'"{w}"',)).fetchone()[0]
            if df and df <= max(1, self.df_frac * n):
                kept.append(w)
        sparse = []
        if kept:
            sparse = [r[0] for r in self.db.execute(
                "SELECT rowid FROM fts WHERE fts MATCH ? ORDER BY bm25(fts) LIMIT 50", (" OR ".join(f'"{w}"' for w in kept),))]
        ids, vecs = [], []
        for fid, vb in self.db.execute("SELECT id, vec FROM facts WHERE dead=0"):
            ids.append(fid); vecs.append(np.frombuffer(vb, dtype=np.float32))
        qv = self._embed([" ".join([query] + list(keys or []))])[0]
        cos = np.stack(vecs) @ qv
        order = np.argsort(-cos)[:50]
        dense = [ids[i] for i in order]
        cmap = {ids[i]: float(cos[i]) for i in range(len(ids))}
        rrf: dict[int, float] = {}
        for lst in (dense, sparse):
            for r, fid in enumerate(lst):
                rrf[fid] = rrf.get(fid, 0.0) + 1.0 / (self.rrf_k + r + 1)
        fused = sorted(rrf, key=lambda f: -rrf[f])
        c1 = cmap[fused[0]]
        c2 = max([cmap[f] for f in fused[1:]] or [self.c0])
        ms = (time.perf_counter() - t0) * 1e3
        info = dict(c1=round(c1, 3), c2=round(c2, 3), kept=kept, ms=round(ms, 2))
        if c1 < self.tau:
            self.last = dict(path="gate2", **info)
            return dict(status="abstain", path="gate2", candidates=[], **info)
        if (c1 - self.c0) < self.margin * max(c2 - self.c0, 1e-6):
            self.last = dict(path="gate3", **info)
            return dict(status="abstain", path="gate3", candidates=[], **info)
        self.last = dict(path="fallback", **info)
        return dict(status="hit", path="fallback", candidates=[self._fact(f) for f in fused[:top_k]], **info)

    def dump(self) -> str:
        return json.dumps([self._fact(r[0]) for r in self.db.execute("SELECT id FROM facts WHERE dead=0")], indent=1)


NUMERIC = re.compile(r"\b\d{3,}\b")


def spans(text: str, window: int = 15, max_words: int = 40) -> list[str]:
    """Write-side splitter for raw text. Sentences with a 3+ digit number are candidates. A sentence longer than
    max_words is cut to the words within `window` of each number (near windows join), so that a fact inside a long
    run of other text gets a short span of its own."""
    out = []
    for s in re.split(r"(?<=[.!?])\s+", text):
        if not NUMERIC.search(s):
            continue
        w = s.split()
        if len(w) <= max_words:
            out.append(s.strip())
            continue
        idx = [i for i, x in enumerate(w) if NUMERIC.search(x)]
        lo, hi = None, None
        for i in idx:
            a, b = max(0, i - window), min(len(w), i + window + 1)
            if lo is not None and a <= hi:
                hi = b
                continue
            if lo is not None:
                out.append(" ".join(w[lo:hi]))
            lo, hi = a, b
        out.append(" ".join(w[lo:hi]))
    return out
