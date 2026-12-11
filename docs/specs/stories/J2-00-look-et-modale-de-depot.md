# J2-00 — Look du site et dépôt de trace en fenêtre modale

## Besoin

« Affiner le look du site ; l'ajout de trace doit mener à une modale d'ajout. »

## Partis pris visuels

- **Couleur** : vert vernis de circuit imprimé (`#1b5e4f`) pour la marque, les liens et les actions ;
  encre bleu-noir (`#1d2a35`) ; fond papier gris-vert (`#f4f6f5`) ; filets `#d5ddd9`.
- **Niveaux d'acquisition** : rouge brique, ocre, vert vernis, indigo. Ils s'affichent dans une jauge à quatre crans
  (`LevelGauge`) : le niveau se lit à la longueur, pas seulement à la couleur.
- **Polices** : celles du système, sans téléchargement ni licence à ajouter. Les titres sont en Charter (macOS), ou en
  Cambria ou Bitstream Charter selon le poste ; le texte courant est en Seravek, Ubuntu ou Calibri.
- **Marque** : quatre barres montantes, la jauge des niveaux.

## Ce qui change

- **En-tête** blanc, onglet actif souligné en vert.
- **Accueil étudiant** : bouton « Déposer une trace », cartes des PAÉ avec une barre des AC prouvés, et les quatre dernières traces.
- **Accueil de l'équipe** : raccourcis vers ses espaces.
- **Dépôt de trace** :
  - il se fait dans une fenêtre modale (`<dialog>` natif : focus piégé, Échap pour fermer, titre accessible) ;
  - elle s'ouvre depuis la page d'une situation, la bibliothèque ou l'accueil ;
  - hors d'une situation, on choisit la situation dans la fenêtre.
- **PAÉ et évaluations** : la jauge de niveau remplace l'étiquette colorée.

## Accessibilité

- Focus visible au contour vert.
- L'animation d'ouverture de la fenêtre est coupée si `prefers-reduced-motion` est actif.
- La couleur n'est jamais seule : chaque niveau porte aussi son libellé, et la jauge son nombre de crans.
