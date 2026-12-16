"""Extract wire facts only. No policy lives here."""
from google.protobuf.descriptor_pb2 import FileDescriptorSet,FieldDescriptorProto
from pathlib import Path
import json
def extract():
    fs=FileDescriptorSet.FromString(Path("generated/wire.pb").read_bytes()).file
    out={}
    for f in fs:
        for s in f.service:
            for m in s.method:
                def fields(ref):
                    msg=next(t for t in f.message_type if '.'+f.package+'.'+t.name==ref)
                    return {x.name: dict(number=x.number,type=x.type_name or FieldDescriptorProto.Type.Name(x.type),repeated=x.label==3) for x in msg.field}
                if f.package=='pinnacle.signal.v1':
                    out[m.name]=dict(path='/'+f.package+'.'+s.name+'/'+m.name,client=m.client_streaming,server=m.server_streaming,reqNames=sorted(fields(m.input_type)),resNames=sorted(fields(m.output_type)),request=fields(m.input_type),response=fields(m.output_type),input=m.input_type,output=m.output_type)
    controls={v.name:v.number for f in fs if f.package=='pinnacle.signal.v1' for e in f.enum_type if e.name=='StreamControl' for v in e.value}
    return {'wire':out,'controls':controls}
if __name__=='__main__': print(json.dumps(extract(),indent=2))
