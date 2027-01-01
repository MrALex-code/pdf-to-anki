# Cartéclat — mesures de performance (2027-01-01)

Base PR #2 `d92657dd325d4e26fbaf260d6fbacb030720c0d1`, candidat moteur `f43999a0222175a9b2eb1d9b31796b062c6c70f1`. Linux cloud, Python 3.12.16, PyMuPDF 1.28.2, traitement local hors ligne. Aucune donnée utilisateur, aucun modèle Ollama réel ; pas de benchmark réseau ni affirmation universelle de vitesse.

## Méthode et résultats

Les mêmes PDF synthétiques ont servi aux deux versions : 25 ou 150 pages, chacune avec un titre distinct et 180 lignes de prose fictive, compression activée. La version 25 pages reste sous les plafonds et génère 25 cartes ; celle de 150 pages dépasse le plafond du texte nettoyé de 500 000 caractères. Cinq nouveaux processus Python par version et par fixture ; temps mesuré autour de `generate_document`, excluant lancement du processus et imports. Pic RSS du processus mesuré via `resource.getrusage`, imports inclus, en Kio sous Linux. Ordre séquentiel des deux versions ; machine partagée, variabilité visible. Les résultats bruts sont dans `benchmarks/*.json`.

| Mesure (médiane) | Base | Candidat | Interprétation |
|---|---:|---:|---|
| PDF accepté, 25 pages | 4,471 s | 3,287 s | -26,5 % observé ; plages 3,932–6,183 et 2,757–5,025 s se recouvrent, pas une accélération garantie. |
| Refus PDF trop volumineux, 150 pages | 20,677 s | 3,423 s | -83,4 % de délai de **refus**, pas de traitement normal ; plages 17,354–23,453 et 3,037–5,704 s distinctes. |
| Pic RSS, accepté | 61 776 Kio | 61 256 Kio | Écart faible, dans le bruit. |
| Pic RSS, refus | 64 720 Kio | 61 256 Kio | -5,35 % observé, sans garantie sur d'autres PDF. |
| Générateur seul, 25 sections synthétiques sans définition (7 processus/version) | 1,039 s | 0,033 s | Environ 31,5× plus rapide sur cette fixture construite ; n'inclut ni lecture ni extraction PDF. |

Le JSON généré du PDF accepté est strictement identique sur les dix exécutions (SHA-256 `c227c352f011f287e3740e067ba99ade8d45654e73df4b844fe58c94cfe26d31`), 25 cartes ; la génération isolée a également conservé les 25 cartes et le même résultat ordonné (SHA-256 `c351268294e2d396bf20e6127762665e22901e2d33e200cc1741d63a6d803086`).

## Ce qui a changé

- Un PDF GUI est ouvert une seule fois ; même ordre d'extraction, même nettoyage et même segmentation. Le plafond de 500 000 caractères nettoyés n'a pas été abaissé. Dès que les caractères des lignes intérieures *nécessairement conservées* dépassent ce plafond, le calcul s'arrête avec la même demande de découpage. Plafond séparé de 4 000 000 caractères bruts : il peut exceptionnellement refuser un PDF aux marges énormes et répétitives qui aurait passé le filtre nettoyé ; le message demande de découper. La CLI historique reste sans ce nouveau plafond brut. Une page isolée très complexe demeure soumise au temps maximal du sous-processus ; ce n'est pas un sandbox PDF.
- Les règles de définition sont inchangées : la recherche coûteuse n'est effectuée que si son marqueur obligatoire (verbe reconnu avec espaces, ou deux-points) est présent. Les tests comparent les définitions et vérifient que les phrases sans marqueur ne déclenchent plus la recherche. Un contrôle indépendant sur 3 000 sections synthétiques FR/EN a trouvé les mêmes triplets ordonnés.
- Un premier essai au seul plafond brut de 1 000 000 caractères a réduit le délai de refus mais créait un compromis trop agressif pour les PDF à marges répétées. Remplacé par le contrôle sûr sur le contenu intérieur et un plafond brut plus généreux. Aucun cache, framework ou nouvelle dépendance n'a été ajouté.
- Enregistrement/reprise volontaire d'un brouillon JSON dans le navigateur, pour éviter de régénérer le PDF après fermeture : aucune sauvegarde automatique, aucun fichier PDF ni jeton inclus, taille et schéma bornés, pas de requête réseau pour l'import/export du brouillon. Les données restent en clair dans le fichier téléchargé.

## Reproduire (Linux)

Installer les dépendances existantes dans un environnement isolé. Utiliser deux copies de travail sur les références ci-dessus et un même dossier neuf pour les fixtures synthétiques :

```bash
python benchmarks/worker_pdf.py /chemin/base /tmp/carteclat-bench
python benchmarks/worker_pdf.py /chemin/candidat /tmp/carteclat-bench
python benchmarks/generator_text.py /chemin/base
python benchmarks/generator_text.py /chemin/candidat
```

Les tests fonctionnels sont plus stables qu'un seuil chronométrique partagé ; ils vérifient notamment l'ouverture unique, le refus avant lecture des pages restantes, l'équivalence des faits/marges, et les marqueurs indispensables. Les mesures de ce document ne sont pas un SLA. Pour le brouillon, le test navigateur réel demande un exécutable Chromium via `CARTECLAT_CHROMIUM` et Playwright installé dans l'environnement de test (pas une dépendance d'exécution de Cartéclat).

## Vérification finale et lancement simplifié

La suite complète de la version avec le lanceur passe 56 tests sous Linux (Chromium réel activé), incluant cinq tests isolés de consentement, absence de réinstallation, manifeste changé, marqueur endommagé et échec/réparation. Installation dans un environnement neuf testée, puis deuxième préparation sans nouvelle installation et ouverture du serveur local. La configuration setuptools déclare explicitement le sous-ensemble `web` : la wheel vérifiée contient les quatre ressources, y compris le nouveau code de brouillon, sans l'avertissement de paquet ignoré. Une installation de cette wheel dans un environnement de test a servi l'interface et le script depuis un dossier sans rapport avec le projet. Les commandes historiques restent intactes. Le fichier `.cmd` est fourni pour Windows ; il n'a pas été exécuté dans Windows natif durant cette validation. Aucun exécutable autonome publié.
