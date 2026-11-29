"""Dashboard des données nettoyées (scraping Selenium) : livres, voitures et bulletins climatologiques."""
import pandas as pd
import streamlit as st

# Ordre chronologique des mois (pour trier les graphiques par période)
NUMERO_MOIS = {
    "janvier": 1, "février": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6,
    "juillet": 7, "août": 8, "septembre": 9, "octobre": 10, "novembre": 11, "décembre": 12,
}

NOMS_INDICATEURS = {
    "tmax_maxmax": "Tmax la plus haute",
    "tmax_minmax": "Tmax la plus basse",
    "tmin_maxmin": "Tmin la plus haute",
    "tmin_minmin": "Tmin la plus basse",
}


def afficher_tableau(dataframe, cle):
    """Dimension puis tableau (dans un bloc repliable pour ne pas alourdir la page)."""
    with st.expander("Voir le tableau des données", expanded=False):
        st.write("Dimension : " + str(dataframe.shape[0]) + " lignes et " + str(dataframe.shape[1]) + " colonnes.")
        st.dataframe(dataframe, key=cle)


# ------------------------------------------------------------
# Livres
# ------------------------------------------------------------
def dashboard_livres(livres):
    st.markdown("#### Livres (books.toscrape.com)")

    # Filtres
    categories = sorted(livres["Type de produit"].dropna().unique())
    colonne_1, colonne_2 = st.columns(2)
    categories_choisies = colonne_1.multiselect("Catégories", categories, key="filtre_livres_categories",
                                                placeholder="Toutes les catégories")
    prix_min = float(livres["prix (£)"].min())
    prix_max = float(livres["prix (£)"].max())
    prix_choisi = colonne_2.slider("Prix (£)", prix_min, prix_max, (prix_min, prix_max), key="filtre_livres_prix")

    donnees = livres[livres["prix (£)"].between(prix_choisi[0], prix_choisi[1])]
    if categories_choisies:
        donnees = donnees[donnees["Type de produit"].isin(categories_choisies)]

    if donnees.empty:
        st.warning("Aucun livre ne correspond à ces filtres.")
        return

    # Indicateurs
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Livres", len(donnees))
    c2.metric("Prix moyen", "£" + str(round(donnees["prix (£)"].mean(), 2)))
    c3.metric("Note moyenne", str(round(donnees["Note du produit"].mean(), 2)) + " / 5")
    c4.metric("En stock", str(round((donnees["Disponibilité"] == "en stock").mean() * 100)) + " %")

    # Graphiques
    gauche, droite = st.columns(2)
    with gauche:
        st.markdown("**Répartition des notes**")
        repartition_notes = donnees["Note du produit"].value_counts().sort_index()
        repartition_notes.index = [str(int(note)) + " étoile(s)" for note in repartition_notes.index]
        st.bar_chart(repartition_notes, sort=False, y_label="Nombre de livres")
    with droite:
        st.markdown("**Prix moyen selon la note (£)**")
        prix_par_note = donnees.groupby("Note du produit")["prix (£)"].mean().round(2)
        prix_par_note.index = [str(int(note)) + " étoile(s)" for note in prix_par_note.index]
        st.bar_chart(prix_par_note, sort=False, y_label="Prix moyen (£)")

    st.markdown("**Prix moyen par catégorie (10 catégories les plus fournies, £)**")
    plus_fournies = donnees["Type de produit"].value_counts().head(10).index
    prix_par_categorie = (donnees[donnees["Type de produit"].isin(plus_fournies)]
                          .groupby("Type de produit")["prix (£)"].mean().round(2))
    st.bar_chart(prix_par_categorie.sort_values(ascending=False), horizontal=True, sort=False, y_label="Prix moyen (£)")

    afficher_tableau(donnees, "tableau_livres")


# ------------------------------------------------------------
# Voitures
# ------------------------------------------------------------
def dashboard_voitures(voitures):
    st.markdown("#### Voitures (gaaraas.com - Dakar Auto)")

    # Filtres
    marques = sorted(voitures["Marque"].dropna().unique())
    boites = sorted(voitures["Boîte de vitesse"].dropna().unique())
    colonne_1, colonne_2, colonne_3 = st.columns(3)
    marques_choisies = colonne_1.multiselect("Marques", marques, key="filtre_voitures_marques",
                                             placeholder="Toutes les marques")
    boites_choisies = colonne_2.multiselect("Boîte de vitesse", boites, key="filtre_voitures_boites",
                                            placeholder="Toutes")
    annee_min = int(voitures["Année"].min())
    annee_max = int(voitures["Année"].max())
    annees_choisies = colonne_3.slider("Année", annee_min, annee_max, (annee_min, annee_max),
                                       key="filtre_voitures_annees")

    donnees = voitures[voitures["Année"].between(annees_choisies[0], annees_choisies[1])]
    if marques_choisies:
        donnees = donnees[donnees["Marque"].isin(marques_choisies)]
    if boites_choisies:
        donnees = donnees[donnees["Boîte de vitesse"].isin(boites_choisies)]

    if donnees.empty:
        st.warning("Aucune voiture ne correspond à ces filtres.")
        return

    # Indicateurs (médiane : moins sensible aux annonces à prix extrêmes)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Annonces", len(donnees))
    c2.metric("Prix médian (FCFA)", format(int(donnees["Prix (FCFA)"].median()), ",").replace(",", " "))
    c3.metric("Kilométrage médian (km)", format(int(donnees["Kilométrage (km)"].median()), ",").replace(",", " "))
    c4.metric("Année médiane", int(donnees["Année"].median()))

    # Graphiques
    gauche, droite = st.columns(2)
    with gauche:
        st.markdown("**Marques les plus présentes (nombre d'annonces)**")
        st.bar_chart(donnees["Marque"].value_counts().head(10), horizontal=True, sort=False,
                     y_label="Nombre d'annonces")
    with droite:
        st.markdown("**Prix médian par marque (10 marques les plus présentes, FCFA)**")
        marques_frequentes = donnees["Marque"].value_counts().head(10).index
        prix_par_marque = (donnees[donnees["Marque"].isin(marques_frequentes)]
                           .groupby("Marque")["Prix (FCFA)"].median())
        st.bar_chart(prix_par_marque.sort_values(ascending=False), horizontal=True, sort=False, y_label="Prix médian (FCFA)")

    gauche, droite = st.columns(2)
    with gauche:
        st.markdown("**Prix médian selon l'année du véhicule (FCFA)**")
        prix_par_annee = donnees.groupby("Année")["Prix (FCFA)"].median()
        prix_par_annee.index = prix_par_annee.index.astype(int).astype(str)
        st.line_chart(prix_par_annee, x_label="Année", y_label="Prix médian (FCFA)")
    with droite:
        st.markdown("**Répartition par boîte de vitesse**")
        st.bar_chart(donnees["Boîte de vitesse"].value_counts(), y_label="Nombre d'annonces")

    afficher_tableau(donnees, "tableau_voitures")


