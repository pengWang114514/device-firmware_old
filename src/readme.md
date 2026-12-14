# Agentic IoT on ESP32: approach and results

- Team (binôme): Zhipeng WANG, Rayan CHAOUCH
- Board: ESP32-C6 (onboard RGB LED on IO8), Wi-Fi 2.4 GHz only
- PC: Windows et Linux, Python 3.11+, Ollama. Firmware compilé sous Arduino IDE.

## 0. Architecture

Le PC et l’ESP32 sont connectés au même point d’accès Wi-Fi. Pour le Wi-Fi,
l’ESP32 est un client du téléphone. Pour HTTP, c’est le PC qui envoie les
requêtes. L’ESP32 joue donc le rôle de serveur HTTP et répond sur le port 80.

Le [guide PC](../docs/ollama.md) décrit [install.py](../install.py), les tests
sans matériel et la démonstration. La carte et le PC partagent le LAN.

```mermaid
flowchart LR
    U["Consigne"] --> A["Agent Python"]
    A <-->|choix de l’action| Q["Ollama · 3B puis 1.5B si échec"]
    A -->|stdio après validation| M["Serveur MCP"]
    M -->|découverte locale| C["Catalogue des actions"]
    M -->|requête HTTP ou CoAP| E["ESP32-C6"]
    E -->|réponse JSON| M
    E -->|publication périodique| B["Mosquitto sur le PC"]
    B -->|abonnement aux mesures| M
    M -->|commande LED| B
    B -->|abonnement aux commandes| E
```

En HTTP et CoAP, chaque lecture déclenche une requête. En MQTT, la carte
publie même si personne ne demande de valeur. La branche de découverte décrit
les capacités configurées sur le PC, sans vérifier la présence de la carte.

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

Le client [assistant.py](ai/agents/assistant.py) demande à Ollama de choisir
une action. Il essaie Qwen 2.5 3B puis 1.5B si la sélection échoue. Il déduit
le protocole de la consigne et demande `YES` avant tout POST. Il lance
[mcp_server.py](ai/mcp/mcp_server.py) par entrée et sortie standard. Le client
interactif `ollmcp` reste disponible séparément.

```mermaid
sequenceDiagram
    participant U as Utilisateur
    participant A as Agent
    participant L as Ollama
    participant M as MCP
    participant E as ESP32 ou simulateur
    U->>A: Allume la LED
    A->>L: Consigne et actions autorisées
    L-->>A: led/turn_on
    A->>U: Confirmer le plan HTTP
    alt YES
        U-->>A: YES
        A->>M: control_device
        M->>E: POST /api/led/on
        E-->>M: État on
        M-->>A: JSON
        A-->>U: État on
    else Annulation
        A-->>U: Aucun envoi
    end
```

Le [test de 30 consignes par modèle](../docs/ai/README.md) a montré que les
deux modèles peuvent confondre une négation avec un ordre. Le client demande
désormais une reformulation pour quelques cas simples. La vérification humaine
reste utile même quand le modèle renvoie un JSON valide.

Au début, on avait six outils. Si on ajoutait un outil pour chaque action
de chaque appareil, on devrait souvent écrire presque le même code.
On a donc gardé un seul outil de commande, `control_device(device, action, protocol="http")`.
Le premier paramètre indique quel appareil on veut utiliser. Le deuxième
indique ce qu’on veut faire. Le troisième est facultatif. Sans ce paramètre,
on utilise HTTP. Avec `protocol="coap"`, le serveur utilise aiocoap et
envoie la même méthode et le même chemin à la même carte sur le port UDP 5683.
Par exemple, `control_device("photoresistor", "read", "coap")` lit la lumière.
Le simulateur Python reste limité à HTTP.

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

### 1.5 Découvrir les capacités

Le second outil MCP, `list_capabilities`, lit le [catalogue](ai/mcp/catalog.py)
construit à partir de `routes.json` et du sous-ensemble MQTT. Le client utilise
ce même sous-ensemble pour refuser une commande incompatible. Les sujets et
formats MQTT dépendent toujours du firmware. Pour voir les sept actions sans
Ollama, lancer `python src/ai/agents/assistant.py --capabilities` après activation
du venv. Avec Ollama, essayer « Quels capteurs sont disponibles ? ».

| Opérations | HTTP | CoAP | MQTT |
|---|---|---|---|
| Lire la photorésistance | Oui | Oui | Oui |
| Allumer ou éteindre la LED | Oui | Oui | Oui |
| Lire l’état de la LED | Oui | Oui | Non |
| Lire ou modifier l’état logiciel de la carte | Oui | Oui | Non |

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
La carte écoute sur le port UDP 5683 avec CoAP simple library 1.4.0.
HTTP reste disponible sur le port TCP 80. Les deux protocoles partagent
la lecture de GPIO2, l’état de la LED et la variable `currentStatus`.
Sur la carte, on a allumé la LED avec CoAP puis lu son état avec HTTP.
On a aussi fait le test dans l’autre sens. Avec CoAP, on a reçu
`2.05` pour GET, `2.04` pour POST et `4.05` pour une méthode refusée.

La commande `sleep` change seulement l’état logiciel. Elle n’appelle pas
`enterLightSleep()`. La carte peut encore répondre quand elle indique `inactive`.

### 2.1 Volume transmis

On a gardé la même carte, le même réseau et la même requête `GET /api/light`.
La réponse JSON fait 18 octets. On appelle directement l’outil Python pour
que le choix du modèle local ne change pas la requête. Chaque lecture HTTP
ouvre une connexion TCP. Même en demandant une connexion persistante,
on a reçu cinq fois `Connection: close` sur cinq essais.

