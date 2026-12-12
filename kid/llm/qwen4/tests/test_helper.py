import json
import tempfile
import unittest
from unittest.mock import patch, Mock
from pathlib import Path
import threading
import io
import email.message
import types

base = Path(__file__).resolve().parents[1]
shell = (base/"install.sh").read_text()
source = shell.split("# BEGIN CORE\n")[1].split("PYTHON\n")[0]
app = types.ModuleType("helper")
exec(source,app.__dict__)

shared = ["2","", "6-8","30","20","7","coding",
          "", "13-17","60","22","8","both"]
single = ["1","", "9-12","45","21","7","planning"]


class Helper(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_tables(self):
        self.assertEqual(json.loads((base/"plan_table.json").read_text()),app.TABLE)
        self.assertIn(source,(base/"install.ps1").read_text())
        self.assertEqual(len(app.TABLE["builds"]),10)
        for asset,digest in app.TABLE["builds"].values():
            self.assertIn("b13016",asset)
            self.assertRegex(digest,r"^[a-f0-9]{64}$")

    def configure(self,pc,answers):
        root = self.root/pc
        root.mkdir(exist_ok=True)
        with patch.multiple(app,ROOT=root,PROFILES=root/"profiles.json",ask=Mock(side_effect=answers)):
            return app.profiles()

    def test_family(self):
        kids = self.configure("shared",shared)
        self.assertEqual([k["band"] for k in kids.values()],["6-8","13-17"])
        self.assertTrue(app.quiet(kids["1"],21))
        self.assertFalse(app.quiet(kids["2"],21))
        self.assertTrue(app.quiet(kids["1"],6))
        for pc in ("first","second"):
            self.assertEqual(list(self.configure(pc,single)),["1"])
        self.assertEqual(len(list(self.root.glob("*/kid*"))),4)

    def test_profile_switch(self):
        self.configure("pc",shared)
        remaining = self.configure("pc",["Y","1","2","",*single[2:],"Y"])
        self.assertEqual(list(remaining),["2"])
        self.assertFalse((self.root/"pc/kid1").exists())
        self.assertEqual(list(self.configure("pc",["N"])),["2"])

    def test_benchmark(self):
        t = dict(prompt_n=4032,predicted_n=64,prompt_per_second=12,predicted_per_second=2)
        proc = Mock()
        proc.poll.return_value = None
        with patch.multiple(app,launch=lambda a:(proc,0),ready=Mock(),check_power=Mock(),
                            OS="Linux",peak=lambda p:100,
                            request=Mock(side_effect=[{"tokens":[1]*4500},{"timings":t}])):
            row = {}
            app.benchmark({"budget":100},row)
            self.assertTrue(row["pass"])
            self.assertEqual(row["speed"],"slow but works")
            body = app.request.call_args.args[2]
            self.assertEqual((len(body["prompt"]),body["n_predict"]),(4032,64))
            proc.terminate.assert_called()
        for memory,count in ((101,4032),(0,4032),(99,4031)):
            with patch.multiple(app,launch=lambda a:(proc,0),coding=lambda *_:dict(t,prompt_n=count),
                                check_power=Mock(),OS="Linux",peak=lambda p:memory):
                with self.assertRaises(RuntimeError):
                    app.benchmark({"budget":100},{})

    def test_chat_offline(self):
        kids = self.configure("pc",shared)
        for key,kid in kids.items():
            page = object.__new__(app.Page)
            page.server = types.SimpleNamespace(kid=kid,folder=self.root/"pc"/("kid"+key),
                                               origin="http://localhost")
            page.path = "/v1/chat/completions"
            data = json.dumps(dict(messages=[dict(role="system",content="replace"),
                                             dict(role="user",content=key)])).encode()
            page.rfile = io.BytesIO(data)
            page.headers = email.message.Message()
            page.headers["Host"] = "localhost"
            page.headers["Content-Type"] = "application/json"
            page.headers["Content-Length"] = str(len(data))
            page.forward = Mock()
            page.do_POST()
            result = json.loads(page.forward.call_args.args[0])
            self.assertIn(kid["band"],result["messages"][0]["content"])
            self.assertEqual(len(result["messages"]),2)
        for key in kids:
            path = self.root/"pc"/("kid"+key)/"chat.json"
            self.assertEqual(json.loads(path.read_text())[0]["content"],key)

    def test_local_chat(self):
        try:
            app.socket.socket().close()
        except PermissionError:
            self.skipTest("loopback unavailable in sandbox")
        kids = self.configure("pc",shared)
        for key,kid in kids.items():
            with app.http.server.ThreadingHTTPServer((app.LOOP,0),app.Page) as page:
                page.folder = self.root/"pc"/("kid"+key)
                page.kid = kid
                page.origin = f"http://{app.LOOP}:{page.server_port}"
                def echo(handler,body):
                    handler.reply(200,"application/json",body.encode())
                with patch.object(app.Page,"forward",echo):
                    worker = threading.Thread(target=page.handle_request)
                    worker.start()
                    result = app.request(page.server_port,"/v1/chat/completions",
                        dict(messages=[dict(role="system",content="replace"),dict(role="user",content=key)]))
                    worker.join()
                    self.assertIn(kid["band"],result["messages"][0]["content"])
                    self.assertEqual(len(result["messages"]),2)
        for key in kids:
            path = self.root/"pc"/("kid"+key)/"chat.json"
            self.assertEqual(json.loads(path.read_text())[0]["content"],key)

    def test_resume(self):
        desktop = json.loads((base/"tests/fixtures/desktop.json").read_text())
        desktop.update(disk=23000000000,cached={k:v[0] for k,v in app.TABLE["shards"].items()})
        self.assertEqual(app.plan(desktop)["download"],0)

    def test_laptop_pins(self):
        reference = (base.parents[2]/"laptop/llm/qwen4/run.ps1").read_text()
        self.assertIn(app.TABLE["revision"],reference)
        for size,digest in app.TABLE["shards"].values():
            self.assertIn(f"Bytes = {size}; Hash = '{digest}'",reference)
        for backend in ("Windows-x64","Windows-x64-vulkan"):
            self.assertIn(app.TABLE["builds"][backend][1],reference)

    def test_vulkan_requires_evidence(self):
        probe = json.loads((base/"tests/fixtures/desktop.json").read_text())
        probe["gpus"][0]["vram"] = 64000000000
        probe["vulkan"] = "unknown"
        self.assertEqual(app.plan(probe)["layers"],0)
        probe["vulkan"] = True
        self.assertEqual(app.plan(probe)["build"],"Windows-x64-vulkan")
        probe["gpus"][0]["vram"] = 4000000000
        self.assertEqual(app.plan(probe)["layers"],0)

    def test_profiles_only(self):
        self.configure("pc",single)
        root = self.root/"pc"
        app.save(root/"installed.json",dict(quant="UD-IQ1_S"))
        with patch.multiple(app,ROOT=root,PROFILES=root/"profiles.json",
                            SOURCE=source,create=True,install=Mock(),shortcuts=Mock(),
                            browser=Mock(),probe=lambda:dict(json.loads((base/"tests/fixtures/desktop.json").read_text()),version="11"),
                            ask=Mock(side_effect=["Y","Y",*shared])):
            for i in (1,2):
                app.model("UD-IQ1_S",i).touch()
            try:
                app.socket.socket().close()
            except PermissionError:
                with patch.object(app.socket,"socket",unittest.mock.MagicMock()):
                    app.main()
            else:
                app.main()
            app.install.assert_not_called()
            app.shortcuts.assert_called_once()

    def test_stops_on_power_loss(self):
        proc = Mock()
        proc.poll.return_value = None
        check = Mock(side_effect=[None,RuntimeError(app.POWER)])
        with patch.multiple(app,launch=lambda a:(proc,0),coding=Mock(),check_power=check):
            with self.assertRaisesRegex(RuntimeError,"Plug in"):
                app.benchmark({"budget":100},{})
        proc.terminate.assert_called()

    def test_switch_reuses_backend(self):
        root = self.root/"pc"
        kids = self.configure("pc",shared)
        app.save(root/"installed.json",{})
        proc = Mock()
        proc.poll.return_value = None
        with patch.multiple(app,ROOT=root,PROFILES=root/"profiles.json",
                            launch=Mock(return_value=(proc,42)),ready=Mock(),
                            serve=Mock(side_effect=["2",None])):
            with patch.object(app.socket,"socket",unittest.mock.MagicMock()):
                app.start("1")
            app.launch.assert_called_once()
            self.assertEqual([c.args[2] for c in app.serve.call_args_list],list(kids))
            proc.terminate.assert_called_once()

    def test_no_download_on_stop(self):
        for name in ("battery","metered","school","chrome","space","unknown"):
            p = json.loads((base/f"tests/fixtures/{name}.json").read_text())
            with patch.multiple(app,ROOT=self.root,probe=lambda:p,install=Mock(),ask=Mock()):
                app.main()
                self.assertTrue((self.root/"probe.json").exists())
                app.install.assert_not_called()
                app.ask.assert_not_called()
