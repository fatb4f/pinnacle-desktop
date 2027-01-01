"""Exercise the entire CUE package including the platform policy overlay."""
import json, pathlib, subprocess, tempfile
from generated.events import Event
from pinnacle_desktop.notify_demo import Sink, NAME
from pathlib import Path
if not __debug__: raise RuntimeError("Run with assertions enabled")
def export(data, expression="plan", fail=False):
    with tempfile.TemporaryDirectory() as tmp:
        file=Path(tmp)/"fixture.json"
        file.write_text(json.dumps(data))
        p=subprocess.run(["cue","export","./src/cue","generated/wire.json",str(file),"-e",expression],text=True,capture_output=True)
        if fail:
            assert p.returncode and "panic:" not in p.stderr and ("incompatible list lengths" in p.stderr or "empty disjunction" in p.stderr or "conflicting values" in p.stderr or "field not allowed" in p.stderr or "field is required" in p.stderr),p.stderr
        else:
            assert p.returncode==0,p.stderr
            return json.loads(p.stdout)
plan=export({})
assert plan==json.loads(Path("generated/plan.json").read_text())
for patch in [
    {"extra":{}},{"pinnacle":{"bar":True}},{"pinnacle":{"widgets":True}},
    {"pinnacle":{"tags":["term","chat","web","more"]}},{"systemd":{"scope":"system"}},
    {"otel":{"host":"0.0.0.0"}},{"otel":{"protocol":"http"}},{"otel":{"signals":["metrics"]}},
    {"privacy":{"retain_app_id":True}},{"notifications":{"persistence":True}},
    {"rust":{"workers":0}},{"python":{"runner":"pip"}}]:
    export({"desired":patch},fail=True)
for data in [{"observed":{"rust":{"state":"healthy"}}},{"observed":{"systemd":{"state":"failed"}}},
             {"observed":{"unknown_component":{}}},{"observed":{"rust":{"state":"maybe"}}}]:
    export(data,"assessment",True)
unknown=export({},"assessment")
assert len(unknown)==6 and all(v["decision"]=="observe" for v in unknown.values())
obs=export(json.loads(Path("tests/fixtures/drift.json").read_text()),"assessment")
assert obs["pinnacle"]["decision"]=="hold" and obs["otel"]["decision"]=="review"
assert all(v==unknown[k] for k,v in obs.items() if k not in ("pinnacle","otel"))
assert NAME==json.loads(Path("generated/desired.json").read_text())["notifications"]["owner"]
assert len(Sink(print).introspect().methods)==4
Path('generated/event.schema.json').write_text(json.dumps(Event.model_json_schema(),indent=2)+'\n')
print("15 invalid desktop inputs rejected. Three decisions and D-Bus interface checked.")
with tempfile.TemporaryDirectory() as d:
    file=Path(d)/'event.json'
    for event,valid in [
        (dict(id=1,kind='received',value=0),True),
        (dict(id=2,kind='replaced',value=2),True),
        (dict(id=3,kind='closed',value=4),True),
        (dict(id=0,kind='closed',value=1),False),
        (dict(id=3,kind='closed',value=0),False),
        (dict(id=3,kind='received',value=3),False),
        (dict(id=3,kind='received',value=1,body='secret'),False)]:
        file.write_text(json.dumps(event))
        p=subprocess.run(['cue','vet','src/cue/platform/notification.cue','-d','#Notification',str(file)],capture_output=True)
        assert (p.returncode==0)==valid and b'panic:' not in p.stderr
print("7 notification contract fixtures passed")
