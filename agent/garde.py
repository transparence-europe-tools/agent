"""Contrôles de la fenêtre de dépôt et tirage local dans la transaction du journal."""
import re
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

SITE = "https://transparence-europe.eu"
VUE_AGENT = SITE + "/?lang=fr&view=agent"
ORIGINS = (SITE,)
WARMUP = 3
SIZE = 10


def page_url(page, origin):
    if (origin not in ORIGINS or not isinstance(page, str)
            or not re.fullmatch(r"https://[!-~]{1,2000}", page)
            or "\\" in page):
        raise ValueError("Alerte : domaine ou URL non autorisé.")
    try:
        parsed = urlsplit(page)
    except ValueError as exc:
        raise ValueError("Alerte : URL invalide.") from exc
    if "https://" + parsed.netloc != origin or parsed.path.startswith("//"):
        raise ValueError("Alerte : domaine différent du site configuré. Arrêt.")
    return page


def trajet(*etapes):
    """Valider aussi les étapes intermédiaires, avant tout suivi de redirection."""
    if not etapes:
        raise ValueError("Alerte : page absente.")
    for page in etapes:
        page_url(page, SITE)
    return page


def timestamp(value):
    if not isinstance(value, str) or not re.fullmatch(
            r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-]\d\d:\d\d)", value):
        raise ValueError("Horodatage de réservation ISO avec fuseau requis.")
    return datetime.fromisoformat(value).astimezone(timezone.utc)


def reservation(start, now, expires=None):
    start = timestamp(start)
    deadline = start + timedelta(minutes=30)
    if expires:
        deadline = min(deadline, timestamp(expires))
    if not start <= now < deadline:
        raise ValueError("Réservation expirée ou début futur. Aucun envoi.")
    return deadline


def init(db):
    db.execute("""create table if not exists draws(
        block integer primary key, slot integer not null check(slot between 1 and 10),
        instant text not null)""")
    db.execute("""create table if not exists reviews(
        pid text, position integer, kind text, concordance text, instant text,
        digest text not null)""")
    db.execute("""create table if not exists remises(
        pid text primary key, position integer unique not null, kind text not null,
        digest text not null, instant text not null)""")
    db.execute("""create table if not exists attempts(
        seq integer primary key references events(seq), position integer, kind text,
        automatic integer, origin text, reserved_at text, deadline text)""")


def decision(db, *, draw=False, pid=None):
    """Sous BEGIN IMMEDIATE. Une remise et sa confirmation occupent le même rang."""
    if db.execute("""select 1 from events e where status in ('indéterminé','non confirmé')
                      and not exists (select 1 from events n where n.pid=e.pid and n.seq>e.seq)
                      limit 1""").fetchone():
        raise ValueError("Tentative non confirmée. Rapprocher avant le prochain envoi.")
    if pid is not None:
        deja = db.execute("select position,kind from remises where pid=?", (pid,)).fetchone()
        if deja:
            return deja
    pos = db.execute("""select count(*) + 1 from (
        select pid from events where status='confirmé' union select pid from remises
    )""").fetchone()[0]
    if pos <= WARMUP:
        return pos, "initial"
    block, offset = divmod(pos - WARMUP - 1, SIZE)
    row = db.execute("select slot from draws where block=?", (block,)).fetchone()
    if not row:
        if not draw:
            raise ValueError("Exécuter decision avant ce bloc pour enregistrer le tirage.")
        slot = secrets.randbelow(SIZE) + 1
        db.execute("insert into draws values (?,?,?)",
                   (block, slot, datetime.now(timezone.utc).isoformat()))
    else:
        slot = row[0]
    return pos, "échantillon" if slot == offset + 1 else "ordinaire"


def review(db, pid, pos, kind, mark, answer):
    if kind == "échantillon":
        if answer not in ("oui", "non"):
            raise ValueError("Échantillon : indiquer la concordance de la relecture.")
    elif answer is not None:
        raise ValueError("Concordance réservée à l’échantillon.")
    if kind != "ordinaire":
        db.execute("insert into reviews values (?,?,?,?,?,?)",
                   (pid, pos, kind, answer, datetime.now(timezone.utc).isoformat(), mark))


def verify_review(db, pid, pos, kind, mark):
    row = db.execute("""select concordance from reviews
        where pid=? and position=? and kind=? and digest=? order by rowid desc limit 1""",
                     (pid, pos, kind, mark)).fetchone()
    if not row or (kind == "échantillon" and row[0] != "oui"):
        raise ValueError("Relecture humaine requise pour cette version et ce rang.")


def remettre(db, pid, mark, relu, concordance):
    """Réserver le rang une seule fois, après tous les contrôles du fichier."""
    if db.execute("select 1 from remises where pid=?", (pid,)).fetchone():
        raise ValueError("Fichier déjà remis. Aucun second exemplaire.")
    pos, kind = decision(db, draw=True)
    if kind != "ordinaire" and not relu:
        raise ValueError(f"Rang {pos} ({kind}) • relecture humaine requise avant remise.")
    review(db, pid, pos, kind, mark, concordance)
    if concordance == "non":
        return False
    db.execute("insert into remises values (?,?,?,?,?)",
               (pid, pos, kind, mark, datetime.now(timezone.utc).isoformat()))
    return True
