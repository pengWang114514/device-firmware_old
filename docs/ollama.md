# Démonstration locale avec Ollama et MCP

Le client du dépôt sélectionne une seule action par demande. Il utilise
`qwen2.5:3b` en premier puis `qwen2.5:1.5b` si la réponse manque, si son
format est incorrect ou si le premier modèle est indisponible. Les deux
modèles utilisent le même service Ollama local. Si le service tombe, les
deux essais échouent sans envoyer de commande.

## Installation sur Windows

Depuis la racine du dépôt, avec Python 3.11 ou supérieur (testé avec 3.13),
lancer dans PowerShell :

```powershell
python install.py
$agent = "src/ai/agents/assistant.py"
$python = ".\.venv\Scripts\python.exe"
& $python $agent "Lis la luminosité via MQTT" --dry-run
```

Le script prépare `.venv`, installe les dépendances de `src/requirements.txt`
et vérifie leur cohérence. Si nécessaire, il installe Ollama via WinGet
et tente de démarrer l’application Windows. En l’absence de WinGet,
installer [Ollama pour Windows](https://ollama.com/download/windows)
puis relancer le script. Il télécharge les modèles absents (environ 2,9 Go
pour les deux). Le premier démarrage nécessite Internet. Les inférences
utilisent ensuite le service local sur 127.0.0.1, port 11434.

Le test `--dry-run` affiche le modèle et les paramètres choisis sans ouvrir
de session MCP. Pour tester la carte, suivre [la configuration de la carte
et du courtier](../README.md#optional-mqtt-setup). L’installation PC ne
modifie ni le pare-feu, ni le firmware, ni les fichiers Wi-Fi.

## Architecture

```mermaid
flowchart TB
    U["Consigne en français, chinois ou anglais"] --> A["Client Python · assistant.py"]
    A --> P["Ollama · Qwen 2.5 3B"]
    P -->|échec de sélection| F["Ollama · Qwen 2.5 1.5B"]
    P -->|action valide| V["Validation locale · confirmation des écritures"]
    F -->|action valide| V
    V -->|stdio| M["MCP · control_device"]
    M <-->|HTTP ou CoAP| E["ESP32-C6 · GPIO2 et LED"]
    M <-->|MQTT local| B["Mosquitto · PC"]
    B <-->|Wi-Fi · TCP 1883| E
    M --> R["Résultat JSON de la carte"]
```

Le client déduit le protocole de la consigne. Sans protocole explicite, il
choisit HTTP. Le modèle sélectionne une action parmi celles du fichier
`routes.json`. Vérifier les paramètres avant de confirmer une écriture
avec `YES`. Les autres réponses annulent l’écriture. Utiliser une seule
consigne à la fois. Une intention mal comprise reste possible.

## Essai sur la carte

```powershell
& $python $agent "Lis la luminosité via MQTT"
& $python $agent "Allume la LED via MQTT"
& $python $agent "Éteins la LED via MQTT"
& $python $agent "Lis la luminosité via CoAP"
```

En MQTT, les opérations autorisées sont la lecture de la photorésistance
et les deux commandes LED. Le courtier doit être actif sur le PC.
Pour HTTP et CoAP, préparer `src/ai/mcp/board.url` selon le README.
Le client affiche le JSON reçu. `light_raw` est une valeur ADC de 0 à 4095.
Le retour LED indique l’état logiciel. Si la carte ne répond pas, le client
ne renvoie pas la commande au moyen d’un autre modèle ou protocole.

## Vérifier le basculement

```powershell
& $python $agent "Lis la luminosité via MQTT" --primary absent-m2:demo
& $python -B -m unittest discover -s tests
```

Un modèle volontairement absent provoque une erreur HTTP locale suivie
d’une sélection par le modèle 1.5B. Aucun téléchargement du modèle fictif
n’est nécessaire. Une réponse explicite `unsupported` arrête la demande.
Chaque modèle est essayé au plus une fois, avec un délai de 60 s chacun.
Cette logique appartient à `assistant.py`. Elle ne change pas le comportement
du client interactif `ollmcp`.
