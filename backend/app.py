"""Multi-CAC pilot API. No photo upload or public account creation."""
from datetime import date
import hashlib
import hmac
import json
import os
import re
from urllib.parse import urlsplit
from wsgiref.simple_server import make_server

from db import DB

SITE = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,47})")
USER = re.compile(r"[a-zA-Z0-9_-]{1,60}")
PERIOD = re.compile(r"20\d\d-(?:0[1-9]|1[0-2])")
ITEM_ID = re.compile(r"[a-zA-Z0-9_-]{1,95}")
TOKEN = re.compile(r"[A-Za-z0-9_-]{32,160}")
DIGEST = re.compile(r"[0-9a-f]{64}")
CATEGORIES = frozenset(("extintores","humo","banos","lamparas","locativas","estantes","senales","limpieza","comedor","escaleras"))
STATUSES = frozenset(("pending","same","finding","na"))
ITEM_FIELDS = frozenset(("id","category","name","location","status","notes","date"))
ROLES = frozenset(("inspector","auditor"))
MAX_BODY = 360_000
REASONS={200:"OK",204:"No Content",400:"Bad Request",401:"Unauthorized",403:"Forbidden",404:"Not Found",405:"Method Not Allowed",409:"Conflict",413:"Content Too Large",415:"Unsupported Media Type",503:"Service Unavailable"}

class Error(Exception):
    def __init__(self,status,message):
        self.status=status
        self.message=message

def clean_text(value, field, high, allow_blank=True):
    if not isinstance(value,str) or len(value)>high or (not allow_blank and not value.strip()) or any(ord(c)<32 and c not in '\t\n\r' for c in value):
        raise Error(400,f"Campo {field} no válido.")
    try: value.encode("utf-8")
    except UnicodeEncodeError: raise Error(400,f"Campo {field} no válido.") from None
    return value

def validate(payload, period):
    if not isinstance(payload,dict) or set(payload)!={"revision","items"}:
        raise Error(400,"Solo se aceptan revisión y puntos del recorrido.")
    rev=payload["revision"]
    if type(rev) is not int or not 0<=rev<2_000_000_000:
        raise Error(400,"Revisión no válida.")
    items=payload["items"]
    if not isinstance(items,list) or len(items)>150:
        raise Error(400,"Se aceptan hasta 150 puntos por periodo.")
    known=set()
    result=[]
    for row in items:
        if not isinstance(row,dict) or set(row)!=ITEM_FIELDS:
            raise Error(400,"Cada punto debe incluir solo los campos del recorrido, sin imágenes.")
        iid=clean_text(row["id"],"identificador",95,False)
        cat=clean_text(row["category"],"categoría",32,False)
        status=clean_text(row["status"],"estado",12,False)
        if not ITEM_ID.fullmatch(iid) or iid in known or cat not in CATEGORIES or status not in STATUSES:
            raise Error(400,"Punto duplicado, estado o categoría no válida.")
        name=clean_text(row["name"],"equipo",120,False)
        location=clean_text(row["location"],"ubicación",120)
        note=clean_text(row["notes"],"observación",2000)
        raw=row["date"]
        if raw is None or raw=="": clean_date=""
        elif isinstance(raw,str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}",raw):
            try: clean_date=date.fromisoformat(raw).isoformat()
            except ValueError: raise Error(400,"Fecha de revisión no válida.") from None
        else:
            raise Error(400,"Usa una fecha de revisión AAAA-MM-DD.")
        if status!="pending" and (not clean_date or not clean_date.startswith(period+"-") or not location.strip()):
            raise Error(400,"Para registrar un resultado necesitas ubicación y fecha del periodo.")
        if status in {"na","finding"} and not note.strip():
            raise Error(400,"Explica el hallazgo o por qué no aplica.")
        known.add(iid)
        result.append(dict(id=iid,category=cat,status=status,name=name,location=location,notes=note,date=clean_date))
    return rev,result

class Access:
    def __init__(self,raw):
        if not isinstance(raw,dict) or set(raw)!={"sites","users"} or not isinstance(raw["sites"],dict) or not isinstance(raw["users"],list) or not raw["sites"] or not raw["users"]:
            raise ValueError("Configura sedes y usuarios antes de iniciar.")
        self.sites={}
        self.users=[]
        actors=set()
        digests=set()
        for site,name in raw["sites"].items():
            if not isinstance(site,str) or not SITE.fullmatch(site) or not isinstance(name,str) or not 1<=len(name.strip())<=100:
                raise ValueError("Configuración de CAC no válida.")
            self.sites[site]=name
        for u in raw["users"]:
            if not isinstance(u,dict) or set(u)!={"id","key_sha256","roles"} or not isinstance(u["id"],str) or not USER.fullmatch(u["id"]) or u["id"] in actors or not isinstance(u["key_sha256"],str) or not DIGEST.fullmatch(u["key_sha256"]) or u["key_sha256"] in digests or not isinstance(u["roles"],dict) or not u["roles"] or any(s not in self.sites or role not in ROLES for s,role in u["roles"].items()):
                raise ValueError("Configuración de acceso no válida.")
            actors.add(u["id"]);digests.add(u["key_sha256"]);self.users.append(u)

    def find(self, header):
        if not header.startswith("Bearer ") or not TOKEN.fullmatch(header[7:]):
            raise Error(401,"Se necesita clave de acceso.")
        supplied=hashlib.sha256(header[7:].encode("ascii")).hexdigest()
        user=None
        for item in self.users:
            if hmac.compare_digest(item["key_sha256"],supplied):
                user=item
        if user is None:
            raise Error(401,"Clave no válida.")
        return user

