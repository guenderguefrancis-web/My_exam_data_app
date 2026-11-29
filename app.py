import streamlit as st
import pandas as pd

import scraping
import base_donnees
import dashboard

# Pages maximum que l'utilisateur peut demander
NB_PAGES_MAX = 100

# Liens des formulaires d'évaluation
LIEN_GOOGLE_FORMS = "https://docs.google.com/forms/d/e/1FAIpQLSeKdwEGaya1dIT4UlP4atcy4bJWmvtqR7pyR4UneDH3sliijQ/viewform"
LIEN_KOBO = "https://ee.kobotoolbox.org/x/hAK5tCB3"

# Doit être la toute première commande Streamlit
st.set_page_config(page_title="MY DATA APP", layout="wide")

# Titre et description
st.markdown("<h1 style='text-align: center;'>MY DATA APP</h1>", unsafe_allow_html=True)

st.markdown("""
Cette application permet de collecter, télécharger et visualiser des données sur des livres,
des voitures d'occasion et la climatologie du Sénégal.
* **Bibliothèques Python :** pandas, streamlit, requests, BeautifulSoup
* **Sources des données :** [Books to Scrape](https://books.toscrape.com/),
[Gaaraas - Dakar Auto](https://www.gaaraas.com/fr/users/dakar-auto),
bulletins climatologiques de l'ANACIM
""")

# Styles des boutons (centrés, comme dans l'exemple)
st.markdown("""
<style>
div.stButton {text-align:center}
.stButton>button {
    font-size: 12px;
    height: 3em;
    width: 25em;
    max-width: 100%;
}
</style>""", unsafe_allow_html=True)


# Fonctions de chargement des données (le cache évite de relire le fichier à chaque action)
@st.cache_data
def charger_csv(chemin):
    return pd.read_csv(chemin)


@st.cache_data
def charger_csv_optionnel(chemin, renommage=None):
    # Comme charger_csv, mais renvoie None si le fichier n'existe pas (le dashboard affiche alors un message)
    try:
        return pd.read_csv(chemin, encoding="utf-8-sig").rename(columns=renommage or {})
    except FileNotFoundError:
        return None


@st.cache_data
def lire_fichier(chemin):
    # Contenu exact du fichier, pour que le téléchargement soit identique à l'original
    with open(chemin, "rb") as fichier:
        return fichier.read()


# Affichage d'un jeu de données : un bouton, puis la dimension et le tableau
def afficher_donnees(dataframe, titre, cle):
    if st.button(titre, key=cle):
        st.subheader("Dimension des données")
        st.write("Dimension : " + str(dataframe.shape[0]) + " lignes et " + str(dataframe.shape[1]) + " colonnes.")
        st.dataframe(dataframe)


# Création de la base SQLite au premier lancement (les tables existantes ne sont jamais écrasées)
@st.cache_resource
def initialiser_base():
    base_donnees.preparer_base()
    return True


initialiser_base()

# Menu dans la barre latérale
section = st.sidebar.radio(
    "Menu",
    ["Accueil", "Scraper des données", "Données brutes (Web Scraper)", "Dashboard", "Évaluation"]
)

# ------------------------------------------------------------
# Accueil
# ------------------------------------------------------------
if section == "Accueil":
    st.subheader("Que peut-on faire ici ?")
    st.markdown("""
* **Scraper des données :** lancer une collecte sur plusieurs pages.
* **Données brutes (Web Scraper) :** consulter et télécharger les données non nettoyées.
* **Dashboard :** visualiser les données nettoyées (livres, voitures, bulletins climatologiques).
* **Évaluation :** donner votre avis sur l'application (Google Forms ou Kobo).

Choisissez une section dans le menu à gauche.
""")

