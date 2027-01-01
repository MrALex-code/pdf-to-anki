# Cartéclat · PDF to Anki

![Cartéclat : du cours aux cartes](docs/assets/carteclat-banner.svg)

Cartéclat transforme localement le texte de vos PDF de cours en fiches de révision importables dans Anki (CSV) ou lisibles dans Obsidian et Notion (Markdown). Le moteur et la commande historique `pdf-to-anki` restent disponibles. Aucun compte, abonnement ou API payante.

## Fonctionnalités

- Atelier graphique en français : choix du PDF, génération, aperçu modifiable, cartes à ignorer/supprimer et alertes de rectos identiques.
- Brouillon JSON enregistré/restauré volontairement, sans le PDF original ni synchronisation.
- Export depuis le navigateur, sans écrasement du PDF.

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

## Installation et lancement

### Démarrer en une étape

Télécharge et décompresse le dépôt, avec Python 3.10 ou plus récent déjà installé.

- **Windows :** double-clique sur `Lancer_Carteclat.cmd`.
- **macOS / Linux :** ouvre le dossier dans un terminal et lance `python3 launch.py`.

Au premier lancement, le script demande ton accord avant de créer `.venv` et d’installer les dépendances gratuites. Ensuite, il ouvre Cartéclat sans réinstaller les dépendances tant que leur configuration n’a pas changé. Aucun PDF ni modèle IA n’est traité au démarrage. Si une dépendance est cassée, lance `python launch.py --repair` (ou `python3` sur macOS/Linux) pour proposer une réinstallation ; `--setup-only` prépare sans ouvrir l’application.

Le lancement manuel d’origine reste disponible pour les utilisateurs avancés :

**Windows (PowerShell)**

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\carteclat.exe
```

**macOS / Linux**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/carteclat
```

Le navigateur s'ouvre automatiquement sur une adresse `http://127.0.0.1:PORT`, unique pour cette exécution. Si nécessaire, utilise `carteclat --no-browser` (avec le chemin de la commande ci-dessus) et ouvre l'adresse affichée manuellement. Arrête le serveur avec Ctrl+C dans le terminal. Cette application est uniquement prévue pour une utilisation locale ; ne l'expose pas sur le réseau.

1. Choisis un PDF via le sélecteur. Aucun traitement ne démarre avant **Générer les cartes**.
2. Garde le mode **Hors ligne** par défaut ou choisis un modèle Ollama installé localement. Pas de téléchargement automatique ; n'utilise pas de modèle cloud. Cartéclat contacte uniquement ton serveur Ollama local, mais ne peut pas certifier sa configuration interne : vérifie que le modèle lui-même tourne localement avant de traiter tes cours. Les noms explicitement cloud sont refusés.
3. Modifie les questions/réponses, ignore ou supprime celles qui ne conviennent pas. Les références indiquent seulement la page de début d'une section identifiable, pas la localisation exacte de chaque réponse.
4. Export en CSV ou Markdown vers le dossier de téléchargement du navigateur. Les cartes ignorées ne sont pas incluses. Les rectos identiques ou champs vides doivent être corrigés avant export.

Les fichiers PDF sont temporaires et supprimés après le traitement ; les cartes éditées restent en mémoire dans l'onglet (pas de sauvegarde automatique). Avant de fermer la page, clique sur **Enregistrer le brouillon** : le JSON (4 Mio maximum) contient les cartes éditées, les exclusions, la position et les références de section, mais pas le PDF original. Il est en clair : conserve-le dans un endroit privé. À la prochaine ouverture, sélectionne ce fichier dans **Reprendre un brouillon** sans régénérer les cartes. Aucune connexion ni stockage serveur n'est utilisé pour les brouillons.

Limites de l'atelier : 20 Mio, 150 pages, 500 000 caractères après nettoyage, 4 000 000 caractères bruts avant nettoyage et 500 cartes ; une génération hors ligne est limitée à 35 secondes, Ollama à 180 secondes. Découpe les documents volumineux. Le traitement s'arrête dès que le texte qui ne peut pas être retiré comme marge dépasse le plafond nettoyé, sans supprimer de faits. Le plafond brut supplémentaire protège contre des PDF très répétitifs, même si leurs marges auraient été retirées. La commande CLI historique ne reçoit pas ce nouveau plafond brut. Les PDF chiffrés ou uniquement constitués d'images doivent être déverrouillés ou traités par OCR au préalable. OCR intégré, traitement par lots, export APKG et installateur autonome ne font pas partie de cette version.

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
