"""Run from the repo root. Default input is the published TShark field subset."""
import csv
import json
import statistics
import sys
from pathlib import Path

here = Path(__file__).parent
source = Path(sys.argv[1]) if len(sys.argv) > 1 else here / "frames.tsv"
with source.open(encoding="utf-8-sig") as file:
    rows = list(csv.DictReader(file, delimiter="\t"))
assert len({r["tcp.stream"] for r in rows}) == 1
starts = [i for i, r in enumerate(rows) if r["mqtt.msgtype"] == "3"
          and r["mqtt.topic"] == "esp32_01/light" and not r["tcp.analysis.retransmission"]]
assert len(starts) >= 51
for i in starts[:50]:
    body = bytes.fromhex(rows[i]["mqtt.msg"])
    assert len(body) == 18 and 0 <= json.loads(body)["light_raw"] <= 4095
    assert rows[i]["tcp.srcport"] != "1883"
times = [float(rows[i]["frame.time_epoch"]) for i in starts[:51]]
print("mean interval (s)", (times[-1] - times[0]) / 50)

def size(frames):
    return sum(int(r["frame.len"]) for r in frames)

setup = rows[:starts[0]]
print("setup", len(setup), size(setup))
steady = rows[starts[0]:starts[50]]
print("50 samples", len(steady), size(steady), "retransmissions",
      sum(bool(r["tcp.analysis.retransmission"]) for r in steady))
groups = [size(rows[starts[i]:starts[i+5]]) for i in range(0, 50, 5)]
print("groups", groups, "trimmed mean", statistics.mean(sorted(groups)[1:-1])/5)
for i, r in enumerate(rows):
    if r["mqtt.msgtype"] == "12":
        print("keepalive window",size(rows[i:next(j for j in starts if j > i)]))
# This WLAN capture has a 14-byte Ethernet header and IPv4.
tx = sum(int(r["frame.len"])-14 for r in steady if r["tcp.srcport"] != "1883")/50
rx = (size(steady)-14*len(steady))/50-tx
radio = {"mqtt": (tx*8/54, rx*8/54)}
with (here.parent / "coap" / "energy.csv").open() as f:
    for row in csv.DictReader(f):
        if row["scenario"] == "clocks_off":
            radio[row["protocol"]] = float(row["tx_proxy_us"]), float(row["rx_proxy_us"])
for name, (tx_us, rx_us) in radio.items():
    print(name, "tx/rx us", tx_us, rx_us, "radio proxy uJ",3.3*(300*tx_us+78*rx_us)/1000)
