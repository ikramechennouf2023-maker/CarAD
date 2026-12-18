"""
Base de données SQLite de l'application CarAD.
Tables : utilisateurs, locations (départ / retour), controles (une photo analysée), dommages (nouveaux au retour).
"""
import hashlib
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
DB_PATH = RACINE / "data" / "app" / "carad.db"
PHOTOS = RACINE / "data" / "app" / "photos"
ITERATIONS = 200_000


@contextmanager
def connexion():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    PHOTOS.mkdir(parents=True, exist_ok=True)
    with connexion() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS utilisateurs (
            identifiant TEXT PRIMARY KEY, hash TEXT, sel TEXT, role TEXT, nom TEXT);
        CREATE TABLE IF NOT EXISTS locations (
            id INTEGER PRIMARY KEY AUTOINCREMENT, immatriculation TEXT, client TEXT,
            date_depart TEXT, agent_depart TEXT, date_retour TEXT, agent_retour TEXT,
            statut TEXT DEFAULT 'en_cours', nouveaux_dommages INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS controles (
            id INTEGER PRIMARY KEY AUTOINCREMENT, location_id INTEGER, moment TEXT, vue TEXT,
            photo TEXT, carte TEXT, score REAL, defaut INTEGER, nb_zones INTEGER,
            date TEXT, agent TEXT);
        CREATE TABLE IF NOT EXISTS dommages (
            id INTEGER PRIMARY KEY AUTOINCREMENT, location_id INTEGER, vue TEXT,
            position TEXT, surface INTEGER, x INTEGER, y INTEGER, w INTEGER, h INTEGER);
        """)


def maintenant():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


# ---------- UTILISATEURS (mots de passe hachés, jamais en clair) ----------

def _hacher(mot_de_passe, sel):
    return hashlib.pbkdf2_hmac("sha256", mot_de_passe.encode(), bytes.fromhex(sel), ITERATIONS).hex()


def creer_utilisateur(identifiant, mot_de_passe, role, nom=""):
    sel = secrets.token_hex(16)
    with connexion() as c:
        c.execute("INSERT OR REPLACE INTO utilisateurs VALUES (?, ?, ?, ?, ?)",
                  (identifiant, _hacher(mot_de_passe, sel), sel, role, nom or identifiant))


def verifier(identifiant, mot_de_passe):
    with connexion() as c:
        u = c.execute("SELECT * FROM utilisateurs WHERE identifiant = ?", (identifiant,)).fetchone()
    if u and secrets.compare_digest(u["hash"], _hacher(mot_de_passe, u["sel"])):
        return dict(u)
    return None


def nb_utilisateurs():
    with connexion() as c:
        return c.execute("SELECT COUNT(*) FROM utilisateurs").fetchone()[0]


def utilisateurs():
    with connexion() as c:
        return [dict(r) for r in c.execute("SELECT identifiant, role, nom FROM utilisateurs ORDER BY role, identifiant")]


def supprimer_utilisateur(identifiant):
    with connexion() as c:
        c.execute("DELETE FROM utilisateurs WHERE identifiant = ?", (identifiant,))


# ---------- LOCATIONS ----------

def nouvelle_location(immatriculation, client, agent):
    with connexion() as c:
        cur = c.execute("INSERT INTO locations (immatriculation, client, date_depart, agent_depart) VALUES (?, ?, ?, ?)",
                        (immatriculation.upper().strip(), client.strip(), maintenant(), agent))
        return cur.lastrowid


def locations_en_cours():
    with connexion() as c:
        return [dict(r) for r in c.execute("SELECT * FROM locations WHERE statut = 'en_cours' ORDER BY id DESC")]


def location(id_):
    with connexion() as c:
        r = c.execute("SELECT * FROM locations WHERE id = ?", (id_,)).fetchone()
        return dict(r) if r else None


def terminer_location(id_, agent, nouveaux):
    with connexion() as c:
        c.execute("UPDATE locations SET statut='terminee', date_retour=?, agent_retour=?, nouveaux_dommages=? WHERE id=?",
                  (maintenant(), agent, nouveaux, id_))


def toutes_locations():
    with connexion() as c:
        return [dict(r) for r in c.execute("SELECT * FROM locations ORDER BY id DESC")]


# ---------- CONTRÔLES ET DOMMAGES ----------

def ajouter_controle(location_id, moment, vue, photo, carte, score, defaut, nb_zones, agent):
    with connexion() as c:
        c.execute("INSERT INTO controles (location_id, moment, vue, photo, carte, score, defaut, nb_zones, date, agent) "
                  "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                  (location_id, moment, vue, photo, carte, score, int(defaut), nb_zones, maintenant(), agent))


def controles(location_id=None, moment=None):
    req, par = "SELECT * FROM controles WHERE 1=1", []
    if location_id is not None:
        req += " AND location_id = ?"; par.append(location_id)
    if moment:
        req += " AND moment = ?"; par.append(moment)
    with connexion() as c:
        return [dict(r) for r in c.execute(req + " ORDER BY id DESC", par)]


def ajouter_dommage(location_id, vue, d):
    with connexion() as c:
        c.execute("INSERT INTO dommages (location_id, vue, position, surface, x, y, w, h) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                  (location_id, vue, d["position"], d["surface"], *d["boite"]))


def dommages(location_id=None):
    req, par = "SELECT * FROM dommages", []
    if location_id is not None:
        req += " WHERE location_id = ?"; par.append(location_id)
    with connexion() as c:
        return [dict(r) for r in c.execute(req + " ORDER BY id", par)]
