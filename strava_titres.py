"""Renomme automatiquement les sorties course/trail Strava.

Format : <lettre du mois><n° sur 2 chiffres> - <cumul km du mois>
Exemple : D06 - 55.58 | la Sibérienne avec les copains

Commandes :
  python strava_titres.py setup <code>   échange le code d'autorisation contre les jetons
  python strava_titres.py run            renomme les nouvelles sorties (par défaut)
  python strava_titres.py corriger       recalcule TOUS les titres du mois en cours
Option : --dry-run  affiche ce qui serait fait sans rien modifier.

Variables d'environnement : STRAVA_CLIENT_ID, STRAVA_CLIENT_SECRET.
Les jetons sont lus et écrits dans tokens.json (chiffré par le workflow).
"""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from decimal import ROUND_FLOOR, Decimal

API = "https://www.strava.com/api/v3"
TOKEN_URL = "https://www.strava.com/oauth/token"
TOKENS_FILE = os.environ.get("TOKENS_FILE", "tokens.json")

# Sports comptés dans le cumul (course et trail, pas la marche ni la rando).
SPORTS_COMPTES = {"Run", "TrailRun"}

# Première lettre de chaque mois, en français.
LETTRES_MOIS = {1: "J", 2: "F", 3: "M", 4: "A", 5: "M", 6: "J",
                7: "J", 8: "A", 9: "S", 10: "O", 11: "N", 12: "D"}

# Un titre déjà au bon format : « D06 - 55.16 » éventuellement suivi de « | commentaire ».
RE_TITRE = re.compile(r"^\s*[A-Z]\d{2}\s*-\s*\d+[.,]\d{2}\s*(?:\|\s*(?P<comment>.*))?$", re.S)

# Titres automatiques de Strava (FR / EN) : on les remplace sans les garder en commentaire.
RE_DEFAUT = re.compile(
    r"^(course|course à pied|trail|run|trail run)\b.*"
    r"(matin|midi|après-midi|apres-midi|soir|soirée|nuit|journée)$"
    r"|^(morning|lunch|afternoon|evening|night)\s+(run|trail run)$",
    re.I,
)


# --------------------------------------------------------------------------- calculs

def km_tronque(metres):
    """Mètres -> km tronqués à 2 décimales, comme l'affichage Strava."""
    km = Decimal(str(round(metres, 1))) / Decimal(1000)
    return km.quantize(Decimal("0.01"), rounding=ROUND_FLOOR)


def mois_de(activite):
    """(année, mois) d'après l'heure locale de la sortie."""
    debut = activite["start_date_local"]  # ex. 2026-12-12T16:40:41Z (heure locale)
    return int(debut[0:4]), int(debut[5:7])


def commentaire_a_garder(nom):
    """Partie du titre actuel à garder derrière « | »."""
    nom = (nom or "").strip()
    m = RE_TITRE.match(nom)
    if m:
        return (m.group("comment") or "").strip()
    if not nom or RE_DEFAUT.match(nom):
        return ""
    return nom  # titre personnalisé écrit à la main : on le garde en commentaire


def titres_attendus(activites):
    """Calcule le titre attendu pour chaque sortie course/trail.

    Renvoie une liste de dicts : id, nom actuel, nouveau titre, déjà au format ?
    """
    courses = [a for a in activites
               if (a.get("sport_type") or a.get("type")) in SPORTS_COMPTES]
    courses.sort(key=lambda a: a["start_date_local"])
    resultats = []
    cumul = {}
    rang = {}
    for a in courses:
        cle = mois_de(a)
        rang[cle] = rang.get(cle, 0) + 1
        cumul[cle] = cumul.get(cle, 0.0) + float(a.get("distance") or 0)
        prefixe = f"{LETTRES_MOIS[cle[1]]}{rang[cle]:02d} - {km_tronque(cumul[cle])}"
        comment = commentaire_a_garder(a.get("name"))
        nouveau = f"{prefixe} | {comment}" if comment else prefixe
        resultats.append({
            "id": a["id"],
            "date": a["start_date_local"],
            "nom": a.get("name") or "",
            "nouveau": nouveau,
            "deja_formate": bool(RE_TITRE.match(a.get("name") or "")),
        })
    return resultats


