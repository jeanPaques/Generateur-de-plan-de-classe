# Plan de classe - version professeur

Application Python modulaire pour generer, visualiser, modifier et exporter un plan de classe dans une salle a 4 rangees et 3 colonnes de bancs.

Le projet est volontairement transparent :

- la salle est decrite dans un fichier JSON lisible,
- la liste des eleves est dans un CSV,
- les contraintes sont centralisees dans un moteur explicite,
- les contraintes se modifient directement dans l'application Tkinter.

## 1. Fonctionnalites

- generation automatique d'un plan aleatoire compatible avec les contraintes,
- gestion des absences,
- placements imposes devant ou au fond,
- restrictions par colonnes,
- interdictions et obligations d'etre cote a cote,
- verrouillage d'une place precise,
- affichage visuel de la salle et des coordonnees `(row, column, seat_index)`,
- glisser-deposer pour permuter des eleves,
- verification des contraintes sur le plan courant,
- export en PDF, PNG/JPEG, CSV et Excel.

## 2. Structure du projet

```text
plan_classe/
|-- config/
|   |-- room_layout.json
|   `-- constraints.json
|-- data/
|   `-- students.csv
|-- src/
|   `-- plan_classe/
|       |-- app.py
|       |-- config_loader.py
|       |-- models.py
|       |-- constraints/
|       |   |-- engine.py
|       |   `-- rules.py
|       |-- exporters/
|       |   |-- image_exporter.py
|       |   |-- pdf_exporter.py
|       |   `-- tabular_exporter.py
|       |-- services/
|       |   |-- planner_service.py
|       |   `-- rendering.py
|       `-- ui/
|           `-- main_window.py
|-- tests/
|   `-- test_constraint_engine.py
|-- main.py
|-- pyproject.toml
`-- requirements.txt
```

## 3. Modele de salle

Le fichier [config/room_layout.json](/C:/Users/jpaqu/Documents/programmation/perso/plan_classe/config/room_layout.json) decrit :

- les 4 rangees,
- les 3 colonnes `left`, `center`, `right`,
- le nombre de places par banc : 2 / 3 / 2,
- la position du bureau professeur.

Chaque siege est converti en coordonnee abstraite unifiee :

```text
(row, column, seat_index)
```

Exemples :

- `(1, "left", 1)` = premiere place du banc gauche en rangee 1,
- `(4, "center", 3)` = troisieme place du banc central en rangee 4.

## 4. Format des contraintes

Le fichier [config/constraints.json](/C:/Users/jpaqu/Documents/programmation/perso/plan_classe/config/constraints.json) reste le support de persistance, mais les contraintes se modifient maintenant depuis l'application via le bouton `Contraintes`.

Exemple :

```json
{
  "front_rows": [1, 2],
  "back_rows": [3, 4],
  "absent_students": ["Emma"],
  "not_adjacent": [["Jean", "Lorenzo"]],
  "must_be_adjacent": [["Ikram", "Zainab"]],
  "front_students": ["Nisrine"],
  "back_students": ["Yassine"],
  "column_restrictions": {
    "Amir": {
      "allowed": ["center"],
      "forbidden": []
    }
  },
  "locked_seats": [
    {
      "student": "Sara",
      "seat": {
        "row": 1,
        "column": "left",
        "seat_index": 1
      }
    }
  ]
}
```

Signification :

- `front_rows` et `back_rows` definissent les zones "devant" et "fond",
- `not_adjacent` interdit deux eleves sur des places adjacentes du meme banc,
- `must_be_adjacent` exige deux eleves cote a cote sur le meme banc,
- `column_restrictions` accepte `allowed` et `forbidden`,
- `locked_seats` impose un eleve sur une coordonnee exacte.

## 5. Moteur de contraintes

Le coeur du projet se trouve dans [engine.py](/C:/Users/jpaqu/Documents/programmation/perso/plan_classe/src/plan_classe/constraints/engine.py) et [rules.py](/C:/Users/jpaqu/Documents/programmation/perso/plan_classe/src/plan_classe/constraints/rules.py).

### Strategie de generation

Le solveur fonctionne en etapes simples et explicites :

1. Charger la salle, les eleves et les contraintes.
2. Verifier que la configuration est coherente.
3. Construire le domaine autorise de chaque eleve.
4. Pre-affecter les places verrouillees.
5. Resoudre d'abord les eleves impliques dans des contraintes relationnelles.
6. Completer les autres placements via un matching biparti aleatoire.
7. Valider integralement le plan produit.

### Pourquoi cette approche

- les contraintes "unaires" sont traitees directement dans les domaines de places,
- les contraintes "relationnelles" restent lisibles via des regles separees,
- la generation reste aleatoire, mais jamais opaque,
- la validation finale garantit qu'aucune contrainte active n'est ignoree.

## 6. Interface graphique

L'interface Tkinter propose :

- un plan visuel de la salle,
- quatre actions compactes :
  `Generer`, `Contraintes`, `Appliquer`, `Exporter`,
- le glisser-deposer pour permuter deux places,
- un panneau de synthese de la configuration active,
- un panneau de controle listant les violations detectees.

## 7. Installation

### Option simple

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

### Option package editable

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e .
python main.py
```

## 8. Lancer les tests

```powershell
python -m unittest discover -s tests -v
```

## 9. Modifier le projet

### Changer la salle

Modifier [room_layout.json](/C:/Users/jpaqu/Documents/programmation/perso/plan_classe/config/room_layout.json) :

- nombre de rangees,
- colonnes,
- capacite de chaque banc,
- metadonnees de position du professeur.

Le modele de sieges sera regenere automatiquement.

### Changer la liste des eleves

Modifier [students.csv](/C:/Users/jpaqu/Documents/programmation/perso/plan_classe/data/students.csv) en gardant une colonne `name`.

### Changer les contraintes

Ouvrir l'application puis cliquer sur `Contraintes`.

Les modifications :

- sont appliquees directement dans l'interface,
- sont revalidees par le moteur,
- sont enregistrees automatiquement dans [constraints.json](/C:/Users/jpaqu/Documents/programmation/perso/plan_classe/config/constraints.json).

## 10. Notes techniques

- L'application peut fonctionner sans export image/PDF/Excel tant que l'on ne clique pas sur ces formats.
- `Pillow` est requis pour PNG/JPEG.
- `reportlab` est requis pour PDF.
- `openpyxl` est requis pour Excel.
- Le CSV n'utilise que la bibliotheque standard.

## 11. Fichiers importants

- [main.py](/C:/Users/jpaqu/Documents/programmation/perso/plan_classe/main.py) : point d'entree.
- [models.py](/C:/Users/jpaqu/Documents/programmation/perso/plan_classe/src/plan_classe/models.py) : objets metier.
- [planner_service.py](/C:/Users/jpaqu/Documents/programmation/perso/plan_classe/src/plan_classe/services/planner_service.py) : coordination applicative.
- [main_window.py](/C:/Users/jpaqu/Documents/programmation/perso/plan_classe/src/plan_classe/ui/main_window.py) : interface graphique.
- [engine.py](/C:/Users/jpaqu/Documents/programmation/perso/plan_classe/src/plan_classe/constraints/engine.py) : solveur et validation.
