# Protocole entre la page et le serveur

WebSocket `/ws`. La page envoie du JSON ; le serveur répond en JSON pour les nouvelles, en binaire pour les images.

## Une scène

```json
{"idees": [{"texte": "a red fox", "graine": 1, "u": 0.8, "v": 0.8, "poids": 0.7}], "variete": 0.4, "derive": 0.2}
```

`graine` choisit la version, `u` et `v` (des angles) la dérive, `poids` la part dans l'image. Une idée peut porter `photo`, l'identifiant d'une photo apprise ; `texte` est alors sa description. `effet`, facultatif, est une paire `[forme, matière]` qui multiplie sa part : `[1, 0.02]` ne donne que la forme. Le serveur ramène la somme des parts à 1, pour la forme et pour la matière.

Ce qui est peint, facultatif, suit une grille de 16 × 16, ligne par ligne. `zone`, dans une idée : 256 nombres de 0 à 1, la place qu'elle
prend à chaque endroit, même si son `poids` est nul ; le mélange se partage le reste. `couleurs`, dans la scène : 256 fois rouge, vert,
bleu, opacité, de 0 à 255, avec `teinte`, leur force, de 0 à 1.

## De la page

| Message | Effet |
| --- | --- |
| `{genre:"image", id, …scène}` | Dessine en 256. Remplace la demande en attente, interrompt la HD. |
| `{genre:"vignettes", id, lot:[scène…]}` | Dessine en 128, dans l'ordre, quand rien ne bouge. Remplace le lot précédent ; 200 au plus. |
| `{genre:"hd", id, cote}` | Affine l'image `id` jusqu'à 512, 1024 ou 1536, en passant par les tailles qui manquent. Ignoré si `id` n'est plus la dernière. |
| `{genre:"stop"}` | Interrompt la HD. |
| `{genre:"film", cote, ips, hd, variete, derive, couleurs, teinte, musique, pouls, idees, parts, images, arcs}` | Exporte un trajet : `cote` 256, 512 ou 1024, `ips` 24, 30 ou 60, `idees` sans leur `poids` mais avec leur `zone`, `parts` leur part image par image, `images` le nombre d'images à filmer (une boucle a une ligne de `parts` en plus : le retour au départ). `arcs`, `[début, fin, arrêt au début, arrêt à la fin]` en images : là où le serveur répartit le mouvement. `musique`, l'identifiant d'une musique, et `pouls`, `[u, v]` à ajouter à la dérive pour chaque image, sont facultatifs. Ignoré si un export est en cours. |
| `{genre:"film_stop"}` | Interrompt l'export. |
| `{genre:"photo", texte, pixels}` | Apprend une photo : sa description, et ses pixels RGBA en 256 × 256, en base64. Remplace l'apprentissage en cours. |
| `{genre:"decris", id, pixels}` | Demande une description pour une photo, aux mêmes pixels. |
| `{genre:"photo_stop"}` | L'interrompt. Quitter la page aussi. |

## Du serveur

En JSON :

| Message | Sens |
| --- | --- |
| `{pret, hd, film, photos, descriptions, pinceau}` | Le modèle est chargé ; `pret` nomme le moteur, `hd` les tailles possibles (vide sans rendu HD), `film` si ffmpeg est là, `photos` si on peut en apprendre (rendu HD installé, et GPU), `descriptions` si le modèle qui décrit est installé, `pinceau` si on peut peindre avec une idée (GPU). |
| `{film:{etat, …}}` | L'export : `cours` (`part` de 0 à 1, `reste` en secondes ou nul), `fini` (`nom`, servi sous `/films/`, et `poids` en octets), `arrete`, `rate` (`raison`). Envoyé aussi à une page qui arrive. |
| `{photo:{etat, …}}` | L'apprentissage : `cours` (`part`), `fini` (`photo`, l'identifiant, et `texte`), `rate` (`raison`). |
| `{description:id, texte}` | La description proposée, en anglais ; vide en cas d'échec. |
| `{avance:id, cote, part}` | Avancement du rendu, de 0 à 1. |
| `{hd_rate:id, raison}` | Le rendu HD a échoué. |
| `{erreur}` | À afficher tel quel. |

En binaire : un en-tête de 16 octets, petit-boutiste (`<IIIf`), puis les pixels RGBA d'une image carrée.

| Champ | Sens |
| --- | --- |
| genre | 0 image, 1 vignette, 2 HD |
| id | celui de la demande |
| n | vignette : son rang dans le lot ; HD : son côté |
| ms | durée du calcul |

## Les cartes enregistrées, en HTTP

Une carte : `{nom, date, image, contenu}`. `image` est un aperçu en `data:`, `contenu` ce que `migre()` sait lire. Le fichier exporté a la même forme.

| Demande | Effet |
| --- | --- |
| `GET /cartes` | La liste, la plus récente d'abord, sans `contenu`, avec `id`. |
| `GET /cartes/{id}` | Une carte entière. |
| `PUT /cartes/{id}` | L'écrit ou la remplace. La page tire l'identifiant : 16 chiffres hexadécimaux. |
| `DELETE /cartes/{id}` | La déplace dans `cartes/supprimees/`. |

Un échec répond `{raison}`. Écrire demande de venir de notre page (`Origin`).

## Les musiques, en HTTP

`POST /musiques`, avec le fichier pour corps, répond `{id}` ; l'échec, `{raison}`. `GET /musiques/{id}` le rend. 200 Mo au plus. Écrire demande de venir
de notre page.

## Entre le serveur et le processus HD

Par l'entrée et la sortie standard. Demande `<cIII` : `G` (dessine, suivi des pixels RGBA), `V` (encode dans l'espace latent, suivi des pixels RGBA) ou `X` (annule), numéro, côté de
la source, côté voulu. Réponse `<cII` : `P`, numéro, millièmes faits ; ou `R`, numéro, taille, puis les pixels (taille 0 :
annulé) ; ou `E`, numéro, taille, puis la raison de l'échec. Chaque `G` ou `V` reçoit exactement un `R` ou un `E`, même annulé :
il faut le lire avant la réponse suivante.
