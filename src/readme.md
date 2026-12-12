# Agentic IoT on ESP32: approach and results

- Team (binôme): Zhipeng WANG, Rayan TODO
- Board: ESP32-C6 (onboard RGB LED on IO8), Wi-Fi 2.4 GHz only
- PC: Windows, Arduino IDE, Python 3, Ollama

## 0. Architecture

Le PC et l’ESP32 sont connectés au même point d’accès Wi-Fi. Pour le Wi-Fi,
l’ESP32 est un client du téléphone. Pour HTTP, c’est le PC qui envoie les
requêtes. L’ESP32 joue donc le rôle de serveur HTTP et répond sur le port 80.

## 1. Réseau local, HTTP et MCP

### 1.1 Connexion au réseau

On a utilisé le partage de connexion d’un téléphone en 2,4 GHz, la bande
Wi-Fi prise en charge par notre ESP32-C6. Le téléphone donne une adresse IP
à la carte avec DHCP. On lit cette adresse sur le moniteur série.

L’adresse peut changer quand on change de réseau. On a donc mis l’URL dans
un fichier local, `board.url`. Si l’adresse change, on modifie ce fichier
sans toucher au code Python.

### 1.2 Contrat HTTP

Les requêtes du tableau n’ont pas de corps. En cas de succès, la carte répond
avec le code 200 et le type `application/json`. Au démarrage, la carte est
active et la LED est éteinte. Ici, `sleep` et `wakeup` changent seulement
une variable. Le serveur HTTP continue à répondre.

| Méthode | Chemin | Appareil / action MCP | Réponse |
|---|---|---|---|
| GET | `/api/core/sleep` | core / get_status | `{"status":"active"}` ou `{"status":"inactive"}` |
| GET | `/api/core/wakeup` | Autre lecture HTTP | Même état que ci-dessus |
| POST | `/api/core/sleep` | core / sleep | `{"status":"inactive"}` |
| POST | `/api/core/wakeup` | core / wakeup | `{"status":"active"}` |
| GET | `/api/led` | led / get_status | `{"led":"on"}` ou `{"led":"off"}` |
| POST | `/api/led/on` | led / turn_on | `{"led":"on"}` |
| POST | `/api/led/off` | led / turn_off | `{"led":"off"}` |
| GET | `/api/light` | photoresistor / read | Exemple : `{"light_raw":1808}` |

Si la méthode GET ou POST ne correspond pas au chemin, la carte et le
simulateur renvoient le code 404 avec le type `text/html`. Par exemple,
`GET /api/led/on` donne `Not found: /api/led/on`.

### 1.3 Requêtes manuelles

On utilise GET pour lire un état et POST pour le modifier. Par exemple,
`GET /api/core/sleep` donne l’état actuel de la carte. Pour la passer à
l’état `inactive`, on utilise POST avec le même chemin.

On a choisi deux commandes séparées pour allumer et éteindre la LED.
Si la LED est déjà allumée et qu’on envoie encore une fois `turn_on`,
elle reste allumée. Si on utilisait une commande qui inverse l’état
à chaque appel, un deuxième envoi éteindrait la LED.

Après avoir configuré [board.url](../README.md#build-and-run), on peut
lancer ces commandes dans PowerShell à la racine du projet.

```powershell
$base = (Get-Content src/ai/mcp/board.url -Raw).Trim()
curl.exe -X POST "$base/api/core/sleep"
curl.exe "$base/api/core/wakeup"
curl.exe -X POST "$base/api/core/wakeup"
curl.exe -X POST "$base/api/led/on"
curl.exe "$base/api/led"
curl.exe -X POST "$base/api/led/off"
```

On obtient dans l’ordre `inactive`, `inactive`, `active`, `on`, `on`, `off`.

### 1.4 Du langage naturel à la commande HTTP

On utilise le modèle local `qwen2.5:3b` avec Ollama. Le client MCP
(`ollmcp`) peut lancer le serveur Python [mcp_server.py](ai/mcp/mcp_server.py).

Au début, on avait six outils. Si on ajoutait un outil pour chaque action
de chaque appareil, on devrait souvent écrire presque le même code.
On a donc gardé un seul outil, `control_device(device, action)`.
Le premier paramètre indique quel appareil on veut utiliser. Le deuxième
indique ce qu’on veut faire.

Par exemple, quand on dit « Turn on the light », le modèle choisit
`device="led"` et `action="turn_on"`. Le serveur MCP cherche ces deux
valeurs dans [routes.json](ai/mcp/routes.json). Il trouve la méthode
`POST` et le chemin `/api/led/on`, puis il envoie la requête à la carte.

On vérifie les deux valeurs ensemble, car chaque appareil a ses propres
fonctions. Par exemple, la carte accepte `sleep`, mais la LED ne connaît
pas cette action. Si le modèle demande `led` et `sleep`, le serveur MCP
renvoie une erreur avec les choix possibles. Il n’envoie rien à la carte.

Pour ajouter une opération HTTP sans corps de requête, on ajoute la route
sur la carte et dans le simulateur. On ajoute aussi la méthode et le chemin
dans [routes.json](ai/mcp/routes.json), puis on redémarre le serveur MCP.
Il relit `board.url` à chaque appel. Si la variable d’environnement
`ESP32_BASE_URL` est définie, elle a la priorité.

### 1bis. Mesure de la lumière

On utilise une photorésistance et une résistance de 10 kΩ. On débranche
le câble USB avant de faire le montage.

```text
3V3 ── photorésistance ──┬── résistance de 10 kΩ ── GND
                         │
                       GPIO2
```

La carte lit la tension sur GPIO2. Avec ce montage, la valeur augmente
quand il y a plus de lumière. On lit une valeur brute sur 12 bits,
entre 0 et 4095. On ne donne pas de valeur en lux car on n’a pas étalonné le capteur.

On a d’abord testé le montage avec l’exemple Arduino `AnalogRead`.
On a lu environ 1808 à la lumière de la pièce, puis 131 en couvrant le capteur.
Après avoir enlevé le cache, on a lu environ 1857.

Avec le programme du projet, chaque requête `GET /api/light` lance une nouvelle
mesure. Pour refaire le test, on lance la commande suivante avant, pendant
et après avoir couvert le capteur.

```powershell
$base = (Get-Content src/ai/mcp/board.url -Raw).Trim()
curl.exe "$base/api/light"
```

Le simulateur renvoie toujours `{"light_raw":1808}`. Pour lire le capteur
avec le modèle local, on utilise le même outil MCP avec `device="photoresistor"`
et `action="read"`. Pour commander la LED, on garde `device="led"`.

Au premier essai, le modèle a confondu « Turn on the light » avec une
demande de mesure. On a remplacé le nom `light` par `photoresistor` dans
la configuration MCP et précisé le rôle de chaque appareil dans la
description de l’outil. Le chemin HTTP reste `/api/light`.

On a refait le test avec Ollama et un client Python MCP sur la vraie carte.
On a vérifié les états `on` et `off` avec `GET /api/led`. À la question « Quelle est la
luminosité ambiante ? Donne la valeur brute du capteur. », il a répondu
1809, la valeur reçue de la carte lors de cet essai.

## 2. CoAP (tag `coap`)
TODO: implementation; energy estimation method (per board state);
transmission comparison (packets, bytes) with HTTP; results table.

## 3. MQTT (tag `mqtt`)
TODO: broker, topics, role inversion compared with HTTP/CoAP; comparison.

## 4. Summary: HTTP vs CoAP vs MQTT
TODO
