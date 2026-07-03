# Gestionnaire de Projets

Application web locale inspirée de Monday.com pour gérer des projets Arduino, Raspberry Pi et logiciels.

## Fonctionnalités

* **5 vues** : Tableau, Kanban, Calendrier, Timeline/Gantt, Dashboard
* **Dashboard** avec statistiques, graphique donut, tâches en retard, suivi du temps
* **Kanban** avec drag \& drop
* **Calendrier** mensuel avec deadlines et dates de début
* **Timeline/Gantt** avec barres de durée
* **Suivi du temps** par tâche (chronomètre intégré)
* **Estimations** en heures
* **Dépendances** entre tâches
* **Composants/matériel** par projet (idéal Arduino/RPI)
* **Filtres avancés** : priorité, statut, type, tri
* **Sauvegarde locale** dans le dossier `data/` (un sous-dossier par projet)

## Installation

1. Cloner le repo
2. Copier les fichiers dans le dossier de votre choix
3. Double-cliquer sur `start.bat`
4. Le navigateur s'ouvre sur `http://localhost:8742`

## Prérequis

* Python 3.x

## Tests automatisés

Le backend (`server.py`) est couvert par une suite de tests unitaires et d'intégration (`test_server.py`) : sanitisation des noms de fichiers/dossiers, lecture/écriture JSON, sauvegarde/chargement des projets, et vérification du CORS (Origin) et de la protection anti path-traversal via de vraies requêtes HTTP sur un port de test dédié.

```
venv\Scripts\python.exe -m unittest test_server -v
```

Ces tests n'utilisent jamais vos données réelles : ils redirigent temporairement le stockage vers un dossier temporaire.

## Structure

```
gestion_projets/
├── index.html      # Interface web
├── server.py       # Serveur Python local
├── start.bat       # Lanceur Windows
└── data/           # Données (créé automatiquement, un dossier par projet)
```

> ⚠️ Les données personnelles (`data/`, `archives/`, `historique.json`, `settings.json`, `tuto.txt`, `backup_config.json`) sont ignorées par git.

