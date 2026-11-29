"""Base de données SQLite de l'application (fichier data/app.db).

Tables :
  livres_brut, voitures_brut : données brutes de Web Scraper, telles quelles
  livres, voitures           : données nettoyées (Selenium) et données collectées par l'application
                               (colonnes methode et date_collecte)
  bulletins                  : bulletins climatologiques nettoyés
"""
import sqlite3
from datetime import datetime

import pandas as pd

CHEMIN_BASE = "data/app.db"

# Fichiers CSV utilisés pour remplir la base au premier démarrage
CSV_LIVRES_BRUT = "data/Examen_Data_Collection1.csv"
CSV_VOITURES_BRUT = "data/Examen_Data_Collection2.csv"
CSV_LIVRES_NETTOYE = "data/Data_Collection_1.csv"
CSV_VOITURES_NETTOYE = "data/Data_Collection_2.csv"
CSV_BULLETINS = "data/Data_Collection_3.csv"

COLONNES_LIVRES = ["Titre du livre", "prix (£)", "Disponibilité", "Nombre de produits", "Note du produit",
                   "Nombre de reviews", "Description", "Type de produit", "Taxe (£)"]
COLONNES_VOITURES = ["Marque", "Modèle", "Année", "Kilométrage (km)", "Prix (FCFA)", "Boîte de vitesse", "Région"]

# Les unités (£, km, FCFA) sont dans le nom des colonnes. Ce renommage met aussi à jour les anciens CSV
# (sans unité) ; il ne change rien si les colonnes ont déjà le nouveau nom.
RENOMMAGE_LIVRES = {"prix": "prix (£)", "Taxe": "Taxe (£)"}
RENOMMAGE_VOITURES = {"Kilométrage": "Kilométrage (km)", "Prix": "Prix (FCFA)"}

TABLES = ["livres_brut", "voitures_brut", "livres", "voitures", "bulletins"]


def ouvrir_connexion():
    return sqlite3.connect(CHEMIN_BASE)


def table_existe(connexion, nom_table):
    resultat = connexion.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (nom_table,))
    return resultat.fetchone() is not None


def lire_csv(chemin):
    """Lit un CSV ; renvoie None si le fichier n'existe pas."""
    try:
        return pd.read_csv(chemin, encoding="utf-8-sig")
    except FileNotFoundError:
        return None


def preparer_base():
    """Crée les tables manquantes et les remplit à partir des CSV (sans jamais écraser l'existant)."""
    connexion = ouvrir_connexion()

    # Tables livres et voitures : colonnes nettoyées + methode + date_collecte
    connexion.execute("""
    CREATE TABLE IF NOT EXISTS livres (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        "Titre du livre" TEXT,
        "prix (£)" REAL,
        "Disponibilité" TEXT,
        "Nombre de produits" INTEGER,
        "Note du produit" INTEGER,
        "Nombre de reviews" INTEGER,
        "Description" TEXT,
        "Type de produit" TEXT,
        "Taxe (£)" REAL,
        methode TEXT,
        date_collecte TEXT
    )
    """)
    connexion.execute("""
    CREATE TABLE IF NOT EXISTS voitures (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        "Marque" TEXT,
        "Modèle" TEXT,
        "Année" INTEGER,
        "Kilométrage (km)" INTEGER,
        "Prix (FCFA)" INTEGER,
        "Boîte de vitesse" TEXT,
        "Région" TEXT,
        methode TEXT,
        date_collecte TEXT
    )
    """)
    connexion.commit()

    # Tables brutes et bulletins : créées une seule fois à partir des CSV
    for nom_table, chemin in [("livres_brut", CSV_LIVRES_BRUT),
                              ("voitures_brut", CSV_VOITURES_BRUT),
                              ("bulletins", CSV_BULLETINS)]:
        if not table_existe(connexion, nom_table):
            donnees = lire_csv(chemin)
            if donnees is not None:
                donnees.to_sql(nom_table, connexion, index=False)

    # Données nettoyées de Selenium : ajoutées une seule fois dans livres et voitures
    for nom_table, chemin, colonnes, renommage in [("livres", CSV_LIVRES_NETTOYE, COLONNES_LIVRES, RENOMMAGE_LIVRES),
                                                   ("voitures", CSV_VOITURES_NETTOYE, COLONNES_VOITURES, RENOMMAGE_VOITURES)]:
        deja_charge = connexion.execute(
            "SELECT COUNT(*) FROM " + nom_table + " WHERE methode = 'Selenium'").fetchone()[0]
        if deja_charge == 0:
            donnees = lire_csv(chemin)
            if donnees is not None:
                donnees = donnees.rename(columns=renommage)[colonnes].copy()   # on ignore les colonnes en plus (indicateurs)
                donnees["methode"] = "Selenium"
                donnees["date_collecte"] = None
                donnees.to_sql(nom_table, connexion, if_exists="append", index=False)

    connexion.commit()
    connexion.close()


def enregistrer(nom_table, dataframe):
    """Ajoute les lignes collectées dans la table (livres ou voitures) et renvoie leur nombre."""
    donnees = dataframe.copy()
    donnees["methode"] = "BeautifulSoup"
    donnees["date_collecte"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    connexion = ouvrir_connexion()
    donnees.to_sql(nom_table, connexion, if_exists="append", index=False)
    connexion.commit()
    connexion.close()
    return len(donnees)


def compter_lignes():
    """Nombre de lignes de chaque table : {nom_table: nombre}."""
    connexion = ouvrir_connexion()
    nombres = {}
    for nom_table in TABLES:
        if table_existe(connexion, nom_table):
            nombres[nom_table] = connexion.execute("SELECT COUNT(*) FROM " + nom_table).fetchone()[0]
        else:
            nombres[nom_table] = 0
    connexion.close()
    return nombres
