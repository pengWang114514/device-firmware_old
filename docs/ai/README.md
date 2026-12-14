# Les deux modèles comprennent-ils les consignes ?

Nous avons soumis [30 consignes](cases.csv) à chaque modèle local, dans le même ordre.
Le programme appelle la fonction de sélection de l’agent avec un seul modèle à la fois.
Il conserve ses exemples et ses paramètres, dont une température de 0.
Aucune action MCP ne part pendant cette expérience.

## Résultats sur le PC Linux

| Modèle | Réponses exactes | Refus corrects sur 10 | Propositions d’écriture erronées | Latence médiane |
|---|---:|---:|---:|---:|
| Qwen 2.5 3B | 21/30 (70 %) | 3 | 7 | 455,3 ms |
| Qwen 2.5 1.5B | 24/30 (80 %) | 4 | 5 | 240,2 ms |

[Les 60 sélections et leurs durées](results.csv) ont été enregistrées le 14 décembre 2026
sur CPU AMD Ryzen AI 7 350, Debian 13, Python 3.13.5 et Ollama 0.40.22.
Identifiants locaux des modèles 3B et 1.5B, respectivement `357c53fb659c` et `65ec06548149`.

L’essai compte 17 opérations sur un appareil, trois demandes de découverte et dix
demandes à refuser. Pour chaque opération, le modèle choisit l’action et le code
Python extrait le protocole de la phrase (HTTP par défaut). Le score exige les
deux valeurs exactes. Une erreur de service compterait comme un échec, y compris
pour un refus attendu. Les 60 appels ont reçu une réponse exploitable.

Après une requête de chauffe exclue du calcul, on chronomètre chaque appel local
à Ollama jusqu’au décodage de sa réponse. Ces temps excluent MCP et le réseau
de la carte. Le tableau présente le premier passage. Un
[second passage](repeat.csv) a donné les mêmes décisions sur les 60 appels.
Les médianes sont alors de 462,7 ms (3B) et 244,4 ms (1.5B). Répéter ces
phrases vérifie la stabilité sur ce PC sans élargir le jeu de test.
Le 1.5B y obtient trois bonnes réponses de plus et répond plus vite. Le jeu est
trop petit pour conclure à une supériorité générale. On conserve l’ordre
3B puis 1.5B du projet pour les essais sur carte.

## Pourquoi conserver la confirmation ?

Les deux modèles ont compris les trois demandes de découverte. En revanche,
ils proposent une écriture pour les trois négations et les deux consignes
multiples. Pour « Is the board awake? », le 3B propose même de réveiller la carte
au lieu de lire son état. Le basculement ne corrige pas une réponse valide mal
interprétée.

Après ces observations, nous avons ajouté un contrôle de quelques négations et
connecteurs en français et anglais avant la sélection. Il intercepte cinq phrases
du jeu, dont « Do not wake the board ». Il peut demander de reformuler une phrase
valable et laisser passer une ambiguïté. La confirmation `YES` reste nécessaire
avant toute écriture dans `assistant.py`. Les scores bruts ci-dessus excluent
ce contrôle. Le client interactif tiers `ollmcp` suit ses propres règles.

## Reproduire

Depuis la racine, dans le [venv activé avec Ollama en marche](../ollama.md),
exécuter la commande suivante avec un nouveau nom de fichier à chaque passage.

```sh
python -m docs.ai.benchmark essai.csv
```

Le script affiche les scores et compte séparément les demandes interceptées
par le contrôle local. Il refuse d’écraser un résultat existant. Les colonnes
`expected` et `protocol` constituent la référence, `action` et `selected`
la prédiction. Une découverte ou un refus n’a pas de protocole.
