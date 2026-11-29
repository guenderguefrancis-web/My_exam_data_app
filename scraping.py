"""Scraping avec requests et BeautifulSoup :
livres (books.toscrape.com) et voitures (gaaraas.com, Dakar Auto)."""
import re
import time
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

EN_TETES = {"User-Agent": "Mozilla/5.0 (compatible; MyDataApp/1.0)"}
DELAI = 0.2   # pause (en secondes) entre deux fiches, pour ne pas surcharger le site

URL_LIVRES = "https://books.toscrape.com/catalogue/page-{}.html"
URL_VOITURES = "https://www.gaaraas.com/fr/users/dakar-auto?page={}"

NOTES = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}


def lire_page(url):
    """Télécharge une page et la transforme en objet BeautifulSoup."""
    reponse = requests.get(url, headers=EN_TETES, timeout=20)
    reponse.raise_for_status()
    # .content : BeautifulSoup détecte lui-même l'encodage (évite "Â£" à la place de "£")
    return BeautifulSoup(reponse.content, "html.parser")


def garder_chiffres(texte):
    """'140 000 km' -> 140000 ; None si le texte ne contient aucun chiffre."""
    if texte is None:
        return None
    chiffres = re.sub(r"\D", "", texte)
    if chiffres:
        return int(chiffres)
    return None


# ------------------------------------------------------------
# Extraction d'une fiche
# ------------------------------------------------------------
def extraire_livre(soup):
    """Extrait les champs d'une page de livre (mêmes colonnes que le notebook Selenium)."""
    titre = soup.select_one("div.product_main h1").get_text(strip=True)

    # Prix : "£51.77" -> 51.77
    prix = float(soup.select_one("p.price_color").get_text(strip=True).split("£")[1])

    # Stock : "In stock (22 available)" -> "en stock" et 22
    texte_stock = soup.select_one("p.availability").get_text(" ", strip=True)
    if texte_stock.startswith("In stock"):
        disponibilite = "en stock"
    else:
        disponibilite = "rupture de stock"
    resultat_nombre = re.search(r"\((\d+) available\)", texte_stock)
    if resultat_nombre:
        nombre_de_produits = int(resultat_nombre.group(1))
    else:
        nombre_de_produits = None

    # Note : la valeur est dans la classe ("star-rating Three")
    note = 0
    for nom_classe in soup.select_one("p.star-rating").get("class", []):
        if nom_classe in NOTES:
            note = NOTES[nom_classe]

    # Description : absente pour certains livres
    element_description = soup.select_one("#product_description + p")
    if element_description:
        description = element_description.get_text(strip=True)
    else:
        description = "Sans description"

    # Catégorie : 3e élément du fil d'Ariane
    element_categorie = soup.select_one("ul.breadcrumb li:nth-of-type(3) a")
    if element_categorie:
        categorie = element_categorie.get_text(strip=True)
    else:
        categorie = None

    # Tableau d'informations : on lit chaque ligne par son libellé (UPC, Tax, Number of reviews...)
    infos = {}
    for ligne in soup.select("table.table-striped tr"):
        entete = ligne.find("th")
        valeur = ligne.find("td")
        if entete and valeur:
            infos[entete.get_text(strip=True)] = valeur.get_text(strip=True)
    nombre_reviews = garder_chiffres(infos.get("Number of reviews"))
    if "Tax" in infos and "£" in infos["Tax"]:
        taxe = float(infos["Tax"].split("£")[1])
    else:
        taxe = None

    return {
        "Titre du livre": titre,
        "prix (£)": prix,
        "Disponibilité": disponibilite,
        "Nombre de produits": nombre_de_produits,
        "Note du produit": note,
        "Nombre de reviews": nombre_reviews,
        "Description": description,
        "Type de produit": categorie,
        "Taxe (£)": taxe,
    }


def extraire_voiture(soup):
    """Extrait les champs d'une annonce de voiture (mêmes sélecteurs que le notebook Selenium)."""
    # Titre h2 : marque = 1er mot, modèle = le reste
    element_titre = soup.select_one("h2")
    titre = element_titre.get_text(" ", strip=True) if element_titre else ""
    marque, _, modele = titre.partition(" ")

    # Propriétés du véhicule, par position : 2 = boîte, 3 = kilométrage, 4 = année
    valeurs = {}
    for position in (2, 3, 4):
        selecteur = "div.vehicle-properties div.prop:nth-of-type(" + str(position) + ") div span:nth-of-type(2)"
        element = soup.select_one(selecteur)
        if element:
            valeurs[position] = element.get_text(strip=True)
        else:
            valeurs[position] = None

    annee = garder_chiffres(valeurs[4])
    if annee is not None and not (1900 <= annee <= 2100):
        annee = None

    element_prix = soup.select_one("span.price")
    if element_prix:
        prix = garder_chiffres(element_prix.get_text(strip=True))
    else:
        prix = None

    element_region = soup.select_one("div.ad-title span")
    if element_region:
        region = element_region.get_text(strip=True)
    else:
        region = None

    return {
        "Marque": marque,
        "Modèle": modele,
        "Année": annee,
        "Kilométrage (km)": garder_chiffres(valeurs[3]),
        "Prix (FCFA)": prix,
        "Boîte de vitesse": valeurs[2],
        "Région": region,
    }


# ------------------------------------------------------------
# Collecte sur plusieurs pages
# ------------------------------------------------------------
def collecter(modele_url, selecteur_liens, extraire, nb_pages, progression=None):
    """Parcourt les pages de liste, visite chaque fiche et extrait ses champs.

    Retourne un dictionnaire :
      lignes     : liste de dictionnaires (une ligne par fiche)
      echecs     : adresses des fiches qui n'ont pas pu être lues
      pages_lues : nombre de pages de liste réellement parcourues
      erreur     : message si la collecte s'est arrêtée sur une erreur réseau, sinon None
    """
    lignes = []
    echecs = []
    urls_vues = set()
    pages_lues = 0
    erreur = None

    for numero in range(1, nb_pages + 1):
        url_liste = modele_url.format(numero)
        try:
            soup = lire_page(url_liste)
        except requests.HTTPError as e:
            if e.response is not None and e.response.status_code == 404:
                break   # le site n'a plus de pages
            erreur = "Page " + str(numero) + " : " + str(e)
            break
        except requests.RequestException as e:
            erreur = "Page " + str(numero) + " : " + str(e)
            break

        # On collecte d'abord les adresses des fiches de la page
        liens = []
        for balise in soup.select(selecteur_liens):
            if balise.get("href"):
                liens.append(urljoin(url_liste, balise["href"]))
        nouveaux = [lien for lien in liens if lien not in urls_vues]
        if not nouveaux:
            break   # page vide ou déjà vue : fin des annonces
        pages_lues += 1

        # Puis on visite chaque fiche
        for i, lien in enumerate(nouveaux):
            urls_vues.add(lien)
            try:
                lignes.append(extraire(lire_page(lien)))
            except Exception:
                echecs.append(lien)
            if progression:
                avancement = (numero - 1 + (i + 1) / len(nouveaux)) / nb_pages
                progression(avancement, "Page " + str(numero) + " sur " + str(nb_pages))
            time.sleep(DELAI)

    return {"lignes": lignes, "echecs": echecs, "pages_lues": pages_lues, "erreur": erreur}


def scraper_livres(nb_pages, progression=None):
    return collecter(URL_LIVRES, "article.product_pod h3 a", extraire_livre, nb_pages, progression)


def scraper_voitures(nb_pages, progression=None):
    return collecter(URL_VOITURES, "a.common-ad-card", extraire_voiture, nb_pages, progression)