# ------------------------------------------------------------
# Bulletins climatologiques
# ------------------------------------------------------------
def dashboard_bulletins(bulletins):
    st.markdown("#### Bulletins climatologiques (ANACIM)")

    # Colonne "periode" triable : 2020-01 janvier, 2020-02 février, ...
    donnees_completes = bulletins.copy()
    donnees_completes["periode"] = (donnees_completes["annee"].astype(str) + "-"
                                    + donnees_completes["mois"].map(NUMERO_MOIS).astype(str).str.zfill(2)
                                    + " " + donnees_completes["mois"])

    # Filtres
    annees = sorted(donnees_completes["annee"].unique())
    stations = sorted(donnees_completes["station"].unique())
    colonne_1, colonne_2 = st.columns(2)
    annees_choisies = colonne_1.multiselect("Années", annees, key="filtre_bulletins_annees",
                                            placeholder="Toutes les années")
    stations_choisies = colonne_2.multiselect("Stations", stations, key="filtre_bulletins_stations",
                                              placeholder="Toutes les stations")

    donnees = donnees_completes
    if annees_choisies:
        donnees = donnees[donnees["annee"].isin(annees_choisies)]
    if stations_choisies:
        donnees = donnees[donnees["station"].isin(stations_choisies)]

    if donnees.empty:
        st.warning("Aucune donnée ne correspond à ces filtres.")
        return

    # Le tableau des données, directement visible
    st.markdown("**Tableau des données**")
    tableau = (donnees.assign(numero_mois=donnees["mois"].map(NUMERO_MOIS))
               .sort_values(["annee", "numero_mois", "station"])
               .drop(columns=["periode", "numero_mois"]))
    st.write("Dimension : " + str(tableau.shape[0]) + " lignes et " + str(tableau.shape[1]) + " colonnes.")
    st.dataframe(tableau, hide_index=True, key="tableau_bulletins")

    # Indicateurs
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Stations", donnees["station"].nunique())
    c2.metric("Périodes (mois)", donnees["periode"].nunique())
    c3.metric("Tmax la plus haute", str(donnees["tmax_maxmax"].max()) + " °C")
    c4.metric("Tmin la plus basse", str(donnees["tmin_minmin"].min()) + " °C")

    # Graphiques
    st.markdown("**Évolution mensuelle des températures (moyenne des stations choisies, °C)**")
    evolution = donnees.groupby("periode")[list(NOMS_INDICATEURS.keys())].mean().round(1)
    evolution = evolution.rename(columns=NOMS_INDICATEURS)
    st.line_chart(evolution, x_label="Période", y_label="Température (°C)")

    st.markdown("**Température maximale la plus haute par station (°C)**")
    maximum_par_station = donnees.groupby("station")["tmax_maxmax"].max()
    st.bar_chart(maximum_par_station.sort_values(ascending=False), horizontal=True, sort=False, y_label="Tmax la plus haute (°C)")

    st.caption("Tmax = température maximale, Tmin = température minimale. "
               "« la plus haute / la plus basse » : valeurs extrêmes relevées dans le mois.")


# ------------------------------------------------------------
# Page complète
# ------------------------------------------------------------
def afficher_dashboard(livres, voitures, bulletins):
    onglet_livres, onglet_voitures, onglet_bulletins = st.tabs(["Livres", "Voitures", "Bulletins climatologiques"])
    with onglet_livres:
        if livres is None:
            st.error("Fichier data/Data_Collection_1.csv introuvable.")
        else:
            dashboard_livres(livres)
    with onglet_voitures:
        if voitures is None:
            st.error("Fichier data/Data_Collection_2.csv introuvable.")
        else:
            dashboard_voitures(voitures)
    with onglet_bulletins:
        if bulletins is None:
            st.error("Fichier data/Data_Collection_3.csv introuvable.")
        else:
            dashboard_bulletins(bulletins)
