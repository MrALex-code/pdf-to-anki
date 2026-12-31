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
> avant de les utiliser, surtout avec des PDF complexes ou numérisés. En mode Ollama, les réponses
restent des brouillons à vérifier ; le client se connecte uniquement au serveur
local, sans proxy ni redirection, avec une limite de réponse de 8 Mio par
section. Les PDF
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

Le format par défaut est `anki`. Avec Anki 2.1.54 ou plus récent, les directives
d'import du CSV indiquent automatiquement les champs `Front` et `Back`, le
séparateur `;` et le mode texte sans HTML. Vérifiez le mappage des deux champs
avant d'importer. Les contenus Markdown neutralisent le HTML brut et les
délimiteurs usuels de liens/embeds ; cela ne constitue pas un sandbox pour
les extensions tierces. N'ouvrez pas directement un CSV d'origine non fiable
dans un tableur.

### Importer plusieurs cours sans écraser ses anciennes fiches

Dans Anki, créez un paquet distinct pour chaque cours (ou document), choisissez
un type de note à deux champs et vérifiez que le recto et le verso correspondent
à `Front` et `Back`. Dans les options d’import :

- Pour la portée de correspondance, choisissez **type de note et paquet**,
  plutôt que le type de note seul.
- Pour les notes existantes, choisissez **préserver / ignorer** par défaut,
  et ne sélectionnez la mise à jour que si elle est intentionnelle.
- Vérifiez l’aperçu et le nombre de fiches. Si des questions identiques dans
  le même paquet ont des réponses différentes, distinguez les rectos avant
  l’import ou choisissez de créer de nouvelles notes.

Anki reconnaît les doublons en utilisant le premier champ : une question
comme « Que faut-il retenir sur Introduction ? » peut donc être identique
pour deux documents indépendants. Choisir seulement un paquet différent
n’empêche pas nécessairement la modification d’une ancienne fiche.
Voir le [manuel Anki sur les doublons](https://docs.ankiweb.net/manual/importing/text-files#duplicates-and-updating).

## Développement et tests

```bash
python -m pip install -e .
python -m pip install pytest
python -m pytest
```

## Licence

Le code de ce projet est distribué sous licence MIT. Voir [LICENSE](LICENSE).
La dépendance [PyMuPDF](https://pypi.org/project/PyMuPDF/) possède sa propre
licence (AGPL ou commerciale) ; vérifiez ses conditions selon votre usage.
