"""Envoie une notification push sur l'iPhone via ntfy (https://ntfy.sh).

Le nom du sujet est secret : il est lu dans la variable NTFY_TOPIC
(secret GitHub du même nom). Usage :

    python3 ntfy.py "Le message" ["Le titre"] [tags]

ou depuis Python : `from ntfy import envoyer; envoyer("message", titre="...")`.
"""

import json
import os
import sys
import urllib.request

SERVEUR = os.environ.get("NTFY_SERVER", "https://ntfy.sh")


def envoyer(message, titre=None, tags=None, priorite=None):
    sujet = os.environ.get("NTFY_TOPIC", "").strip()
    if not sujet:
        sys.exit("NTFY_TOPIC manquant : ajoute le secret NTFY_TOPIC dans GitHub.")
    corps = {"topic": sujet, "message": message}
    if titre:
        corps["title"] = titre
    if tags:
        corps["tags"] = [t.strip() for t in tags.split(",")] if isinstance(tags, str) else list(tags)
    if priorite:
        corps["priority"] = int(priorite)
    req = urllib.request.Request(
        SERVEUR,
        data=json.dumps(corps).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        r.read()
    print("Notification envoyée.")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    envoyer(sys.argv[1], *(sys.argv[2:4]))
