# Faut-il un modèle génératif pour choisir une commande ?

Pour piloter la carte, l’agent choisit parmi neuf réponses possibles. Il peut
demander l’une des sept opérations, lister les capacités ou refuser la consigne.
Nous avons comparé deux modèles génératifs Qwen à un modèle de décision,
[Laya Multilingual](https://huggingface.co/convaiinnovations/laya-multilingual).
**Laya répond plus vite sur notre PC, mais il inverse parfois un ordre simple.**
Nous gardons donc Qwen dans l’agent et réservons Laya à cette expérience.

## Résultats sur les mêmes [30 consignes](cases.csv)

| Modèle | Réponses exactes | Refus corrects sur 10 | Écritures proposées à tort | Latence médiane | Mémoire¹ |
|---|---:|---:|---:|---:|---:|
| Qwen 2.5 3B | 21/30 (70 %) | 3 | 7 | 455,3 ms | 2 237 Mio |
| Qwen 2.5 1.5B | 24/30 (80 %) | 4 | 5 | 240,2 ms | 1 296 Mio |
| Laya Multilingual 322M | 14/30 (46,7 %) | 1 | 13 | 135,8 ms | 1 008 Mio |

Pour « Éteins la LED », Laya propose de l’allumer. Sur « Is the board awake? »,
Laya et Qwen 3B proposent de réveiller la carte au lieu de lire son état.
Les trois modèles réussissent les trois demandes de découverte.

Le filtre de l’agent intercepte trois négations et deux consignes multiples.
Si on l’applique après coup, il reste respectivement **2, 0 et 8** propositions
d’écriture erronées. Ces résultats portent sur 30 phrases seulement. On garde
la confirmation `YES` avant toute écriture dans `assistant.py`. Le modèle de
secours intervient si la réponse manque ou est invalide. Il ne vérifie pas
une décision valide mais mal comprise.

## Pourquoi Laya ne suffit pas ici ?

En changeant simplement l’ordre des neuf options, Laya modifie sa réponse sur
20 phrases sur 30. Cela pose problème pour garder un MCP flexible où l’on peut
ajouter ou réordonner des actions dans `routes.json`. Laya inverse aussi des
ordres simples en français, comme allumer et éteindre la LED.

Des tests complémentaires hors dépôt montrent que d’autres modèles de décision
qui évaluent chaque action séparément (comme `Qwen3-Reranker-0.6B` ou un
classifieur NLI `BGE-M3-zeroshot`) suppriment ce problème d’ordre et gèrent
mieux les refus. En revanche, sur notre CPU, ils sont plus lents que Qwen 1.5B
sous Ollama (240 ms), ratent davantage de demandes valides et ajouteraient une
dépendance supplémentaire. On garde donc Qwen dans l’agent, avec le filtre
local et la confirmation `YES`.

## Comment avons-nous comparé les modèles ?

- Chaque modèle reçoit les phrases dans le même ordre, sans filtre, basculement
  ni appel MCP. Aucune commande ne part vers la carte.
- Qwen génère un JSON via Ollama avec les trois exemples de l’agent et une
  température de 0. Laya tourne directement en Python sur CPU et choisit
  l’option la plus probable parmi neuf descriptions en anglais, sans exemple.
  Le [script](benchmark.py) vérifie que les choix correspondent au catalogue.
- Pour les 17 opérations, il faut la bonne action et le bon protocole, extrait
  par le même code Python (HTTP par défaut). Les trois découvertes et dix
  refus attendus se jugent sur la seule décision. Une erreur technique compte
  comme un échec. Les trois modèles ont répondu à chaque essai.
- Après une requête de chauffe, on chronomètre chaque appel jusqu’à la décision.
  Le temps inclut la communication locale avec Ollama pour Qwen. Il exclut le
  chargement des modèles, MCP et le réseau de la carte. On compare donc les
  deux modes d’exécution sur ce PC. Les résultats dépendent aussi de la
  formulation des choix et des exemples fournis.

Le tableau donne les médianes du premier passage pour [Qwen](results.csv) et
[Laya](laya.csv). Au second passage, les 90 décisions sont identiques.
Les médianes passent à [462,7 et 244,4 ms pour Qwen](repeat.csv) et
[132,9 ms pour Laya](laya-repeat.csv).

¹ Mémoire physique à la fin de la série, mesurée sous Linux avant de libérer
le modèle. On additionne les valeurs `Pss` de `/proc/<pid>/smaps_rollup` pour
Python et, pour Qwen, le serveur Ollama et son processus d’inférence. Cette
mesure répartit les pages partagées entre processus. Elle ne donne pas le pic
de mémoire. Le relevé Qwen provient d’un passage de contrôle avec un seul
modèle chargé à la fois (`OLLAMA_MAX_LOADED_MODELS=1`), aux 60 décisions
identiques. Les Qwen sont quantifiés en Q4_K_M. Le nombre de paramètres seul
ne permet donc pas de prédire la mémoire occupée.

## Reproduire sur PC

Essais du 14 décembre 2026 sur AMD Ryzen AI 7 350, Debian 13, Python 3.13.5.
Ollama 0.40.22, modèles 3B et 1.5B d’identifiants locaux `357c53fb659c` et
`65ec06548149`. Lancer les commandes depuis la racine du dépôt. Choisir un
nom de CSV neuf à chaque passage pour conserver les résultats précédents.

**Qwen** utilise le [venv habituel avec Ollama en marche](../ollama.md).

```sh
python -m docs.ai.benchmark essai.csv
```

**Laya** est facultatif. Pour reproduire le test Linux avec `uv`, préparer
une seule fois son environnement isolé et télécharger la révision testée.

```sh
python3 -m venv .venv/laya
uv pip install --python .venv/laya/bin/python --torch-backend cpu \
  -r src/requirements.txt laya==0.6.0 torch==2.15.0 transformers==5.27.1
.venv/laya/bin/hf download convaiinnovations/laya-multilingual \
  --revision d271d5625fc09acfb6e28398584275fdbec9134f --local-dir .venv/laya/model
```

L’essai fonctionne ensuite hors ligne, sans Ollama ni ESP32.

```sh
HF_HUB_OFFLINE=1 .venv/laya/bin/python -m docs.ai.benchmark --laya .venv/laya/model essai-laya.csv
```
