"""Run from the root with python -m docs.coap.measure and board.url set."""
import json, logging, time
from src.ai.mcp.mcp_server import control_device
logging.getLogger("httpx").setLevel(logging.WARNING)
print("group,protocol,reading,start,end,bytes,raw")
start = time.monotonic() + 2
for group in range(1,11):
    order = ("http","coap") if group % 2 else ("coap","http")
    for protocol in order:
        for i in range(1,6):
            time.sleep(max(0,start-time.monotonic()))
            t = time.time()
            data = control_device("photoresistor","read",protocol)
            end = time.time()
            raw = json.loads(data)["light_raw"]
            assert type(raw) is int and 0 <= raw <= 4095
            print(group,protocol,i,t,end,len(data.encode()),raw,sep=",",flush=True)
            start = time.monotonic() + 1