def create_app(db,access,origins=()):
    clean=set()
    for o in origins:
        u=urlsplit(o)
        if not u.hostname or u.username or u.password or u.path or u.query or u.fragment or not (u.scheme=="https" or (u.scheme=="http" and u.hostname in {"localhost","127.0.0.1"})):
            raise ValueError("Origen de frontend no válido; no uses comodines.")
        clean.add(o)
    def wsgi(env,start):
        origin=env.get("HTTP_ORIGIN","")
        path=env.get("PATH_INFO","")
        method=env.get("REQUEST_METHOD","")
        headers=[("Content-Type","application/json; charset=utf-8"),("Cache-Control","no-store"),("X-Content-Type-Options","nosniff"),("Referrer-Policy","no-referrer"),("Vary","Origin")]
        if origin in clean:headers.append(("Access-Control-Allow-Origin",origin))
        status=200
        try:
            if path=="/healthz" and method=="GET":
                if not db.ping():raise Error(503,"Servicio no disponible.")
                result={"ok":True}
            elif not path.startswith("/api/v1/"):raise Error(404,"Ruta no encontrada.")
            elif origin and origin not in clean:raise Error(403,"Origen no autorizado.")
            elif method=="OPTIONS" and origin in clean:
                status=204;result={}
                headers+= [("Access-Control-Allow-Methods","GET, PUT, OPTIONS"),("Access-Control-Allow-Headers","Authorization, Content-Type"),("Access-Control-Max-Age","300")]
            else:
                user=access.find(env.get("HTTP_AUTHORIZATION",""))
                roles=user["roles"]
                if path=="/api/v1/sites":
                    if method!="GET":raise Error(405,"Método no admitido.")
                    result={"sites":[{"id":s,"name":access.sites[s],"role":r} for s,r in sorted(roles.items())]}
                else:
                    match=re.fullmatch(r"/api/v1/sites/([^/]+)/periods/([^/]+)",path)
                    if not match:raise Error(404,"Ruta no encontrada.")
                    site,period=match.groups()
                    if not PERIOD.fullmatch(period):raise Error(400,"Periodo no válido.")
                    if site not in roles:raise Error(403,"CAC no autorizado.")
                    if method=="GET":
                        result=db.get(site,period)
                    elif method=="PUT":
                        if roles[site]!="inspector":raise Error(403,"Este acceso es de solo lectura.")
                        if env.get("CONTENT_TYPE","").split(";",1)[0].strip().lower()!="application/json":
                            raise Error(415,"Usa application/json.")
                        try: length=int(env.get("CONTENT_LENGTH","0"))
                        except ValueError: raise Error(400,"Longitud no válida.") from None
                        if not 1<=length<=MAX_BODY:raise Error(413,"Petición demasiado grande o vacía.")
                        try: body=json.loads(env["wsgi.input"].read(length).decode("utf-8"))
                        except (ValueError,RecursionError):raise Error(400,"JSON no válido.") from None
                        rev,items=validate(body,period)
                        result=db.save(site,period,rev,items,user["id"])
                        if result is None:raise Error(409,"Hay una revisión más reciente. Conserva tus cambios y vuelve a cargar para comparar.")
                    else:
                        raise Error(405,"Método no admitido.")
        except Error as error:
            status=error.status;result={"error":error.message}
            if status==401:headers.append(("WWW-Authenticate","Bearer"))
        except Exception:
            status=503;result={"error":"Servicio no disponible."}
        out=json.dumps(result,ensure_ascii=False,separators=(",",":")).encode("utf-8") if status!=204 else b""
        start(f"{status} {REASONS[status]}",headers+[("Content-Length",str(len(out)))])
        return [out]
    return wsgi

def application_from_environment():
    url=os.environ.get("DATABASE_URL","")
    if os.environ.get("RENDER") or os.environ.get("SYH_REQUIRE_POSTGRES")=="1":
        if not url:raise RuntimeError("En Render se requiere PostgreSQL separado.")
    if url and not (os.environ.get("SYH_ACCESS_JSON") and os.environ.get("SYH_ALLOWED_ORIGINS")):
        raise RuntimeError("Configura el acceso y el origen explícito antes de usar PostgreSQL.")
    raw=json.loads(os.environ.get("SYH_ACCESS_JSON","{}"))
    access=Access(raw)
    allowed=os.environ.get("SYH_ALLOWED_ORIGINS","http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173")
    return create_app(DB(url or None,os.environ.get("SYH_SQLITE_FILE","recorridos.sqlite3")),access,tuple(x.strip() for x in allowed.split(",") if x.strip()))

if __name__=="__main__":
    app=application_from_environment()
    port=int(os.environ.get("PORT","8787"))
    with make_server("127.0.0.1",port,app) as server:
        print(f"API de prueba local: http://127.0.0.1:{port}",flush=True)
        server.serve_forever()
