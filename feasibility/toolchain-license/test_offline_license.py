import hashlib
import tempfile
import unittest
import zipfile
from pathlib import Path
from offline_license import trace, notices, load_pom

class OfflineLicenseTests(unittest.TestCase):
    def test_direct_and_inherited(self):
        a=("g","a","1"); b=("g","b","1")
        lic=[{"name":"Example","url":""}]
        p={a:{"status":"PARSED","licenses":[],"parent":b},b:{"status":"PARSED","licenses":lic,"parent":None}}
        self.assertEqual(trace(a,p)["status"],"INHERITED_DECLARATION")
        self.assertEqual(trace(b,p)["status"],"DIRECT_DECLARATION")
        self.assertEqual(trace(a,{a:p[a]})["status"],"PARENT_POM_NOT_PINNED")
        self.assertEqual(trace(b,{})["status"],"NO_PINNED_POM")
        p[b]={"status":"PARSED","licenses":[],"parent":a}
        self.assertEqual(trace(a,p)["status"],"PARENT_CYCLE")
    def test_verified_identity(self):
        data=b'<project xmlns="http://maven.apache.org/POM/4.0.0"><parent><groupId>g</groupId><artifactId>b</artifactId><version>1</version></parent><artifactId>a</artifactId></project>'
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"a.pom"
            p.write_bytes(data)
            sha=hashlib.sha256(data).hexdigest()
            self.assertEqual(load_pom(p,("g","a","1"),sha)["parent"],("g","b","1"))
            self.assertEqual(load_pom(p,("g","wrong","1"),sha)["status"],"POM_IDENTITY_UNRESOLVED")
            with self.assertRaises(ValueError):
                load_pom(p,("g","a","1"),"0"*64)
    def test_notice_digest(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"a.jar"
            with zipfile.ZipFile(p,"w") as z:
                z.writestr("META-INF/LICENSE.txt",b"sample")
                z.writestr("A.class",b"not executed")
            self.assertEqual(notices(p),[{"name":"META-INF/LICENSE.txt","status":"CONTENT_HASHED","bytes":6,
                                        "sha256":hashlib.sha256(b"sample").hexdigest()}])

    def test_legacy_namespace_free_pom(self):
        data=b'<project><groupId>g</groupId><artifactId>a</artifactId><version>1</version><licenses><license><name>Example</name></license></licenses></project>'
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"a.pom"
            p.write_bytes(data)
            row=load_pom(p,("g","a","1"),hashlib.sha256(data).hexdigest())
            self.assertEqual(trace(("g","a","1"),{("g","a","1"):row})["status"],"DIRECT_DECLARATION")
            self.assertEqual(row["licenses"],[{"name":"Example","url":""}])
    def test_unsupported_xml_stays_unresolved(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"a.pom"
            key=("g","a","1")
            for data,status in ((b'<project xmlns="urn:unknown"/>',"POM_NAMESPACE_UNSUPPORTED"),(b'<project>',"POM_XML_UNSUPPORTED"),(b'<html/>',"POM_NAMESPACE_UNSUPPORTED")):
                with self.subTest(status=status):
                    p.write_bytes(data)
                    row=load_pom(p,key,hashlib.sha256(data).hexdigest())
                    self.assertEqual(trace(key,{key:row})["status"],status)
                    self.assertEqual(row["licenses"],[])
    def test_dtd_and_bad_hash_still_fail(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"a.pom"
            data=b'<!DOCTYPE project [<!ENTITY test "value">]><project/>'
            p.write_bytes(data)
            with self.assertRaises(ValueError):
                load_pom(p,("g","a","1"),hashlib.sha256(data).hexdigest())
