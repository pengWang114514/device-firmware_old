# Mosquitto sans carte

Le [fichier de test](mosquitto.conf) accepte les connexions locales sur
`127.0.0.1:1883`. Il ne publie aucun service sur le Wi-Fi. Les messages du test
sont fictifs. Lancer les commandes à la racine du dépôt.

Sur Debian ou Ubuntu, les paquets sont `mosquitto` et `mosquitto-clients`.
Sur Windows, installer [Mosquitto](https://mosquitto.org/download/) et ouvrir
un terminal où les trois exécutables sont dans le PATH. Si un service occupe
déjà le port, vérifier qu'il s'agit bien d'un courtier de test local. Utiliser
une seule instance. Ne pas injecter de mesures fictives sur le réseau de la carte.

Sur le PC Debian de validation, les exécutables ont été extraits localement
dans `.venv/mqtt` sans service système. Pour ce cas uniquement, dans chaque
terminal Bash, activer les chemins locaux avec les deux commandes suivantes.

```sh
export PATH="$PWD/.venv/mqtt/usr/sbin:$PWD/.venv/mqtt/usr/bin:$PATH"
export LD_LIBRARY_PATH="$PWD/.venv/mqtt/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
```

1. Dans le premier terminal, lancer le courtier avec `mosquitto -c docs/mqtt/mosquitto.conf -v`.
2. Dans le deuxième, lancer `mosquitto_sub -h 127.0.0.1 -t esp32_01/light -v -C 1`.
3. Dans le troisième, publier avec `mosquitto_pub -h 127.0.0.1 -t esp32_01/light -m '{"light_raw":1808}'` sous Bash. Sous Windows, pour éviter les différences de guillemets, enregistrer le JSON seul dans un fichier texte UTF-8 sans BOM et utiliser `-f mesure.txt` à la place de `-m` et son argument.

Le deuxième terminal doit afficher `esp32_01/light {"light_raw":1808}` puis
se fermer. Pour vérifier le chemin MCP, activer le venv puis exécuter dans ce
terminal la commande suivante. Répéter la publication une fois l'abonnement
visible dans le journal du courtier, sous cinq secondes.

```sh
python -c "from src.ai.mcp.mcp_server import control_device as c; print(c('photoresistor','read','mqtt'))"
```

Sur ce PC, le test client a reçu 1808. Lors d'un second essai par MCP sur
stdio, une publication de 1809 a renvoyé `{"light_raw":1809}`. Arrêter le
courtier de test par Ctrl+C. Pour la [carte sur le LAN](../../README.md#optional-mqtt-setup),
il faut un courtier accessible depuis la carte et le PC. Le fichier local seul
ne convient pas.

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
