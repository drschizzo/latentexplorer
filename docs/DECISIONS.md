# Décisions

Ce qu'on a essayé, mesuré et choisi. Mesures sur un M1 Max, 32 Go. À lire avant de changer l'un de ces points.

## Le mélange

- **Textes côte à côte, pas additionnés.** Additionner les textes encodés mot à mot casse l'image dès que leurs longueurs
  diffèrent : le remplissage du plus court est lu comme des mots. On les met bout à bout, avec une attention
  proportionnelle à leur part (masque `1 + log(part)`).
- **Exception : le Neural Engine** n'accepte qu'un masque tout ou rien. Chaque texte y est répété, puis additionné ; un peu moins fidèle.
- **Le bruit mélangé est ramené à sa pleine amplitude**, sinon l'image s'affadit.

## Forme et matière

- **Les trois premières couches d'attention portent la forme, les trois dernières la matière**, à chaque passage. Essayé sur six paires :
  un fauteuil en cristal, une théière en laiton, une voiture en laine, un visage tatoué de porcelaine. Avec deux couches, la forme se
  perd ; avec quatre, la matière ne passe plus.
- **Vérifié en relevant l'attention** (`outils/explications.py attention`) : avec un piano en forme et de la mousse en matière, les couches 1 à 3
  donnent 10 à 73 % de leur attention au piano et moins de 2 % à la mousse ; les couches 4 à 6, l'inverse. La couche 2 lit les
  textes bien plus que les autres (72 à 74 % au premier passage), les couches 1 et 5 regardent surtout l'image.
- **Moins bien : partager entre les passages.** Un seul passage pour la forme, et la matière reprend tout ; deux, et elle n'a plus d'effet.
- **Le bruit suit les parts de la forme**, puisque c'est lui qui la place.
- **Un rôle laisse 2 % à l'autre moitié, jamais zéro** : près d'elle-même, une idée « Matière » doit encore donner une image.
- **Une matière s'écrit comme un objet** : « an object made of green moss » couvre tout le piano ; « moss and ferns » pose des fougères
  à côté ; un gros plan de la mousse, ou le seul mot « gold », n'a presque pas d'effet. D'où le conseil dans la liste.

## L'évolution

- **La variante choisie s'affiche en grand sans passer par la carte.** La poser d'office aurait rempli la carte d'essais ; là, on ne
  garde que ce qu'on veut, avec le même bouton qu'ailleurs.
- **Modifier une idée ramène l'image au curseur.** Une variante ne dépend pas de la carte : réécrire une idée, changer son rôle ou la
  retirer ne changeait rien à l'image tant qu'on ne bougeait pas le curseur, et l'application semblait figée. Peindre, la dérive et la
  variété agissent sur la variante même. Annuler rend la variante.
- **Ouvrir l'onglet ne quitte pas le curseur** : la lignée part de son mélange, et l'image n'est une variante qu'une fois choisie.
- **Tant qu'on n'a rien choisi, les variantes suivent la carte**, après une demi-seconde de calme. Une lignée commencée gardait les idées
  retirées depuis : un masque et un tigre disparus de la carte mettaient un visage dans chaque variante, sans que rien ne l'explique.
  Une fois une variante choisie, la lignée garde ses idées, et l'onglet nomme celles qui ne sont pas sur la carte.
- **Un changement touche les parents selon leur part** : au hasard égal, trop de variantes ne se distinguaient pas de l'image choisie.
- **Chaque portée commence par des changements différents** (version, doses, dérive, une idée qui s'invite, une qui part, forme et
  matière), et rien de peint n'entre dans les variantes ; la peinture reste sur l'image en grand, par-dessus celle qu'on choisit.
- **La bibliothèque s'invite dès une audace de 0,3.** Avec les seules idées de la carte, souvent toutes déjà dans le mélange, la lignée tourne en rond.

## Peindre

- **Peindre avec une idée = un masque d'attention par endroit.** Une chouette se pose dans la lavande, un piano se couvre de fougères,
  avec leur ombre et leur lumière : les endroits de l'image se voient entre eux. Aucun ralentissement (74 ms avec ou sans).
- **Le bruit des idées peintes se mélange aussi par endroits**, et son amplitude se corrige localement. L'effet est faible, mais évite des
  raccords ternes.
