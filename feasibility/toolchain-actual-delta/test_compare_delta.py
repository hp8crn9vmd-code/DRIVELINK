import json
import unittest
from pathlib import Path
from compare_delta import normalize, validate_requests, validate_netty, NETTY_MODULES, NETTY_VERSION

class DeltaTests(unittest.TestCase):
    def test_normalize_strict_version(self):
        self.assertEqual(normalize("g:a:{strictly 2.4.0}"),("g","a","2.4.0"))
        with self.assertRaises(ValueError):
            normalize("g:a:{strictly 2.4.0 or 3.0.0}")
    def test_exact_actual_requests(self):
        spec=json.loads(Path(__file__).with_name("coverage.json").read_text())
        values=[v[0] for v in spec["scopes"].values()]
        requests={v:["app:example"] for v in values}
        strict="org.jetbrains.kotlin:kotlin-build-tools-impl:2.4.0"
        requests[strict.replace(":2.4.0",":{strictly 2.4.0}")]=requests.pop(strict)
        gaps={"status":"REVIEW_REQUIRED_NOT_APPROVED","configuration_count":61,
              "blocked_configurations":[str(i) for i in range(16)],"errors":[],
              "requested_or_unreviewed":requests}
        validate_requests(spec,gaps)
        del requests[next(iter(requests))]
        with self.assertRaises(ValueError):
            validate_requests(spec,gaps)

    def test_aligned_netty_family_required(self):
        roots=["io.netty:"+m+":"+NETTY_VERSION for m in sorted(NETTY_MODULES)]
        spec={"constraints":roots}
        obs={"scopes":{"test":{"components":roots}}}
        pins={tuple(v.split(":"))+(v.split(":")[1]+"-"+NETTY_VERSION+".jar",):"a"*64 for v in roots}
        validate_netty(spec,obs,pins)
        with self.assertRaises(ValueError):
            validate_netty(spec,{"scopes":{"test":{"components":roots+["io.netty:netty-codec:4.1.93.Final"]}}},pins)
        with self.assertRaises(ValueError):
            validate_netty(spec,obs,{**pins,("io.netty","netty-parent","4.1.110.Final","netty-parent-4.1.110.Final.pom"):"a"*64})

    def test_direct_kotlin_official_source_and_digest(self):
        import hashlib
        import io
        from unittest.mock import MagicMock
        from compare_delta import verify_direct, official_url, CENTRAL
        key=('org.jetbrains.kotlin','kotlin-compiler-embeddable','2.4.0','kotlin-compiler-embeddable-2.4.0.jar')
        data=b'example'
        url=official_url(key,CENTRAL)
        class Response(io.BytesIO):
            status=200
            def geturl(self): return url
        opener=MagicMock()
        opener.open.side_effect=lambda *a,**k: Response(data)
        result=verify_direct(key,hashlib.sha256(data).hexdigest(),opener)
        self.assertEqual(result['source'],url)
        self.assertEqual(result['bytes'],len(data))
        with self.assertRaises(ValueError):
            verify_direct(key,'0'*64,opener)

    def test_partial_evidence_reuse_requires_exact_pins_and_official_sources(self):
        import tempfile
        from unittest.mock import patch
        from compare_delta import reuse_partial, official_url, CENTRAL
        keys=[("org.jetbrains.kotlin","kotlin-stdlib",str(i),"kotlin-stdlib-"+str(i)+".jar") for i in range(155)]
        pins={key:"a"*64 for key in keys}
        evidence=[{"coordinate":list(key),"sha256":"a"*64,"source":official_url(key,CENTRAL),"bytes":100} for key in keys]
        report={"status":"NOT_APPROVED","advisory_status":"NOT_COMPLETED","total":366,
                "known_matches":141,"new_matches":155,"new_evidence":evidence}
        with tempfile.TemporaryDirectory() as tmp:
            archive=Path(tmp)/"archive.zip"
            def mock_archive(*args):
                return {"verification-metadata.xml":b"test metadata","delta-comparison.json":json.dumps(report).encode()}
            with patch("compare_delta.read_archive",side_effect=mock_archive),patch("compare_delta.read_metadata",return_value=pins):
                self.assertEqual(len(reuse_partial(archive,pins,{})),155)
                with self.assertRaises(ValueError):
                    reuse_partial(archive,{**pins,("g","a","1","a-1.jar"):"b"*64},{})
                evidence[0]["source"]="https://example.org/not-trusted.jar"
                with self.assertRaises(ValueError):
                    reuse_partial(archive,pins,{})

    def test_redirect_uses_only_exact_second_canonical_endpoint(self):
        import hashlib
        import io
        from urllib.error import HTTPError
        from unittest.mock import MagicMock
        from compare_delta import verify_direct, official_url, CENTRAL, CENTRAL_ALTERNATE
        key=("org.jetbrains.kotlin","kotlin-compiler-embeddable","2.4.0","kotlin-compiler-embeddable-2.4.0.jar")
        first=official_url(key,CENTRAL)
        second=official_url(key,CENTRAL_ALTERNATE)
        data=b"example"
        class Response(io.BytesIO):
            status=200
            def geturl(self): return second
        opener=MagicMock()
        opener.open.side_effect=[HTTPError(first,301,"redirect",{"Location":"https://unknown.example/untrusted"},None),Response(data)]
        result=verify_direct(key,hashlib.sha256(data).hexdigest(),opener)
        self.assertEqual(result["source"],second)
        self.assertEqual([c.args[0].full_url for c in opener.open.call_args_list],[first,second])
        opener.reset_mock()
        opener.open.side_effect=HTTPError(first,429,"rate limited",{},None)
        with self.assertRaises(HTTPError):
            verify_direct(key,hashlib.sha256(data).hexdigest(),opener)
        self.assertEqual(opener.open.call_count,1)

    def test_exact_release_asset_requires_publisher_digest(self):
        from compare_delta import release_asset_metadata, RELEASE_URL, COMPILER_KEY
        sha="a"*64
        asset={"name":COMPILER_KEY[3],"browser_download_url":RELEASE_URL,"digest":"sha256:"+sha,"size":100}
        report={"tag_name":"v2.4.0","draft":False,"prerelease":False,"assets":[asset]}
        self.assertEqual(release_asset_metadata(report,sha),asset)
        for bad in ({"assets":[]},{"assets":[{**asset,"digest":"sha256:"+"b"*64}]},
                    {"assets":[{**asset,"browser_download_url":"https://github.com/other/repo/file"}]},
                    {"prerelease":True}):
            with self.assertRaises(ValueError):
                release_asset_metadata({**report,**bad},sha)

    def test_release_asset_bytes_and_storage_redirect(self):
        import hashlib
        import io
        from urllib.error import HTTPError
        from unittest.mock import MagicMock
        from compare_delta import verify_release_compiler, RELEASE_API, RELEASE_URL, COMPILER_KEY
        data=b"compiler fixture"
        sha=hashlib.sha256(data).hexdigest()
        storage="https://release-assets.githubusercontent.com/example"
        report={"tag_name":"v2.4.0","draft":False,"prerelease":False,"assets":[{
            "name":COMPILER_KEY[3],"browser_download_url":RELEASE_URL,"digest":"sha256:"+sha,"size":len(data)}]}
        class Response(io.BytesIO):
            status=200
            def __init__(self,body,url):
                super().__init__(body)
                self.url=url
            def geturl(self): return self.url
        opener=MagicMock()
        opener.open.side_effect=[Response(json.dumps(report).encode(),RELEASE_API),
            HTTPError(RELEASE_URL,302,"redirect",{"Location":storage},None),Response(data,storage)]
        result=verify_release_compiler(COMPILER_KEY,sha,opener)
        self.assertEqual(result["source"],RELEASE_URL)
        self.assertEqual(result["publisher_digest"],"sha256:"+sha)
        opener.open.side_effect=[Response(json.dumps(report).encode(),RELEASE_API),
            HTTPError(RELEASE_URL,302,"redirect",{"Location":"https://unknown.example/file"},None)]
        with self.assertRaises(ValueError):
            verify_release_compiler(COMPILER_KEY,sha,opener)
