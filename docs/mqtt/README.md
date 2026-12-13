# MQTT measurement, ESP32-C6

From the repository root run `python docs/mqtt/analyze.py` (standard library).
The reference totals are in `../coap/transmissions.csv`. The radio model
uses the separate timing run in `../coap/energy.csv`. See [rapport.pdf](rapport.pdf).

To repeat, capture the WLAN interface on the broker PC before starting
Mosquitto. Limit capture to the board and broker addresses and TCP 1883.
Start with a disconnected board, no other publishers and no LED commands.
Allow one connection, its command subscription and at least 51 light samples.
Stop before a disconnect. Export these TShark fields as tab-separated text
with a header and one occurrence per field. For example, in PowerShell
set the three variables to the local interface number and two lab addresses.

```powershell
tshark -n -i $nic -f "host $board and host $broker and tcp port 1883" -a duration:85 -T fields -E header=y -E occurrence=f -e frame.number -e frame.time_epoch -e frame.len -e tcp.srcport -e tcp.stream -e tcp.analysis.retransmission -e mqtt.msgtype -e mqtt.topic -e mqtt.msg | Set-Content -Encoding utf8 run.tsv
python docs/mqtt/analyze.py run.tsv
```

The published subset replaces the ephemeral source port with "board" and
empty payloads with "-". The script assumes IPv4, a 14-byte link header,
one unfragmented PUBLISH per data segment and 18-byte JSON readings, as
observed here. It includes every frame from the first PUBLISH up to but
excluding the 51st. This gives ten consecutive groups of five, including
TCP acknowledgements. Inspect the trace before applying this method to
a different packet layout. No sequence number in the JSON means we count
received samples only. This capture cannot prove zero application loss.
