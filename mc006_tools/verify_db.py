"""Verify all SQLite objects and logical files against the protected PM007 manifest and MC003 delta."""
import base64, hashlib, json, sqlite3, sys, zipfile, zlib
from pathlib import Path
from functools import lru_cache
sha=lambda b:hashlib.sha256(b).hexdigest()
def require(ok,label):
    if not ok:raise ValueError(label)
def verify(db, baseline, delta):
    with sqlite3.connect(Path(db).resolve().as_uri()+'?mode=ro',uri=True) as c, zipfile.ZipFile(baseline) as z, zipfile.ZipFile(delta) as d:
        require(c.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'SQLite integrity')
        expected=json.loads(z.read('PACK_CURRENT.json'))
        additions={n:sha(d.read(n)) for n in d.namelist()}
        require(not set(expected)&set(additions),'delta overwrites baseline')
        rows=list(c.execute('SELECT path,hash,size,parts,protected FROM files'))
        require(set(r[0] for r in rows)==set(expected)|set(additions),'file set mismatch')
        @lru_cache(maxsize=None)
        def blob(h):
            size,packed=c.execute('SELECT size,data FROM blobs WHERE hash=?',(h,)).fetchone()
            b=zlib.decompress(packed)
            if len(b)!=size or sha(b)!=h: raise ValueError(h)
            return b
        for (h,) in c.execute('SELECT hash FROM blobs'): blob(h)
        for name,h,size,parts,protected in rows:
            if name in expected:
                r=expected[name]; require(h==r['sha256'] and size==r['bytes'] and protected==1 and json.loads(parts)==r['parts'],name)
            else: require(h==additions[name],name)
            digest=hashlib.sha256(); total=0
            for k,mode in json.loads(parts):
                b=blob(k)
                if mode=='base64': b=base64.b64encode(b)
                elif mode!='raw': raise ValueError(mode)
                digest.update(b); total+=len(b)
            require(total==size and digest.hexdigest()==h,name)
        rev=c.execute("SELECT value FROM meta WHERE key='revision'").fetchone()[0]
        require(int(rev)==1,'revision mismatch')
        return {'files':len(rows),'objects':blob.cache_info().currsize,'baseline':len(expected),'delta':len(additions),'revision':int(rev),'integrity':'ok'}
if __name__=='__main__': print(json.dumps(verify(*sys.argv[1:]),sort_keys=True))