- **Essayé et écarté** : adoucir le masque au dernier passage (pas de différence visible) ; n'agir que sur la matière (l'idée disparaît) ;
  quadrupler le poids de la zone (plus net, mais l'idée ne se fond plus).
- **Une couleur s'ajoute au bruit de départ.** Ramener l'image devinée vers le croquis, comme pour les photos, laissait un voile ou
  effaçait le visage ; ne corriger que la teinte devinée avait peu d'effet. À 0,15, un ciel peint en orange reste un ciel ; à 0,3, il
  devient un champ ; à 0,5, la couleur est très fidèle et la matière s'aplatit. Réglage de départ : 0,2.
- **La couleur devient latente par une simple table de 4 × 128 nombres** (`outils/couleurs.py`), ajustée sur la bibliothèque. Pas
  besoin de l'encodeur de FLUX.2, lent et facultatif ; les aplats rendus ont la bonne couleur.
- **Un seul outil pour les idées et les couleurs**, à la place de « pinceau » et « croquis » séparés : même geste, même gomme.
- **La peinture appartient à la carte, pas à un point de l'espace**, et les vignettes ne la montrent pas : sinon chaque coup de pinceau
  en referait vingt-cinq. Un mélange gardé ne la garde pas non plus.
- **Le Neural Engine ne peint que des couleurs** : son masque est le même partout.

- **Un objet peint là où le modèle n'en voit jamais se déforme ou disparaît** : au bas d'un champ, une chouette ou un robot devient un
  passant, et au ras du ciel, un piano devient un morceau de meuble. D'où les places choisies pour la figure des explications.

## Les mélanges gardés

- **Une recette, pas une image.** Garder l'image et la réapprendre comme une photo prendrait 30 s et perdrait les versions. La recette
  redonne la même image, tout de suite, et a ses propres versions : celles de tous ses parents à la fois.
- **Elle se pose sous le curseur**, donc l'image ne change pas. Au plus 8 parents, d'au moins 2 %.
- **Lire beaucoup de textes coûte peu** : 62 ms par image pour un, 64 pour 8, 67 pour 16, 69 pour 24. On s'arrête à 16.

## Les versions

- **Une version = une graine**, propre à chaque idée, sans interpolation. Des variantes par étiquettes de texte ont été
  essayées et refusées : inadaptées à la plupart des sujets, pénibles à écrire, communes à toutes les idées.
- **La graine décale aussi le texte encodé.** Changer seulement le bruit de départ redonne presque la même image.

## L'espace et les vignettes

- **Les vignettes appartiennent à l'espace, pas à la vue** : une par idée, une par hybride entre voisines. Avant, une grille
  montrait une coupe de l'espace : ~90 images à refaire à chaque mouvement, en trois échelles successives. Maintenant ~25
  images en tout, et la rotation reste à 120 images par seconde.
- **Un hybride est à mi-chemin de deux idées voisines** (aucune autre n'est plus près du milieu), plus un au centre.
- **La planche des versions suit le choix, pas le déplacement**, et montre les versions sans leur dérive, pour rester stable.

## Les cartes enregistrées

- **Des fichiers sur l'ordinateur, pas dans le navigateur.** La carte en cours reste enregistrée toute seule dans le navigateur ;
  une carte à garder ne doit pas dépendre de lui, ni du port.
- **Enregistrer est un geste, pas un automatisme.** Une carte ouverte reste comme on l'a enregistrée tant qu'on ne la met pas à jour :
  on peut donc y essayer n'importe quoi. « Surprends-moi » et les voyages ne remplissent pas la liste.
- **Un seul trajet par carte.** Pour en garder deux, enregistrer la carte sous deux noms.
- **Les photos n'accompagnent pas une carte exportée** : ailleurs, leur description prend le relais.

## Les gestes

- **La carte déplace, la liste modifie.** Choisir une idée dans la liste, changer sa version ou en ajouter une y amenait le
  curseur : on perdait le point qu'on avait trouvé. Seuls la carte, le trajet et la vignette d'une idée le déplacent.
- **Une seule pile d'annulation**, déplacements du curseur compris. Parcourir le trajet n'y entre que si le curseur était
  ailleurs, sinon annuler une retouche demanderait deux coups.
- **La molette zoome et ne change aucune image.** Elle enfonçait le curseur : on attendait un zoom, et au bord du cube le curseur
  glissait de côté, si bien qu'un aller-retour ne ramenait pas au départ. La profondeur a son propre réglage, qui s'arrête au bord.
- **Les vignettes grandissent comme la racine du zoom**, pour que zoomer écarte celles qui se recouvrent.

## Dire ce qui agit sur quoi

- **Trois gestes, trois cibles** : dériver vise l'idée la plus proche, les versions l'idée choisie, le pinceau celle de la palette. Les
  réunir aurait demandé de déplacer le curseur ou le choix dans le dos de l'utilisateur. Chacun nomme donc sa cible.
- **Chaque idée porte sa part dans l'image.** À 0 %, la modifier ne se voit pas : c'est normal, mais on le prenait pour une panne.
- **Plein : compte par sa distance ; pointillé : peinte.** Une idée peinte agit de loin, et rien ne le montrait sur la carte. Sans
  fil et le curseur pâle : l'image montre une variante.
- **Ce que montre l'image est écrit dessous, et reste à l'écran** quand la colonne défile, avec de quoi en sortir.
- **Le pinceau commence par l'idée qui compte le moins** : avec celle du curseur, peindre ne se voyait pas.
- **Mesuré** : hors de la zone peinte, l'image change un peu aussi (4 à 14 sur 255 en moyenne, contre 15 à 21 dedans).

## Les photos

- **Une photo devient un texte encodé, appris en restant près de sa description** (`latent/photos.py`) : 100 pas, 30 s. Essayé
  sur un chat, une tasse, un visage, un paysage et une façade.
- **Apprise librement, elle est plus fidèle mais inutilisable** : deux photos donnent un fondu flou, et la photo écrase un texte
  jusqu'à 20 % de part. C'est l'ancrage qui rend les hybrides. D'où la description obligatoire.
- **On compare ce qu'un modèle de vision reconnaît (DINOv2), pas surtout l'écart moyen.** L'écart moyen seul floute, et une
  façade haussmannienne devenait un tissage illisible. Poids 3 et 0,3 ; à 3 et 1, le tissage reste.
- **La description est répétée jusqu'à 32 jetons au moins**, avec un biais qui garde sa part. Seule, la répétition n'aide pas.
- **Près de l'idée, chaque passage est ramené vers la photo** : rien sous 70 % de part, tout au-dessus de 90 %. Plus bas, deux
  photos se superposent ; plus lentement, un voile. Il en reste un vers 75 %. Ne pas affaiblir le rappel au dernier passage :
  les versions s'affadissent.
- **La version 1, sans dérive, est la photo même** ; les autres versions et la dérive relâchent le rappel, sinon elles n'auraient
  aucun effet.
- **Moins bien** : apprendre les vecteurs des mots plutôt que le texte encodé (flou) ; partir de la photo bruitée au lieu du
  bruit pur (la composition reste, les couleurs et le visage changent) ; la description seule (un autre chat).
- **La description est proposée par LFM2.5-VL-450M, et reste modifiable** : 0,2 s, plus 4 s la première fois. La consigne la plus simple
  (« Describe this image in one sentence ») est la plus juste ; demander un groupe de mots donne trop peu (« City building »),
  20 mots au plus, des ambiances inventées. En 512, il voit plus de détails qu'en 256.
- **Le texte des enseignes est retiré de la description** : il le lit mal, et le petit modèle ne sait pas écrire. Le lui interdire
  ne marche pas.
- **La variété est réduite à 40 % pour une photo.** À pleine force, elle la rendait méconnaissable.

## La bibliothèque

- **Un même cadrage pour les idées à mélanger entre elles.** Les vêtements de « Mode » sont presque tous décrits sur un
  mannequin, en pied, sur fond gris : leurs hybrides sont de vraies pièces, un buste d'armure sur une jupe de plumes. Deux
  cadrages différents se mélangent mal : l'escarpin et la robe de pétales donnent une fleur informe.
  Chaussures et accessoires ont donc le leur : l'objet seul, sur fond blanc. Essayés et écartés : un sabot, méconnaissable, et
  des lunettes, qui font apparaître un visage.
- **Chaises, bijoux, véhicules, maisons, instruments et flacons suivent la même règle**, chacun avec sa fin de texte commune.
  Écartés : synthétiseur (envahit tous ses mélanges), trompette, cor et djembé (déformés), flacon chromé (sort en verre
  ordinaire). Une bague ou un bracelet fait apparaître une main, sauf si le texte pose la bague sur une pierre.

## Les trajets

- **Rythme régulier par défaut.** À vitesse constante dans l'espace, l'image stagne près des idées et bascule au milieu. On
  avance donc à vitesse constante de *changement* des parts. Les heures aux points ne bougent pas.
- **Tangentes bornées, nulles à une pause** : la courbe ne dépasse pas les points.

## La musique

- **Les basses font avancer la dérive sur un axe, et la font sursauter sur l'autre.** L'avance ne revient jamais en arrière, et la dérive
  tourne en rond : rien ne casse, même après dix minutes. Les idées et le trajet, eux, ne bougent pas avec le son.
- **La période d'abord, les temps ensuite** (`rythme.js`) : la période la plus régulière des attaques, autour de 120 par minute, puis la
  suite d'instants qui la suit en tombant sur des attaques. Vérifié sur des coups de synthèse, de 84 à 140 par minute ; pas
  mesuré sur de vraies chansons au tempo changeant.
- **Une boucle n'est pas sans couture avec une musique** : le son repart du début, et la dérive aussi.
- **Le rythme régulier d'une vidéo se mesure sans la musique** : sinon il effacerait ses coups.

## Le rendu HD

- **On montre l'image à FLUX.2 klein et on lui demande de la restaurer**, sans le prompt. Partir de l'image bruitée avec le
  prompt changeait la personne et défaisait les hybrides.
- **L'image HD est recalée sur l'original** (`latent/recalage.py`, 50 ms). Le grand modèle la descend d'environ 3,7 pixels à
  l'échelle de 256 et change sa taille d'environ 1 %. Sur les 53 clés d'un trajet réel, la corrélation avec l'original passe
  de 0,82 à 0,91 (médianes) et aucune ne baisse ; le décalage local, de 2,5 à 0,7 pixel. Ce reste n'est pas uniforme : il
  faudrait déformer l'image par endroits.
- **512, puis 1024, puis 1536, chacun à partir du précédent** : 5 s, 22 s, 67 s, 4 à 6 Go de mémoire.
- **Pas de 2048.** D'un seul tenant : arrêté après plus de 4 minutes, GPU saturé. En neuf morceaux fondus : 3 min 30, cils
  dédoublés et visage délavé.
- Une piste : SeedVR2, un agrandisseur dédié déjà prévu par mflux, à télécharger.

## La vidéo

- **En HD, seules des images clés passent par FLUX.2 klein.** Toutes les redessiner prendrait 5 à 30 s chacune et
  scintillerait : l'écart entre deux images voisines passe de 3,2 à 5 sur 255. Entre deux clés, on ajoute leurs détails
  aux images du petit modèle.
- **Les clés suivent le changement réel de l'image**, pas celui des parts : une image bascule souvent en une demi-seconde.
  Avec des clés régulières, l'ancien motif restait en filigrane dans le nouveau.
- **Un détail ne s'applique que là où l'image ressemble encore à sa clé**, pour la même raison. Avec une
  `TOLERANCE` de 24, le fondu se concentre entre deux clés et l'image palpite ; 48 réduit l'effet de près de moitié.
- **On ne garde que les détails fins.** Le grand modèle repeignait un ciel crème en bleu d'une clé à l'autre : le film sautait.
- **Le rythme se règle sur les images, pas sur les parts.** L'image ne saute jamais vraiment : un intervalle brusque,
  coupé en 16, change par petits pas égaux. Mais pour une même variation des parts, elle se transforme jusqu'à quatre fois
  plus vite par endroits. On dessine donc d'abord une image sur trois pour mesurer, puis on filme à vitesse de changement
  constante entre deux points de passage, dont les heures ne bougent pas. Sur un trajet réel, le pire écart entre deux
  images passe de 5,0 à 2,7 sur 255, et de 8,3 à 4,2 en HD.
- **Encodage `-tune grain -bf 0`, une image complète toutes les 10 s.** Avant compression, le mouvement est régulier (chaque
  écart vaut 0,89 à 1,13 fois ses voisins, hors 1 % des images de chaque côté) ; avec les réglages ordinaires, 0,49 à 1,65,
  et un à-coup toutes les 250 images. Maintenant 0,82 à 1,15, pour un fichier plus lourd d'un tiers.
- **Pas de 1536 en vidéo** : environ 95 s par clé, soit près d'une demi-heure pour trois secondes.
- **Pas de modèle vidéo pour passer d'une idée à l'autre.** Essayé hors de l'application : LTX-2.3 distillé, 4 bits, MLX
  (`dgrauet/ltx-2-mlx`), 97 images en 512, un seul tirage par cas. Avec les seuls points du trajet comme images clés, renard → chouette
  devient un fondu enchaîné, et phare → renard une coupe franche (36 sur 255 d'une image à la suivante). Avec une clé toutes les 24
  images, prises dans notre export HD, les hybrides reviennent, mais presque sans mouvement nouveau, et moins régulièrement
  que l'original : pire écart 4,6 contre 1,9, et 7,3 contre 3,5.
- **Il sait en revanche animer un hybride seul** : à partir d'une image mi-renard mi-chouette, l'animal cligne des yeux et tourne la tête
  pendant 4 s en restant lui-même. Environ 2 min par vidéo sur M1 Max 32 Go, 13 Go de mémoire GPU au décodage, 28 Go de poids.
- **Un arrêt animé se raccorde sans à-coup** (prototype, hors de l'application) : la même image au début et à la fin des 97, puis
  l'écart qui reste avec l'image d'arrêt (6 à 8 sur 255) ajouté aux 10 premières et 10 dernières images, en s'effaçant. Aux raccords,
  0 à 0,3 au lieu de 6 à 8. La consigne vient du modèle qui décrit les photos, plus une phrase de mouvement.
- **Tenu aux deux bouts, il bouge moins** : l'hybride tourne la tête et revient, mais le phare reste presque figé. Une consigne
  précise y ajoute des mouettes, pas les vagues demandées.
- **Ne tenir que l'image de départ, et interdire les mouvements de caméra** par une consigne négative (`--nag`) : le mouvement passe de
  0,4 à 2,5 par image pour le phare, où une vague s'écrase sur les rochers, et de 0,6 à 2,9 pour l'hybride, le cadre restant fixe.
  Sans consigne négative, la caméra avance même quand on lui demande l'immobilité.
- **Écartés, en aperçu** (première passe seule, 40 s) : affaiblir l'image de fin (autre ciel, couleurs brûlées) ; une image de la
  version libre au milieu (retour brusque en cinq images, ou fin cassée).
- **Pour repartir**, les 30 dernières images se fondent dans la métamorphose déjà commencée. Si l'image est alors trop loin du départ,
  les deux se superposent (deux têtes) : l'animation revient d'abord sur ses pas. Convient à une tête qui tourne, pas à une vague.
  Le seuil (25 sur 255) n'a été vu que sur ces deux cas : 16 et 42.
- **La métamorphose aussi peut passer par LTX**, pour ne plus jurer avec les arrêts animés (prototype). On lui donne 97 images de
  notre film : les premières et les dernières restent telles quelles, pour que le mouvement se prolonge ; le milieu part de notre
  métamorphose encodée et bruitée à 0,725, avec une consigne qui raconte la transformation et une consigne négative contre les fondus.
  Renard-chouette → chouette : les oreilles se replient, l'animal cligne des yeux. Phare → hybride : il sort du rocher.
- **Le dosage** : à 0,975 et plus, coupes franches (26 sur 255) et hybrides perdus ; à 0,91, plus d'invention ; à 0,725, fidèle et sans
  à-coup. Vu sur une seule métamorphose.
- **Une seule étape en seconde passe** pour phare → hybride : avec les trois ordinaires (0,91), le phare se voit à travers l'animal.
  30 s au lieu de 60, hors chargement et décodage.
- **La vidéo doit rester proche de ce qu'on a vu en parcourant le trajet.** Mesuré à chaque instant contre l'image de l'application, par
  DINOv2 (1 = identique) : la recette ci-dessus tombe à 0,61 au milieu de phare → hybride (0,80 en moyenne).
- **La LoRA de transition, plus une image de l'application toutes les 12 images** (`joyfox/LTX-2.3-Transition-LORA`, force 1, mot
  « zhuanchang » à la fin de la consigne ; images en `guide`, force 1 ; bruit à 0,91) : 0,89 pour phare → hybride et 0,96 pour hybride →
  chouette, sans fantôme. Sans la LoRA, l'animal apparaît plus brusquement (7,6 contre 5,6) ; sans les images, la LoRA raconte une
  autre histoire (0,36 au pire). Une image toutes les 20 : 0,82 au lieu de 0,84, en aperçu.
- **Plus c'est fidèle, moins LTX ajoute de mouvement** : hybride → chouette ne cligne plus des yeux. L'écart entre les images clés est le
  réglage.
- **Une consigne automatique suffit** : « [description de départ]. In one continuous fluid transformation, it becomes [celle d'arrivée] ».

## La vitesse

- GPU 62 à 70 ms par image, Neural Engine 74 à 80 ms, mais plus rapide si une autre application occupe le GPU.
- `torch.compile` : 60 ms au lieu de 73, avec des à-coups. Non retenu.
