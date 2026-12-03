# -*- coding: utf-8 -*-
"""数据层：SQLite 单库"""
import sqlite3, json, os, threading, datetime

BASE = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(BASE, 'workshop.db')
_lock = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS project(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  client TEXT DEFAULT '',
  style TEXT DEFAULT '2D国漫赛璐璐',
  ratio TEXT DEFAULT '9:16',
  note TEXT DEFAULT '',
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS script(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  project_id INTEGER,
  episode INTEGER DEFAULT 1,
  title TEXT DEFAULT '',
  raw TEXT,
  chars INTEGER DEFAULT 0,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS asset(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  project_id INTEGER,
  type TEXT,
  name TEXT,
  aliases TEXT DEFAULT '',
  episodes TEXT DEFAULT '[]',
  recurring INTEGER DEFAULT 0,
  desc_zh TEXT DEFAULT '',
  negative TEXT DEFAULT '',
  style_lock TEXT DEFAULT '',
  ratio TEXT DEFAULT '',
  payload TEXT DEFAULT '{}',
  status TEXT DEFAULT 'ok',
  qa_report TEXT DEFAULT '[]',
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS prompt_run(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  project_id INTEGER,
  asset_id INTEGER,
  template_key TEXT,
  model TEXT,
  input_json TEXT,
  output_text TEXT,
  ms INTEGER DEFAULT 0,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS template(
  key TEXT PRIMARY KEY,
  title TEXT,
  category TEXT,
  output TEXT,
  vars TEXT,
  body TEXT,
  sort INTEGER DEFAULT 0,
  is_custom INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_asset_proj ON asset(project_id, type);
CREATE INDEX IF NOT EXISTS idx_run_proj ON prompt_run(project_id);
"""


def now():
    return datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def _conn():
    c = sqlite3.connect(DB_FILE, timeout=15)
    c.row_factory = sqlite3.Row
    return c


def init():
    with _lock:
        c = _conn()
        c.executescript(SCHEMA)
        c.commit()
        c.close()


def q(sql, args=()):
    with _lock:
        c = _conn()
        rows = [dict(r) for r in c.execute(sql, args).fetchall()]
        c.close()
        return rows


def q1(sql, args=()):
    r = q(sql, args)
    return r[0] if r else None


def x(sql, args=()):
    with _lock:
        c = _conn()
        cur = c.execute(sql, args)
        c.commit()
        rid = cur.lastrowid
        c.close()
        return rid


def xmany(pairs):
    with _lock:
        c = _conn()
        out = []
        for sql, args in pairs:
            cur = c.execute(sql, args)
            out.append(cur.lastrowid)
        c.commit()
        c.close()
        return out


# ---------- project ----------
def list_projects():
    return q("""SELECT p.*,
      (SELECT COUNT(*) FROM asset a WHERE a.project_id=p.id) AS asset_count,
      (SELECT COUNT(*) FROM script s WHERE s.project_id=p.id) AS script_count
      FROM project p ORDER BY p.id DESC""")


def get_project(pid):
    return q1("SELECT * FROM project WHERE id=?", (pid,))


def add_project(name, client='', style='2D国漫赛璐璐', ratio='9:16', note=''):
    return x("INSERT INTO project(name,client,style,ratio,note,created_at) VALUES(?,?,?,?,?,?)",
             (name, client, style, ratio, note, now()))


def upd_project(pid, **kw):
    allow = ('name', 'client', 'style', 'ratio', 'note')
    sets = [f"{k}=?" for k in kw if k in allow]
    args = [kw[k] for k in kw if k in allow]
    if not sets:
        return
    args.append(pid)
    x(f"UPDATE project SET {','.join(sets)} WHERE id=?", args)


def del_project(pid):
    with _lock:
        c = _conn()
        c.execute("DELETE FROM asset WHERE project_id=?", (pid,))
        c.execute("DELETE FROM script WHERE project_id=?", (pid,))
        c.execute("DELETE FROM prompt_run WHERE project_id=?", (pid,))
        c.execute("DELETE FROM project WHERE id=?", (pid,))
        c.commit()
        c.close()


# ---------- script ----------
def add_script(pid, raw, episode=1, title=''):
    return x("INSERT INTO script(project_id,episode,title,raw,chars,created_at) VALUES(?,?,?,?,?,?)",
             (pid, episode, title, raw, len(raw), now()))


def list_script(pid):
    return q("SELECT * FROM script WHERE project_id=? ORDER BY episode,id", (pid,))


def del_script(sid):
    x("DELETE FROM script WHERE id=?", (sid,))


# ---------- asset ----------
def add_asset(pid, a):
    return x("""INSERT INTO asset(project_id,type,name,aliases,episodes,recurring,desc_zh,
        negative,style_lock,ratio,payload,status,qa_report,created_at)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
             (pid, a.get('type', 'char'), a.get('name', ''), a.get('aliases', ''),
              json.dumps(a.get('episodes', []), ensure_ascii=False), 1 if a.get('recurring') else 0,
              a.get('desc_zh', ''), a.get('negative', ''), a.get('style_lock', ''), a.get('ratio', ''),
              json.dumps(a, ensure_ascii=False), a.get('status', 'ok'),
              json.dumps(a.get('qa_report', []), ensure_ascii=False), now()))


def list_assets(pid, atype=None):
    if atype:
        return q("SELECT * FROM asset WHERE project_id=? AND type=? ORDER BY id DESC", (pid, atype))
    return q("SELECT * FROM asset WHERE project_id=? ORDER BY type,id DESC", (pid,))


def get_asset(aid):
    return q1("SELECT * FROM asset WHERE id=?", (aid,))


def del_asset(aid):
    x("DELETE FROM asset WHERE id=?", (aid,))


def upd_asset(aid, **kw):
    allow = ('name', 'aliases', 'desc_zh', 'negative', 'style_lock', 'ratio', 'status', 'payload', 'qa_report', 'episodes')
    sets, args = [], []
    for k in kw:
        if k in allow:
            v = kw[k]
            if k in ('payload', 'qa_report', 'episodes') and not isinstance(v, str):
                v = json.dumps(v, ensure_ascii=False)
            sets.append(f"{k}=?")
            args.append(v)
    if not sets:
        return
    args.append(aid)
    x(f"UPDATE asset SET {','.join(sets)} WHERE id=?", args)


# ---------- prompt_run ----------
def add_run(pid, aid, key, model, inp, out, ms):
    return x("""INSERT INTO prompt_run(project_id,asset_id,template_key,model,input_json,output_text,ms,created_at)
                VALUES(?,?,?,?,?,?,?,?)""",
             (pid, aid, key, model, json.dumps(inp, ensure_ascii=False), out, ms, now()))


def list_runs(pid, limit=50):
    return q("SELECT id,project_id,asset_id,template_key,model,ms,created_at FROM prompt_run WHERE project_id=? ORDER BY id DESC LIMIT ?",
             (pid, limit))


def get_run(rid):
    return q1("SELECT * FROM prompt_run WHERE id=?", (rid,))


# ---------- template ----------
def upsert_template(t):
    x("""INSERT INTO template(key,title,category,output,vars,body,sort,is_custom)
         VALUES(?,?,?,?,?,?,?,?)
         ON CONFLICT(key) DO UPDATE SET title=excluded.title,category=excluded.category,
         output=excluded.output,vars=excluded.vars,body=excluded.body,sort=excluded.sort""",
      (t['key'], t['title'], t.get('category', ''), t.get('output', 'json'),
       t.get('vars', ''), t['body'], t.get('sort', 0), t.get('is_custom', 0)))


def list_templates():
    return q("SELECT * FROM template ORDER BY sort,key")


def get_template(key):
    return q1("SELECT * FROM template WHERE key=?", (key,))
