# Titres automatiques Strava

Renomme chaque nouvelle sortie **course** ou **trail** au format `D07 - 65.58` :
première lettre du mois, numéro de la sortie dans le mois sur 2 chiffres, puis cumul
des km de course/trail depuis le 1er du mois (tronqué à 2 décimales, comme Strava).
La marche, la rando et les autres sports ne comptent pas.

- Le workflow **2 - Renommer les sorties** tourne toutes les 30 minutes.
- Il ne touche qu'aux sorties dont le titre n'est pas encore au format `Lnn - km`.
- Un titre écrit à la main est gardé en commentaire : `D07 - 65.58 | Sortie avec Paul`.
- Pour ajouter un commentaire plus tard, écris-le après ` | ` : il ne sera pas effacé.
- Mode `corriger` (lancement manuel) : recalcule tous les titres du mois en cours.

Secrets nécessaires (Settings > Secrets and variables > Actions) :
`STRAVA_CLIENT_ID` et `STRAVA_CLIENT_SECRET`. Les jetons Strava sont stockés
chiffrés dans `tokens.enc`.

## Notifications push (ntfy)

`ntfy.py` envoie une notification sur l'iPhone via l'appli gratuite **ntfy**.
L'iPhone est abonné à un sujet secret, stocké dans le secret GitHub `NTFY_TOPIC`
(quiconque connaît ce nom peut lire les notifs : ne pas le partager).
Le workflow **3 - Notif de test (ntfy)** (lancement manuel) envoie une notif pour vérifier.
