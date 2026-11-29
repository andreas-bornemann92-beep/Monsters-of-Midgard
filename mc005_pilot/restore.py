"""MC-005 remote pilot: restore immutable chunks, verify SHA-256."""
import hashlib, json, sys
from pathlib import Path

def restore(root, dest):
    root, dest = Path(root), Path(dest)
    m = json.loads((root / "manifest.json").read_text())
    if m["schema"] != "MC-005/1":
        raise ValueError("schema")
    for name, r in m["files"].items():
        if not name or name in (".", "..") or any(c in name for c in "/\\:"):
            raise ValueError("unsafe name")
        for h in r["chunks"]:
            if len(h) != 64 or any(c not in "0123456789abcdef" for c in h):
                raise ValueError("invalid hash")
    dest.mkdir(parents=True, exist_ok=False)
    for name, r in m["files"].items():
        digest = hashlib.sha256()
        size = 0
        with (dest / name).open("xb") as out:
            for h in r["chunks"]:
                b = (root / "objects" / h[:2] / h).read_bytes()
                if hashlib.sha256(b).hexdigest() != h:
                    raise ValueError("corrupt chunk")
                digest.update(b)
                size += len(b)
                out.write(b)
        if size != r["size"] or digest.hexdigest() != r["sha256"]:
            raise ValueError("corrupt restored file")
    return len(m["files"])

if __name__ == "__main__":
    print("RESTORED", restore(*sys.argv[1:]))
