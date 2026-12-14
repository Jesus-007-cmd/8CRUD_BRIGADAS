from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import unittest
from app import Access, create_app
from db import DB
from demo import sample_access

GOOD_ORIGIN="http://127.0.0.1:5173"
NORTH="/api/v1/sites/demo-norte/periods/2026-12"
SOUTH="/api/v1/sites/demo-sur/periods/2026-12"
def item(location="Recepción",state="same",when="2026-12-01"):
    return {"id":"example-ddb-321","category":"extintores","name":"Extintor ficticio","location":location,"notes":"","status":state,"date":when}

class Pilot(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        url=os.environ.get("SYH_TEST_POSTGRES_URL")
        self.db=DB(url, os.path.join(self.temp.name,"test.sqlite3"))
        if url:
            with self.db.connection() as c:
                c.execute("DELETE FROM syh_audit")
                c.execute("DELETE FROM syh_periods")
        self.keys, cfg=sample_access()
        self.app=create_app(self.db,Access(cfg),[GOOD_ORIGIN])
    def call(self,method,path,actor=None,payload=None,origin="",ctype="application/json"):
        body=json.dumps(payload).encode() if payload is not None else b""
        headers={}
        env={"REQUEST_METHOD":method,"PATH_INFO":path,"HTTP_ORIGIN":origin,"CONTENT_LENGTH":str(len(body)),"CONTENT_TYPE":ctype,"wsgi.input":BytesIO(body)}
        if actor:env["HTTP_AUTHORIZATION"]="Bearer "+self.keys.get(actor, actor)
        def start(status,h): headers.update(status=int(status[:3]), headers=dict(h))
        out=b"".join(self.app(env,start))
        return headers["status"], json.loads(out) if out else {}, headers["headers"]
    def test_health_and_authentication(self):
        self.assertEqual(self.call("GET","/healthz")[0],200)
        self.assertEqual(self.call("GET",NORTH)[0],401)
        self.assertEqual(self.call("GET",NORTH,"x"*36)[0],401)
    def test_own_site_and_redacted_site_listing(self):
        listing=self.call("GET","/api/v1/sites","norte")[1]["sites"]
        self.assertEqual([s["id"] for s in listing],["demo-norte"])
        self.assertEqual(self.call("GET",SOUTH,"norte")[0],403)
        self.assertEqual(self.call("PUT",SOUTH,"norte",{"revision":0,"items":[item()]})[0],403)
        self.assertEqual(self.call("GET",NORTH,"sur")[0],403)
    def test_roles_and_two_sites_remain_separate(self):
        self.assertEqual(self.call("PUT",NORTH,"norte",{"revision":0,"items":[item("Zona N")]})[0],200)
        self.assertEqual(self.call("PUT",SOUTH,"sur",{"revision":0,"items":[item("Zona S")]})[0],200)
        self.assertEqual(self.call("GET",NORTH,"auditoria")[1]["items"][0]["location"],"Zona N")
        self.assertEqual(self.call("GET",SOUTH,"auditoria")[1]["items"][0]["location"],"Zona S")
        self.assertEqual(self.call("PUT",NORTH,"auditoria",{"revision":1,"items":[]})[0],403)
        self.assertEqual(self.call("GET",NORTH.replace("2026-12","2027-01"),"norte")[1],{"revision":0,"items":[]})
    def test_stale_write_and_audit(self):
        self.assertEqual(self.call("PUT",NORTH,"norte",{"revision":0,"items":[item()]})[0],200)
        def save(i):
            return self.call("PUT",NORTH,"norte",{"revision":1,"items":[item(f"Zona {i}")]})[0]
        with ThreadPoolExecutor(max_workers=2) as ex:
            self.assertEqual(sorted(ex.map(save,range(2))),[200,409])
        with self.db.connection() as c:
            self.assertEqual(c.execute("SELECT revision,actor FROM syh_audit ORDER BY revision").fetchall(),[(1,"norte"),(2,"norte")])
    def test_no_photo_or_unverified_status_copy(self):
        payload={"revision":0,"items":[{**item(),"photo":"no se acepta"}]}
        self.assertEqual(self.call("PUT",NORTH,"norte",payload)[0],400)
        for x in [item(when=""),item(when="2027-01-01"),item(location=""),item(state="finding"),item(state="na")]:
            self.assertEqual(self.call("PUT",NORTH,"norte",{"revision":0,"items":[x]})[0],400)
        self.assertEqual(self.call("PUT",NORTH,"norte",{"revision":0,"items":[item(state="pending",when="")]})[0],200)
    def test_cors_restricts_origin(self):
        self.assertEqual(self.call("OPTIONS",NORTH,origin=GOOD_ORIGIN)[0],204)
        self.assertEqual(self.call("GET",NORTH,"norte",origin="https://unrelated.example")[0],403)
        self.assertEqual(self.call("GET",NORTH,"norte",origin=GOOD_ORIGIN)[2]["Access-Control-Allow-Origin"],GOOD_ORIGIN)
        self.assertNotIn("Access-Control-Allow-Origin",self.call("GET",NORTH,"norte")[2])

if __name__=="__main__":unittest.main()
