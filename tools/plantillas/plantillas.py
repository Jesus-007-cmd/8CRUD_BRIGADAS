"""Editor local de texto/celdas de DOCX/XLSX. No almacena ni sube archivos."""
from __future__ import annotations
import base64, binascii, io, json, math, posixpath, re, zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from lxml import etree as ET
from urllib.parse import quote

W="{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
X="{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
R="{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
P="{http://schemas.openxmlformats.org/package/2006/relationships}"
XML="{http://www.w3.org/XML/1998/namespace}"
MAX=8_000_000
BASE=Path(__file__).resolve().parent

def xml(data):
    if b"<!DOCTYPE" in data.upper(): raise ValueError("La plantilla contiene una declaración XML no admitida.")
    return ET.fromstring(data,parser=ET.XMLParser(resolve_entities=False,no_network=True))

def archive(data):
    if not 1 <= len(data) <= MAX: raise ValueError("Usa un archivo de hasta 8 MB.")
    z=zipfile.ZipFile(io.BytesIO(data))
    items=z.infolist()
    if len(items)>700 or sum(a.file_size for a in items)>36_000_000 or len(set(z.namelist()))!=len(items):
        raise ValueError("El paquete tiene un tamaño o estructura no admitidos.")
    if any("vbaProject" in a.filename or a.filename.startswith("_xmlsignatures/") or a.filename.startswith("xl/externalLinks/") or a.flag_bits&1 or a.file_size>12_000_000 for a in items):
        raise ValueError("No se admiten archivos cifrados, firmas digitales, vínculos externos de Excel ni macros.")
    if "[Content_Types].xml" not in z.namelist(): raise ValueError("No parece un documento de Office válido.")
    return z

def preserve_space(n):
    if (n.text or "").strip()!=n.text: n.set(XML+"space","preserve")
    else: n.attrib.pop(XML+"space",None)

def fields(z,suffix):
    if suffix==".docx":
        if "word/settings.xml" in z.namelist():
            settings=xml(z.read("word/settings.xml"))
            if settings.find(W+"documentProtection") is not None or settings.find(W+"writeProtection") is not None:
                raise ValueError("La plantilla Word tiene protección de edición. Usa una copia autorizada sin esa protección.")
        for part in [p for p in z.namelist() if re.fullmatch(r"word/(?:document|header\d+|footer\d+)\.xml",p)]:
            root=xml(z.read(part))
            for k,parent in enumerate(root.iter(W+"p"),1):
                ns=[n for n in parent.iter(W+"t") if (n.text or "") and next(n.iterancestors(W+"p"),None) is parent]
                if not ns:continue
                kind="Texto"
                label=f"{part.split('/')[-1]} · párrafo {k}"
                yield part,root,{"id":f"{part}:{k}","field":label,"value":"".join(n.text for n in ns),"type":kind},ns
    elif suffix==".xlsx":
        wb=xml(z.read("xl/workbook.xml"));rel=xml(z.read("xl/_rels/workbook.xml.rels"))
        links={x.get("Id"):x.get("Target") for x in rel.findall(P+"Relationship") if x.get("TargetMode")!="External"}
        ss=[]
        if "xl/sharedStrings.xml" in z.namelist():
            ss=["".join(n.text or "" for n in item.iter(X+"t")) for item in xml(z.read("xl/sharedStrings.xml")).findall(X+"si")]
        for sheet in wb.iter(X+"sheet"):
            target=links.get(sheet.get(R+"id"))
            if not target:continue
            part=posixpath.normpath(target[1:] if target.startswith("/") else posixpath.join("xl",target))
            if not re.fullmatch(r"xl/worksheets/[^/]+\.xml",part): continue
            root=xml(z.read(part))
            if root.find(X+"sheetProtection") is not None:continue
            for cell in root.iter(X+"c"):
                coord=cell.get("r")
                if not coord or cell.find(X+"f") is not None: continue
                value=cell.findtext(X+"v");typ=cell.get("t","n")
                if typ=="inlineStr":
                    value="".join(n.text or "" for n in cell.iter(X+"t"))
                elif typ=="s" and value is not None:
                    try:value=ss[int(value)]
                    except (ValueError,IndexError):continue
                if typ in ("e","d") or value is None: continue
                typ={"b":"Lógico","n":"Número"}.get(typ,"Texto")
                yield part,root,{"id":f"{part}:{coord}","field":f"{sheet.get('name')} · {coord}","value":value,"type":typ},cell
    else: raise ValueError("Usa .docx o .xlsx. Para .xls, usa una copia convertida a .xlsx y revisada en Excel.")

