from pinnacle_desktop.listener import events, pb, api, ROUTES
from generated.events import Event
import json, subprocess, tempfile, asyncio
from pathlib import Path

class FakeCall:
    def __init__(self,method):
        self.method=method
        self.count=0
    async def write(self,r):
        assert type(r)==getattr(pb,self.method+'Request') and r.control==1
        self.count+=1
    async def read(self):
        kw={'window_id':42}
        if self.method=='WindowDestroyed':
            kw.update(title='secret',app_id='private')
        return getattr(pb,self.method+'Response')(**kw)
    def cancel(self): self.cancelled=True

async def check():
    for method,label in ROUTES.items():
        call=FakeCall(method)
        stub=type("Stub",(),{})()
        setattr(stub,method,lambda:call)
        stream=events(stub,method)
        for _ in range(2):
            assert (await anext(stream)).model_dump()==dict(kind=label,window_id=42)
        await stream.aclose()
        assert call.cancelled and call.count==2

if not __debug__: raise RuntimeError("Disable Python optimization for verification")
asyncio.run(check())
wire=json.loads(Path("generated/wire.json").read_text())
routes=json.loads(Path("generated/routes.json").read_text())
class Channel:
    def stream_stream(self,path,**kwargs): return path
for method,rule in routes["methods"].items():
    assert getattr(api.SignalServiceStub(Channel()),method)==rule["path"]
with tempfile.TemporaryDirectory() as d:
    file=Path(d)/'input.json'
    def cue(args,data):
        file.write_text(json.dumps(data))
        p=subprocess.run(['cue',*args,str(file)],capture_output=True)
        return p.returncode==0
    base=dict(kind='window.focused',window_id=0)
    corpus=[]
    for extra,ok in [({},True),({'window_id':4294967295},True),({'kind':'window.created'},True),
            ({'kind':'window.destroyed'},True),({'window_id':-1},False),({'window_id':4294967296},False),
            ({'window_id':'1'},False),({'window_id':True},False),({'title':'secret'},False),
            ({'app_id':'x'},False),({'kind':'window.other'},False)]:
        data=base|extra
        corpus.append([data,ok])
        try: Event.model_validate(data); accepted=True
        except ValueError: accepted=False
        assert accepted==ok and cue(['vet','src/cue/policy.cue','-d','#Event'],data)==ok,data
    Path("generated/corpus.json").write_text(json.dumps(corpus,indent=2)+"\n")
    args=['export','src/cue/policy.cue','src/cue/render.cue','generated/wire.json','-e','plan']
    assert cue(args,{})
    for x in [{'profile':{'mistake':True}},{'profile':{'retain_title':True}},{'profile':{'destination':'remote'}},
              {'profile':{'persist':True}},{'profile':{'retain_app_id':True}}]:
        assert not cue(args,x)
    for field,value in [("resNames",["title","app_id"]),("server",False),('client',False),('response',{'window_id':{'number':2,'type':'TYPE_UINT32','repeated':False}})]:
        changed=json.loads(json.dumps(wire))
        changed['wire']['WindowFocused'][field]=value
        assert not cue(['export','src/cue/policy.cue','src/cue/render.cue','-e','plan'],changed)
print("3 simulated streams, 11 paired CUE/Pydantic fixtures, 9 rejected policy or wire mutations")
