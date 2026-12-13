"""Dev check: our hand-written ToRadio/Remote-Hardware encoders (Python and the panel's JavaScript) must match
the official Meshtastic protobuf implementation byte for byte.   pip install meshtastic   (or generated *_pb2)
  python3 tools/verify_meshtastic_proto.py        (needs `node` for the JS half)
"""
import json, os, pathlib, random, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.getcwd())
try:
    from meshtastic.protobuf import mesh_pb2 as mesh, portnums_pb2 as ports, remote_hardware_pb2 as rh
except ImportError:
    from meshtastic import mesh_pb2 as mesh, portnums_pb2 as ports, remote_hardware_pb2 as rh
import proclex_gpio as G

def official(node, ch, mask, val, pid):
    hw = rh.HardwareMessage(type=rh.HardwareMessage.WRITE_GPIOS, gpio_mask=mask, gpio_value=val)
    p = mesh.MeshPacket(to=node, channel=ch, id=pid, hop_limit=3, want_ack=True)
    p.decoded.portnum = ports.PortNum.REMOTE_HARDWARE_APP
    p.decoded.payload = hw.SerializeToString()
    return mesh.ToRadio(packet=p).SerializeToString()

rng = random.Random(1)
cases = []
for _ in range(2000):
    m = rng.getrandbits(rng.choice([4, 16, 40, 64])) or 1
    cases.append(dict(node=rng.randrange(1, 1 << 32), ch=rng.randrange(8), mask=m, val=m & rng.getrandbits(64), pid=rng.randrange(1, 1 << 32)))
bad = sum(G.to_radio_write(c["node"], c["ch"], c["mask"], c["val"], c["pid"]) != official(c["node"], c["ch"], c["mask"], c["val"], c["pid"]) for c in cases)
wc = all(G.want_config(i) == mesh.ToRadio(want_config_id=i).SerializeToString() for i in (1, 127, 128, 300, 0x7FFFFFFF))
print(f"python encoder vs official protobuf: {len(cases)} cases, {bad} mismatches; want_config ok: {wc}")
status = bad or not wc
if shutil.which("node"):
    js = pathlib.Path("android/panel_src/meshtastic.js").read_text()
    with tempfile.TemporaryDirectory() as d:
        pathlib.Path(d, "t.js").write_text(js + "\nconst c=" + json.dumps([{k: str(v) for k, v in c.items()} for c in cases]) +
            ";console.log(JSON.stringify(c.map(x=>toHexStr(toRadioWrite({to:Number(x.node),channel:Number(x.ch),mask:BigInt(x.mask),value:BigInt(x.val),id:Number(x.pid)})))));")
        out = json.loads(subprocess.check_output(["node", f"{d}/t.js"]))
    jbad = sum(o != official(c["node"], c["ch"], c["mask"], c["val"], c["pid"]).hex() for o, c in zip(out, cases))
    print(f"panel JavaScript encoder vs official protobuf: {len(cases)} cases, {jbad} mismatches")
    status = status or jbad
sys.exit(1 if status else 0)
