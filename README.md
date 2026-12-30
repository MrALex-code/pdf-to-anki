# pdf-to-anki

`pdf-to-anki` est un outil CLI open source qui transforme le texte de vos PDF
de cours en fiches de révision importables dans Anki (CSV) ou lisibles dans
Obsidian et Notion (Markdown).

## Fonctionnalités

- Extraction du texte avec PyMuPDF et suppression des en-têtes/pieds de page
  répétés.
- Découpage heuristique en sections logiques.
- Génération locale par défaut : questions sur les sections, définitions et
  listes à puces. Aucune IA et aucun accès réseau dans ce mode.
- Option Ollama pour générer des cartes reformulées avec un modèle local.
- Export CSV UTF-8 séparé par `;`, et export Markdown structuré.

> Les heuristiques produisent des brouillons de révision : relisez les cartes
> avant de les utiliser, surtout avec des PDF complexes ou numérisés. Les PDF
> constitués uniquement d'images nécessitent une reconnaissance OCR préalable.

## Installation

Python 3.10 ou plus récent est requis.

```bash
python -m venv .venv
source .venv/bin/activate  # Windows : .venv\Scripts\activate
python -m pip install .
```

Pour exécuter sans installer le point d'entrée :

```bash
python -m src.cli cours.pdf
```

## Utilisation

```bash
# Mode hors ligne, crée cours.csv à côté du PDF
pdf-to-anki cours.pdf

# Choisir explicitement le format ou le fichier de sortie
pdf-to-anki cours.pdf --format anki --output revision.csv
pdf-to-anki cours.pdf --format md --output revision.md

# Générer les deux formats : --output sert de préfixe
pdf-to-anki cours.pdf --format both --output revisions
# Produit revisions.csv et revisions.md

# Utiliser Ollama installé et lancé en local (http://localhost:11434)
ollama pull llama3.2
pdf-to-anki cours.pdf --ollama llama3.2 --format both
```

Le format par défaut est `anki`. L'import Anki utilise les champs `Front` et
`Back`; sélectionnez `;` comme séparateur si Anki ne le détecte pas
automatiquement.

## Développement et tests

```bash
python -m pip install -e .
python -m pip install pytest
python -m pytest
```

## Licence

Ce projet est distribué sous licence MIT. Voir [LICENSE](LICENSE).