# --------------------------------------------------------------------------- API Strava

def requete(methode, url, donnees=None, jeton=None):
    corps = urllib.parse.urlencode(donnees).encode() if donnees is not None else None
    req = urllib.request.Request(url, data=corps, method=methode)
    if jeton:
        req.add_header("Authorization", f"Bearer {jeton}")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")[:500]
        raise SystemExit(f"Erreur Strava {e.code} sur {methode} {url} : {detail}")


def identifiants():
    cid = os.environ.get("STRAVA_CLIENT_ID", "").strip()
    secret = os.environ.get("STRAVA_CLIENT_SECRET", "").strip()
    if not cid or not secret:
        raise SystemExit("STRAVA_CLIENT_ID ou STRAVA_CLIENT_SECRET manquant.")
    return cid, secret


def sauver_jetons(reponse):
    with open(TOKENS_FILE, "w") as f:
        json.dump({k: reponse[k] for k in ("access_token", "refresh_token", "expires_at")}, f)


def jeton_valide():
    cid, secret = identifiants()
    with open(TOKENS_FILE) as f:
        jetons = json.load(f)
    if jetons["expires_at"] > time.time() + 300:
        return jetons["access_token"]
    rep = requete("POST", TOKEN_URL, {
        "client_id": cid, "client_secret": secret,
        "grant_type": "refresh_token", "refresh_token": jetons["refresh_token"],
    })
    sauver_jetons(rep)  # Strava peut changer le refresh_token : on garde le dernier
    return rep["access_token"]


def activites_depuis(jeton, depuis):
    tout, page = [], 1
    while True:
        lot = requete("GET", f"{API}/athlete/activities?" + urllib.parse.urlencode(
            {"after": int(depuis.timestamp()), "per_page": 100, "page": page}), jeton=jeton)
        tout.extend(lot)
        if len(lot) < 100:
            return tout
        page += 1


def renommer(jeton, activite_id, nom):
    requete("PUT", f"{API}/activities/{activite_id}", {"name": nom}, jeton=jeton)


# --------------------------------------------------------------------------- commandes

def cmd_setup(code):
    cid, secret = identifiants()
    rep = requete("POST", TOKEN_URL, {
        "client_id": cid, "client_secret": secret,
        "code": code.strip(), "grant_type": "authorization_code",
    })
    sauver_jetons(rep)
    athlete = rep.get("athlete") or {}
    print(f"Autorisation OK pour {athlete.get('firstname', '?')}.")


def cmd_run(corriger_mois=False, dry_run=False):
    jeton = jeton_valide()
    maintenant = datetime.now(timezone.utc)
    # On part du 1er du mois précédent (marge pour les sorties envoyées en début de mois).
    debut_mois = maintenant.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    depuis = (debut_mois - timedelta(days=1)).replace(day=1) - timedelta(days=1)
    activites = activites_depuis(jeton, depuis)
    mois_courant = (maintenant.year, maintenant.month)

    a_renommer = []
    for r in titres_attendus(activites):
        if r["nom"].strip() == r["nouveau"]:
            continue
        if corriger_mois:
            if (int(r["date"][0:4]), int(r["date"][5:7])) == mois_courant:
                a_renommer.append(r)
        elif not r["deja_formate"]:
            a_renommer.append(r)

    if not a_renommer:
        print("Rien à renommer.")
    for r in a_renommer:
        print(f"{r['date'][:10]}  « {r['nom']} »  ->  « {r['nouveau']} »")
        if not dry_run:
            renommer(jeton, r["id"], r["nouveau"])
    return len(a_renommer)


def main(argv):
    dry_run = "--dry-run" in argv
    args = [a for a in argv if a != "--dry-run"]
    cmd = args[0] if args else "run"
    if cmd == "setup":
        if len(args) < 2:
            raise SystemExit("Usage : setup <code>")
        cmd_setup(args[1])
    elif cmd == "run":
        cmd_run(dry_run=dry_run)
    elif cmd == "corriger":
        cmd_run(corriger_mois=True, dry_run=dry_run)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