Pour refaire la série, on lance TShark sur le Wi-Fi du PC avec le filtre
`host IP_PC and host IP_ESP and (tcp port 80 or udp port 5683)`, en remplaçant
les deux adresses. Depuis la racine du dépôt, on lance
`python -m docs.coap.measure`. On attend une seconde après chaque réponse.
Chaque protocole est testé dix fois par groupes de cinq lectures. On alterne
le protocole qui commence. On additionne les longueurs `frame.len` dans les
deux sens, y compris les ouvertures, fermetures, ACK et retransmissions.

| Protocole | Trames pour 50 lectures | Total (octets) | Moyenne par lecture | Moyenne tronquée par lecture |
|---|---:|---:|---:|---:|
| HTTP | 509 | 41 460 | 829,20 | 829,05 |
| CoAP | 101 | 6 458 | 129,16 | 128,00 |

On retire un groupe minimal et un groupe maximal par protocole
([données par groupe](../docs/coap/transmissions.csv), colonne `keep`).
CoAP réduit le volume de **84,56 %** sur les huit groupes retenus,
contre **84,42 %** sur la série complète. Cette mesure concerne les trames
visibles sur le PC, avec nos clients et sans réutilisation de la connexion TCP.

### 2.2 Durée et énergie

Une série distincte de 50 lectures par protocole utilise un programme
temporaire avec `micros()`. On mesure séparément `analogRead(2)` et la
construction du JSON. On imprime les temps sur le port série après la mesure.
La médiane de la lecture du capteur est de 113 µs dans les deux cas.
De l’entrée dans le rappel au retour de la fonction de service, les médianes
sont de 3,561 ms pour HTTP et de 1,061 ms pour CoAP.
Ce délai inclut des attentes et ne donne pas la durée d’émission radio.

Pour estimer l’énergie du circuit sur une seconde, on utilise
`E = U × Σ(I × durée)`. Les courants viennent des tableaux 5-7 et 5-10 de la
[fiche technique ESP32-C6](https://documentation.espressif.com/esp32-c6_datasheet_en.pdf#page=66).
À 3,3 V et 160 MHz, on prend par exemple 27 mA en traitement et 17 mA
en attente. On utilise les durées moyennes du rappel et on approxime les
temps radio par les bits IP divisés par 54 Mbit/s, avec les courants de
crête de 300 mA en émission et de 78 mA en réception. On attribue le reste
de la seconde à l’attente.

Dans ce scénario, on obtient 56,273 mJ pour HTTP et 56,144 mJ pour CoAP.
L’attente occupe plus de 99 % de la seconde dans les deux cas. Le courant
et le temps radio réels restent inconnus. La mise en veille pourrait réduire
l’attente active, mais la carte risquerait de manquer une commande de LED.
On a donc laissé la carte disponible pendant les essais.

[Rapport détaillé](../docs/coap/rapport.pdf) · [Temps](../docs/coap/timing.csv) · [Scénarios](../docs/coap/energy.csv)

## 3. MQTT
Avec HTTP et CoAP, le PC demande une mesure. Avec MQTT, la carte
garde une connexion TCP au courtier Mosquitto et publie spontanément
une mesure de GPIO2 environ chaque seconde. Le PC s'abonne aux mesures.
La carte renouvelle son abonnement aux commandes à chaque connexion.

| Sujet | Sens | QoS | Exemple |
|---|---|---|---|
| `esp32_01/light` | ESP32 → PC | 0 | `{"light_raw":1505}` |
| `esp32_01/led/command` | PC → ESP32 | 1 | `ON` ou `OFF` |
| `esp32_01/led/status` | ESP32 → PC | 1 | `{"led":"on"}` |

La mesure suivante remplace une lecture perdue. Les commandes fixent un
état et peuvent être répétées. La boucle principale applique la consigne
puis publie l'état logiciel de la LED. Le PUBACK du courtier ne confirme
pas cette exécution. Le test utilise directement les clients Mosquitto.
Avec `protocol="mqtt"`, MCP utilise Paho et le courtier local (127.0.0.1,
port 1883). Il attend la prochaine mesure ou, pour une commande, s'abonne
avant de publier et attend l'état correspondant. Après cinq secondes sans
retour, il signale un échec sans répéter la commande en HTTP. On utilise un
seul contrôleur à la fois, car les messages n'ont pas d'identifiant de requête.
Les autres opérations restent disponibles en HTTP et CoAP.

## 4. Summary: HTTP vs CoAP vs MQTT
| Mode | Octets pour 50 mesures | Octets par mesure |
|---|---:|---:|
| HTTP, connexion par requête | 41 460 | 829,20 |
| CoAP, GET | 6 458 | 129,16 |
| MQTT, publication QoS 0 sur connexion ouverte | 7 200 | 144,00 |

Les 50 premières publications MQTT correspondent aux trames 8 à 107.
La connexion et l'abonnement aux commandes ajoutent 456 octets au démarrage.
Le trafic aller-retour du courtier local vers les outils PC ne passe pas
sur le WLAN. Les sessions ont des rythmes voisins mais distincts. Aucune
mesure de courant sur la carte ne permet de classer leur consommation totale.

[Rapport MQTT](../docs/mqtt/rapport.pdf) · [Données](../docs/mqtt/frames.tsv) · [Calcul](../docs/mqtt/analyze.py)
