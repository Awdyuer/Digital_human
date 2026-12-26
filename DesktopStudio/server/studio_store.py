"""Local, single-worker queue. SQLite is authoritative at every state change."""
import json
import os
from contextlib import closing, contextmanager
from pathlib import Path
import re
import shutil
import sqlite3
import threading
import time
import uuid

from fastapi import HTTPException

DATA=Path(os.getenv('STUDIO_DATA',Path(__file__).resolve().parent/'data')).resolve()
DATA.mkdir(parents=True,exist_ok=True)
TERMINAL=('done','failed','cancelled')
COLUMNS="id,name,state,progress,message,created,pinned,elapsed,updated"
running={}
mutex=threading.Lock()


class Cancelled(Exception):
    pass


@contextmanager
def database(write=False):
    with closing(sqlite3.connect(DATA/'jobs.sqlite',timeout=10)) as db:
        db.row_factory=sqlite3.Row
        with db:
            if write:db.execute('BEGIN IMMEDIATE')
            yield db


def initialize():
    with database(True) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS jobs(
            id TEXT PRIMARY KEY,name TEXT,settings TEXT,state TEXT,
            progress INTEGER,message TEXT,created REAL)""")
        columns={row[1] for row in db.execute("PRAGMA table_info(jobs)")}
        for key,decl in (('pinned','INTEGER DEFAULT 0'),('elapsed','REAL DEFAULT 0'),
                         ('updated','REAL DEFAULT 0'),('report',"TEXT DEFAULT '{}'")):
            if key not in columns:
                db.execute(f"ALTER TABLE jobs ADD COLUMN {key} {decl}")
        db.execute("""CREATE TABLE IF NOT EXISTS templates(
            id TEXT PRIMARY KEY,title TEXT UNIQUE NOT NULL, settings TEXT NOT NULL, updated REAL)""")
        db.execute("UPDATE jobs SET updated=created WHERE updated=0")
        db.execute("UPDATE jobs SET state='queued',progress=0,message='等待恢复' WHERE state='running'")
        db.execute("UPDATE jobs SET state='cancelled',progress=0,message='已取消' WHERE state='cancelling'")


def folder(key):
    if not re.fullmatch('[a-f0-9]{32}',key):raise HTTPException(404,'找不到任务')
    path=DATA/key
    if path.is_symlink() or path.resolve()!=path or path.parent!=DATA:
        raise HTTPException(409,'目录状态异常，未操作')
    return path


def enqueue(image,cfg):
    key=uuid.uuid4().hex
    root=folder(key)
    root.mkdir()
    try:
        image.file.seek(0)
        with (root/'input').open('wb') as f:
            shutil.copyfileobj(image.file,f)
        now=time.time()
        with database(True) as db:
            db.execute("""INSERT INTO jobs(id,name,settings,state,progress,message,created,updated)
                    VALUES (?,?,?,'queued',0,'排队中',?,?)""",(key,cfg.name,cfg.model_dump_json(),now,now))
    except Exception:
        (root/'input').unlink(missing_ok=True)
        root.rmdir()
        raise
    return {"id":key}


def claim():
    with mutex,database(True) as db:
        row=db.execute("SELECT * FROM jobs WHERE state='queued' ORDER BY updated,rowid LIMIT 1").fetchone()
        if not row:return None,None
        key=row['id']
        db.execute("UPDATE jobs SET state='running',updated=?,message='准备生成' WHERE id=?",(time.time(),key))
        running[key]=threading.Event()
        return row,running[key]


def progress(key,n,message):
    with database() as db:
        changed=db.execute("UPDATE jobs SET progress=?,message=? WHERE id=? AND state='running'",
                           (n,message,key)).rowcount
    if not changed:raise Cancelled()


def finish(key,elapsed,state,message,output=None,report=None):
    # A cancellation that wins this transaction can never publish a partial
    # movie. A stop for a process restart is different from a user cancel.
    with mutex,database(True) as db:
        row=db.execute("SELECT state FROM jobs WHERE id=?",(key,)).fetchone()
        if row is None or row[0] not in ('running','cancelling'):return
        if row[0]=='cancelling' or state=='cancelled':
            state,message='cancelled','已取消'
        if state=='done':
            output.replace(folder(key)/'video.mp4')
        db.execute("""UPDATE jobs SET state=?,progress=?,message=?,updated=?,elapsed=?,report=?
                    WHERE id=?""",(state,100 if state=='done' else 0,message,time.time(),
                                    round(elapsed,2),json.dumps(report or {},ensure_ascii=False),key))
        running.pop(key,None)


def cancel(key):
    with mutex,database(True) as db:
        row=db.execute("SELECT state FROM jobs WHERE id=?",(key,)).fetchone()
        if not row:raise HTTPException(404,'未找到该任务')
        if row[0] in ('cancelling','cancelled'):return dict(id=key,state=row[0])
        if row[0] not in ('running','queued'):raise HTTPException(409,'任务已结束')
        now=row[0]=='queued'
        status='cancelled' if now else 'cancelling'
        db.execute("UPDATE jobs SET state=?,message=?,updated=? WHERE id=?",
                   (status,'已取消' if now else '正在取消',time.time(),key))
        if key in running:running[key].set()
    return dict(id=key,state=status)


def retry(key):
    with database(True) as db:
        changed=db.execute("""UPDATE jobs SET state='queued',progress=0,message='重新排队',
            updated=?,elapsed=0,report='{}' WHERE id=? AND state IN ('failed','cancelled')""",
                           (time.time(),key)).rowcount
        if not changed:raise HTTPException(409,'仅可重试已取消或失败的任务')
    return {'id':key}


def summary(key):
    with database() as db:
        row=db.execute(f"SELECT {COLUMNS},report FROM jobs WHERE id=?",(key,)).fetchone()
    if row is None:raise HTTPException(404,'未找到该任务')
    return {**dict(row),'report':json.loads(row['report'])}


def listing(offset,limit):
    with database() as db:
        return [dict(row) for row in db.execute(f"""SELECT {COLUMNS} FROM jobs ORDER BY
            CASE state WHEN 'running' THEN 0 WHEN 'cancelling' THEN 0 WHEN 'queued' THEN 1 ELSE 2 END,
            CASE WHEN state='queued' THEN updated ELSE -updated END, rowid DESC LIMIT ? OFFSET ?""",(limit,offset))]


def pinned(key,value):
    with database(True) as db:
        if not db.execute('UPDATE jobs SET pinned=? WHERE id=?',(int(value),key)).rowcount:
            raise HTTPException(404,'未找到该任务')
    return dict(id=key,pinned=value)


def history(days,scope):
    states=TERMINAL if scope=='all' else ('failed','cancelled')
    until=time.time()-days*86400
    with database() as db:
        rows=db.execute("SELECT id,state FROM jobs WHERE updated<? AND pinned=0 ORDER BY updated",
                        (until,)).fetchall()
    keys=[r[0] for r in rows if r[1] in states][:500]
    size=0
    for key in keys:
        root=folder(key)
        for f in root.glob('*'):
            if f.is_file() and not f.is_symlink():
                try:size+=f.stat().st_size
                except FileNotFoundError:pass
    return {'keys':keys,'bytes':size}


def remove(keys):
    # Operate solely on explicit job IDs in the local workspace. Recheck
    # state and pin per ID: jobs created after preview are never included.
    deleted=[]
    for key in dict.fromkeys(keys):
        with database(True) as db:
            row=db.execute("SELECT state FROM jobs WHERE pinned=0 AND id=?",(key,)).fetchone()
            if not row or row[0] not in TERMINAL:continue
            root=folder(key)
            if root.exists():
                # Queue owns this generated directory, never the source upload.
                if any(p.is_symlink() for p in root.iterdir()):continue
                shutil.rmtree(root)
            db.execute('DELETE FROM jobs WHERE id=?',(key,))
            deleted.append(key)
    return {'deleted':deleted}


def list_templates():
    with database() as db:
        data=db.execute('SELECT * FROM templates ORDER BY updated DESC').fetchall()
    return [dict(id=r['id'],title=r['title'],settings=json.loads(r['settings']),updated=r['updated']) for r in data]


def save_template(title,cfg):
    title=title.strip()
    if not title:raise HTTPException(422,'请填写模板名称')
    # A crop and a subject index are only meaningful for a specific image.
    value=cfg.model_dump_json(exclude={'crop','subject'})
    key=uuid.uuid4().hex
    try:
        with database(True) as db:
            db.execute('INSERT INTO templates VALUES (?,?,?,?)',(key,title,value,time.time()))
    except sqlite3.IntegrityError:
        raise HTTPException(409,'模板名已存在，请换一个名称')
    return {'id':key}


def delete_template(key):
    with database(True) as db:
        if not db.execute('DELETE FROM templates WHERE id=?',(key,)).rowcount:
            raise HTTPException(404,'未找到该模板')
    return {'id':key}

