# Démonstration locale avec Ollama et MCP

Tout se lance à la racine du dépôt. Python 3.11 ou supérieur est nécessaire.
Pour tester uniquement MCP, utiliser `install.py --python-only` à l’étape
d’installation. Cela évite de télécharger Ollama et les modèles.

## Installation Linux

Prévoir Python avec `venv`, puis `curl`, `tar` et `zstd` si Ollama est absent.
Sur Debian ou Ubuntu, les paquets correspondants sont `python3-venv curl tar zstd`.

```sh
python3 install.py
source .venv/bin/activate
python src/ai/agents/assistant.py --capabilities
```

Le script utilise le client Ollama installé ou récupère l’archive Linux officielle
(x86-64 ou arm64) dans `.venv/ollama`. Dans ce dernier cas, le dossier contient
aussi les modèles lors d'un démarrage local sans service préexistant.
Prévoir environ 8 Go libres pour la première installation. Supprimer ce venv
supprimera aussi les modèles qui s'y trouvent.

Si aucun serveur Ollama ne tourne, l'installateur en lance un temporaire pour les
téléchargements. Après l'installation, lancer `python3 install.py --serve` dans
un autre terminal pour les requêtes en langage naturel. Le laisser ouvert,
puis l'arrêter avec Ctrl+C. Si le service tourne déjà, conserver ce service.

## Installation Windows

Dans PowerShell avec Python 3.11 ou supérieur, lancer les commandes suivantes.

```powershell
python install.py
.\.venv\Scripts\Activate.ps1
python src/ai/agents/assistant.py --capabilities
```

Le script utilise WinGet si Ollama manque et tente de démarrer l'application.
Sans WinGet, installer [Ollama pour Windows](https://ollama.com/download/windows)
puis relancer le script. Si l'activation PowerShell est indisponible, remplacer
`python` par `.\.venv\Scripts\python.exe` dans les commandes après installation.

## Essai sans ESP32

Les deux installations créent le venv, installent les dépendances, lancent
`pip check` et récupèrent les modèles manquants (environ 2,9 Go). Aucune
modification du firmware, du Wi-Fi ou du pare-feu. Mosquitto est
[optionnel et séparé](mqtt/README.md).

1. Activer le venv dans chaque terminal utilisé pour Python. Lancer
   `python -m unittest discover -s tests` pour les tests indépendants d'Ollama.
2. Démarrer le simulateur avec `python src/ai/mcp/mock_esp32.py` et le garder ouvert.
3. Dans un autre terminal, définir la cible uniquement pour cette session.
   Sous Linux, utiliser `export ESP32_BASE_URL=http://127.0.0.1:8000`.
   Sous PowerShell, utiliser `$env:ESP32_BASE_URL="http://127.0.0.1:8000"`.
4. Avec Ollama actif, essayer les commandes suivantes.

```sh
python src/ai/agents/assistant.py "Quels capteurs sont disponibles ?"
python src/ai/agents/assistant.py "Lis la luminosité ambiante"
python src/ai/agents/assistant.py "Get the light sensor reading" --primary absent-m2:demo
python src/ai/agents/assistant.py "Allume la LED"
python src/ai/agents/assistant.py "Éteins la LED"
python src/ai/agents/assistant.py "Lis la luminosité via MQTT" --dry-run
```

La découverte liste sept couples appareil/action. Les deux lectures du simulateur
renvoient `{"light_raw":1808}`. Le nom de modèle fictif force une erreur locale
puis la sélection par le 1.5B. Confirmer l'allumage avec `YES` si le plan indique
bien `led/turn_on` en HTTP. Refuser ensuite l'extinction en tapant `no`.
L'adresse `http://127.0.0.1:8000/api/led` doit toujours afficher `{"led":"on"}`.
Le dernier essai affiche le plan sans lancer MCP. Le simulateur sert uniquement HTTP.
Fermer ce terminal pour oublier la cible temporaire avant les essais sur carte.

## Architecture

```mermaid
flowchart TB
    U["Consigne en français, chinois ou anglais"] --> A["Client Python · assistant.py"]
    A -->|Liste sans IA| D["MCP · list_capabilities"]
    A --> P["Ollama · Qwen 2.5 3B"]
    P -->|échec de sélection| F["Ollama · Qwen 2.5 1.5B"]
    P -->|action valide| V["Validation locale · confirmation des écritures"]
    F -->|action valide| V
    V -->|découverte| D
    V -->|stdio| M["MCP · control_device"]
    M <-->|HTTP ou CoAP| E["ESP32-C6 · GPIO2 et LED"]
    M <-->|MQTT local| B["Mosquitto · PC"]
    B <-->|Wi-Fi · TCP 1883| E
    M --> R["Résultat JSON de la carte"]
```

Le client déduit le protocole de la consigne. Sans protocole explicite, il
choisit HTTP. Le modèle peut consulter le catalogue, choisir une action du fichier
`routes.json` ou refuser la demande. Vérifier les paramètres avant de confirmer une écriture
avec `YES`. Les autres réponses annulent l’écriture. Utiliser une seule
consigne à la fois. Une intention mal comprise reste possible.

Le client refuse quelques négations et enchaînements courants avant de consulter
le modèle. En cas de doute, formuler une seule action affirmative.
Le [benchmark des 30 consignes](ai/README.md) détaille les erreurs observées.

## Basculement

Le client essaie `qwen2.5:3b` puis `qwen2.5:1.5b` en cas de réponse manquante,
invalide ou indisponible. Chaque modèle est essayé au plus une fois, pendant
60 s maximum. Les deux utilisent Ollama sur `127.0.0.1:11434`. Une panne de ce
service empêche les deux essais. Un refus explicite `unsupported` ou un échec
après l'appel MCP ne provoque aucune nouvelle tentative. Ce mécanisme et la
confirmation concernent `assistant.py`. Le client interactif `ollmcp` reste distinct.

## Essai sur la carte

Après [configuration de la carte](../README.md#build-and-run), vérifier que
`ESP32_BASE_URL` ne surcharge plus `board.url`. Consulter d'abord le plan avec
`--dry-run` en cas de doute.

```sh
python src/ai/agents/assistant.py "Lis la luminosité via CoAP"
python src/ai/agents/assistant.py "Lis la luminosité via MQTT"
python src/ai/agents/assistant.py "Allume la LED via MQTT"
python src/ai/agents/assistant.py "Éteins la LED via MQTT"
```

En MQTT, les opérations autorisées sont la lecture de la photorésistance
et les deux commandes LED. Le courtier doit être actif sur le PC et
accessible depuis la carte. Le client affiche le JSON reçu. `light_raw` est une
valeur ADC de 0 à 4095. Le retour LED indique l'état logiciel.
