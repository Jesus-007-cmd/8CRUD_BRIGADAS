"""Start an isolated local API with newly generated access keys."""
import hashlib
import json
import os
import secrets
from pathlib import Path
from wsgiref.simple_server import make_server
from tempfile import TemporaryDirectory
from app import create_app, Access
from db import DB


def sample_access():
    keys={actor:secrets.token_urlsafe(36) for actor in ("norte","sur","auditoria")}
    access={"sites":{"demo-norte":"CAC Demo Norte","demo-sur":"CAC Demo Sur"},"users":[]}
    roles={"norte":{"demo-norte":"inspector"},"sur":{"demo-sur":"inspector"},"auditoria":{"demo-norte":"auditor","demo-sur":"auditor"}}
    for actor,key in keys.items():
        access["users"].append({"id":actor,"key_sha256":hashlib.sha256(key.encode("ascii")).hexdigest(),"roles":roles[actor]})
    return keys,access

if __name__=="__main__":
    keys,config=sample_access()
    with TemporaryDirectory() as work:
        srv=create_app(DB(sqlite_file=str(Path(work)/"private.sqlite3")),Access(config),
            ("http://localhost:5173","http://127.0.0.1:5173","http://localhost:4173","http://127.0.0.1:4173"))
        with make_server("127.0.0.1",int(os.environ.get("PORT","8787")),srv) as server:
            print("API de prueba local — 127.0.0.1:8787. No comparte imágenes ni archivos.",flush=True)
            for role,key in keys.items():print(f"Clave temporal {role}: {key}",flush=True)
            print("Al detener este proceso se eliminan la base temporal y sus claves.",flush=True)
            server.serve_forever()