def edit(data,suffix,updates=None):
    if updates is not None and (not isinstance(updates,dict) or len(updates)>300):raise ValueError("Demasiados cambios en una sola copia.")
    with archive(data) as z:
        seen=set(); out={}; listing=[]
        for part,root,f,target in fields(z,suffix):
            if updates is None:
                if len(listing)>=7_000: raise ValueError("Hay demasiadas celdas o párrafos para el editor local.")
                listing.append(f);continue
            key=f["id"]
            if key not in updates:continue
            seen.add(key);new=updates[key]
            if not isinstance(new,str) or len(new)>2000 or any(ord(c)<32 for c in new):
                raise ValueError(f"Texto no válido en {f['field']}. Usa una línea de hasta 2,000 caracteres.")
            if new==f["value"]:continue
            out[part]=root
            if suffix==".docx":
                # Conserva nodos y formato de cada tramo; longitud adicional en el último tramo.
                offset=0
                for i,n in enumerate(target):
                    length=len(n.text)
                    n.text=new[offset:] if i==len(target)-1 else new[offset:offset+length]
                    offset+=length
                    preserve_space(n)
            else:
                kind=f["type"];c=target
                if kind=="Número":
                    if not re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?",new) or not math.isfinite(float(new)):
                        raise ValueError(f"{f['field']}: se esperaba un número.")
                    c.find(X+"v").text=new
                elif kind=="Lógico":
                    if new not in ("0","1"): raise ValueError(f"{f['field']}: usa 0 o 1.")
                    c.find(X+"v").text=new
                else:
                    if c.get("t")=="inlineStr":
                        ns=list(c.iter(X+"t"))
                        if ns:
                            offset=0
                            for i,n in enumerate(ns):
                                length=len(n.text or "")
                                n.text=new[offset:] if i==len(ns)-1 else new[offset:offset+length]
                                offset+=length
                                preserve_space(n)
                            continue
                    for n in list(c):
                        if n.tag in (X+"v",X+"is"):c.remove(n)
                    c.set("t","inlineStr")
                    tx=ET.SubElement(ET.SubElement(c,X+"is"),X+"t"); tx.text=new
                    preserve_space(tx)
        if updates is None:return listing
        if seen!=set(updates):raise ValueError("Hay campos no reconocidos o no editables. Vuelve a cargar la plantilla.")
        if not out:raise ValueError("No hay cambios confirmados para exportar.")
        b=io.BytesIO()
        with zipfile.ZipFile(b,"w",compression=zipfile.ZIP_DEFLATED) as dest:
            for item in z.infolist():
                value=ET.tostring(out[item.filename],encoding="UTF-8",xml_declaration=True) if item.filename in out else z.read(item)
                dest.writestr(item.filename,value)
        return b.getvalue()

class Local(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def start(self,status,mime,size,extra=None):
        self.send_response(status)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(size))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Content-Security-Policy","default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        if extra:
            for k,v in extra.items():self.send_header(k,v)
        self.end_headers()
    def respond(self,status,body,mime="application/json; charset=utf-8",extra=None):
        out=body if isinstance(body,bytes) else json.dumps(body,ensure_ascii=False).encode("utf8")
        self.start(status,mime,len(out),extra)
        self.wfile.write(out)
    def allowed(self):
        return self.headers.get("Host") in {"localhost:8765","127.0.0.1:8765"}
    def do_GET(self):
        if not self.allowed() or self.path!="/": self.respond(404,{"error":"No encontrado."});return
        self.respond(200,(BASE/"index.html").read_bytes(),"text/html; charset=utf-8")
    def do_POST(self):
        if not self.allowed() or self.headers.get("Origin")!=f"http://{self.headers.get('Host')}" or self.headers.get("Content-Type")!="application/json" or self.path not in {"/scan","/edit"}:
            self.respond(403,{"error":"Operación disponible únicamente desde la página local."});return
        try:
            size=int(self.headers.get("Content-Length","0"))
            if not 1<=size<=12_000_000:raise ValueError("Tamaño no admitido.")
            body=json.loads(self.rfile.read(size))
            name=Path(body["name"]).name
            suffix=Path(name).suffix.lower()
            if suffix not in {".docx",".xlsx"}:raise ValueError("Usa .docx o .xlsx.")
            data=base64.b64decode(body["data"],validate=True)
            if self.path=="/scan": self.respond(200,{"fields":edit(data,suffix)});return
            changes=body["changes"]
            value=edit(data,suffix,changes)
            mime="application/vnd.openxmlformats-officedocument."+(("wordprocessingml.document") if suffix==".docx" else ("spreadsheetml.sheet"))
            self.respond(200,value,mime,{"Content-Disposition":f"attachment; filename*=UTF-8''{quote('BORRADOR_'+name)}"})
        except (AttributeError,TypeError,ValueError,OverflowError,KeyError,ET.XMLSyntaxError,zipfile.BadZipFile,binascii.Error,RuntimeError,OSError) as e:
            message=str(e) if isinstance(e,ValueError) and not isinstance(e,(json.JSONDecodeError,binascii.Error)) else "No se pudo abrir o editar este archivo."
            self.respond(400,{"error":message})
if __name__=="__main__":
    print("Editor local de plantillas en http://127.0.0.1:8765 (no subir a producción).",flush=True)
    ThreadingHTTPServer(("127.0.0.1",8765),Local).serve_forever()