# ------------------------------------------------------------
# Scraper des données (requests + BeautifulSoup)
# ------------------------------------------------------------
elif section == "Scraper des données":
    st.subheader("Scraper des données sur plusieurs pages")
    st.write("Choisissez le site et le nombre de pages à parcourir (" + str(NB_PAGES_MAX) + " pages au maximum). "
             "La collecte s'arrête d'elle-même quand le site n'a plus de pages.")

    site = st.selectbox("Site à scraper", ["Livres (books.toscrape.com)", "Voitures (gaaraas.com - Dakar Auto)"])
    nb_pages = st.number_input("Nombre de pages", min_value=1, max_value=NB_PAGES_MAX, value=1, step=1)

    if st.button("Lancer le scraping", key="lancer_scraping"):
        barre = st.progress(0.0, text="Démarrage...")

        def mettre_a_jour(avancement, texte):
            barre.progress(min(avancement, 1.0), text=texte)

        if site.startswith("Livres"):
            nom_table = "livres"
            resultat = scraping.scraper_livres(int(nb_pages), mettre_a_jour)
        else:
            nom_table = "voitures"
            resultat = scraping.scraper_voitures(int(nb_pages), mettre_a_jour)
        barre.empty()

        # Le résultat est gardé en mémoire : il reste affiché quand on clique sur le bouton de téléchargement
        st.session_state["resultat_scraping"] = {
            "table": nom_table,
            "donnees": pd.DataFrame(resultat["lignes"]),
            "echecs": resultat["echecs"],
            "pages_lues": resultat["pages_lues"],
            "erreur": resultat["erreur"],
            "enregistre": False,
        }

    resultat_scraping = st.session_state.get("resultat_scraping")
    if resultat_scraping is not None:
        donnees_scrapees = resultat_scraping["donnees"]

        if resultat_scraping["erreur"]:
            st.error("La collecte s'est arrêtée : " + resultat_scraping["erreur"])
        if donnees_scrapees.empty:
            st.warning("Aucune donnée collectée. Le site est peut-être inaccessible ou sa structure a changé.")
        else:
            st.success(str(resultat_scraping["pages_lues"]) + " page(s) parcourue(s), "
                       + str(len(donnees_scrapees)) + " fiche(s) collectée(s).")
            if resultat_scraping["echecs"]:
                st.warning(str(len(resultat_scraping["echecs"])) + " fiche(s) n'ont pas pu être lues.")

            st.write("Dimension : " + str(donnees_scrapees.shape[0]) + " lignes et "
                     + str(donnees_scrapees.shape[1]) + " colonnes.")
            st.dataframe(donnees_scrapees)

            st.download_button(
                "Télécharger les données collectées (CSV)",
                data=donnees_scrapees.to_csv(index=False).encode("utf-8-sig"),
                file_name=resultat_scraping["table"] + "_scraping.csv",
                mime="text/csv",
                key="telechargement_scraping",
                on_click="ignore"
            )

            # Enregistrement dans la base (une seule fois par collecte)
            if resultat_scraping["enregistre"]:
                st.info("Ces données sont déjà enregistrées dans la table « " + resultat_scraping["table"] + " ».")
            elif st.button("Enregistrer dans la base de données", key="enregistrer_scraping"):
                nombre = base_donnees.enregistrer(resultat_scraping["table"], donnees_scrapees)
                resultat_scraping["enregistre"] = True
                st.success(str(nombre) + " ligne(s) ajoutée(s) à la table « " + resultat_scraping["table"] + " ».")

    # État de la base
    st.markdown("#### État de la base de données")
    nombres = base_donnees.compter_lignes()
    st.dataframe(pd.DataFrame({"Table": list(nombres.keys()), "Lignes": list(nombres.values())}), hide_index=True)

# ------------------------------------------------------------
# Données brutes issues de Web Scraper
# ------------------------------------------------------------
elif section == "Données brutes (Web Scraper)":
    st.subheader("Données brutes issues de Web Scraper (non nettoyées)")
    st.write("Fichiers exportés tels quels par l'extension Web Scraper, sans aucun nettoyage.")

    st.markdown("#### Livres (books.toscrape.com)")
    afficher_donnees(charger_csv("data/Examen_Data_Collection1.csv"), "Afficher les données brutes des livres", "livres_brut")
    st.download_button(
        "Télécharger les données brutes des livres (CSV)",
        data=lire_fichier("data/Examen_Data_Collection1.csv"),
        file_name="livres_brut_web_scraper.csv",
        mime="text/csv",
        key="telechargement_livres",
        on_click="ignore"
    )

    st.markdown("#### Voitures (gaaraas.com)")
    afficher_donnees(charger_csv("data/Examen_Data_Collection2.csv"), "Afficher les données brutes des voitures", "voitures_brut")
    st.download_button(
        "Télécharger les données brutes des voitures (CSV)",
        data=lire_fichier("data/Examen_Data_Collection2.csv"),
        file_name="voitures_brut_web_scraper.csv",
        mime="text/csv",
        key="telechargement_voitures",
        on_click="ignore"
    )

# ------------------------------------------------------------
# Dashboard des données nettoyées (scraping Selenium)
# ------------------------------------------------------------
elif section == "Dashboard":
    st.subheader("Dashboard des données nettoyées")
    st.write("Données collectées avec Selenium puis nettoyées : livres, voitures et bulletins climatologiques.")
    dashboard.afficher_dashboard(
        charger_csv_optionnel("data/Data_Collection_1.csv", base_donnees.RENOMMAGE_LIVRES),
        charger_csv_optionnel("data/Data_Collection_2.csv", base_donnees.RENOMMAGE_VOITURES),
        charger_csv_optionnel("data/Data_Collection_3.csv"),
    )

# ------------------------------------------------------------
# Évaluation : accès aux deux formulaires
# ------------------------------------------------------------
elif section == "Évaluation":
    st.subheader("Évaluation de l'application")
    st.write("Votre avis nous aide à améliorer l'application. Le même formulaire est disponible en deux versions :")
    st.link_button("Formulaire Google Forms", LIEN_GOOGLE_FORMS)
    st.link_button("Formulaire Kobo", LIEN_KOBO)
