# Performance de collecte des déchets ménagers en France (SINOE / ADEME)

**Projet individuel BDML3 · Data Visualization, Data Storytelling & Business Intelligence**

**Application en ligne : https://dechets-menagers-sinoe.streamlit.app/**

Un tableau de bord Streamlit d'aide à la décision qui répond à une question :

> **Où les ordures ménagères résiduelles restent-elles trop élevées en France, progressent-elles assez vite, et
> où l'action publique doit-elle se concentrer ?**

---

## 1. Problématique et décideur

| | |
|---|---|
| **Problème** | Les ordures ménagères résiduelles (OMR, la poubelle non triée) sont incinérées ou enfouies : c'est le flux le plus coûteux et le plus polluant. La loi AGEC (2020) vise une baisse des déchets ménagers par habitant et, depuis le 1er janvier 2024, le tri à la source des biodéchets est obligatoire. |
| **Utilisateur cible** | Un **chargé de mission prévention et planification des déchets** en Région (Conseil régional, qui pilote le PRPGD) ou à la direction régionale de l'ADEME. |
| **Décisions éclairées** | Où cibler les subventions et l'appui technique · quel levier pousser (tri des emballages et du verre ou collecte des biodéchets) · de quels départements pairs s'inspirer · quoi surveiller lors des prochaines enquêtes. |

### Questions métier

1. Comment la collecte a-t-elle évolué depuis 2009, et les progrès accélèrent-ils ou ralentissent-ils ? *(Tendances)*
2. Quelles régions et quels départements sont les plus et les moins performants, et quel est l'écart ? *(Carte et classement)*
3. Comment un département se situe-t-il par rapport à sa région et à la moyenne nationale ? *(Benchmark)*
4. Quels territoires demandent une attention particulière (OMR élevées **et** tri faible), et où sont les anomalies ? *(Scorecard)*
5. Quels flux expliquent le résultat, et que changerait la collecte des biodéchets ? *(Composition et simulation)*

---

## 2. Jeu de données

- **Nom :** SINOE® - *Performance de collecte OMA par type de déchet et par département* (ADEME)
- **Portail :** data.gouv.fr - <https://www.data.gouv.fr/datasets/sinoe-r-performance-de-collecte-oma-par-type-de-dechet-et-par-departement>
- **Fichier brut utilisé :** <https://data.ademe.fr/data-fair/api/v1/datasets/performances-collecte-oma-par-type-dechet-par-dept/convert>
  (enregistré sous `data/sinoe_oma_dept.csv`, 2 355 lignes, téléchargé le 30/11/2026)
- **Licence :** Licence Ouverte / Etalab
- **Granularité :** année d'enquête × département × type de déchet. Enquêtes tous les deux ans : 2009, 2011, …, 2021.
- **Colonnes :** `ANNEE`, `C_REGION`, `L_REGION`, `C_DEPT`, `N_DEPT`, `C_TYP_REG_DECHET`, `L_TYP_REG_DECHET`,
  `TONNAGE_T` (tonnes), `VA_POPANNEE` (population résidente), `RATIO_KG_HAB` (kg/habitant).
- **Flux :** 08A ordures résiduelles (OMR) · 08B emballages et papiers · 08C verre · 08D biodéchets alimentaires.
- **Carte :** contours des départements issus de `gregoiredavid/france-geojson` (version simplifiée, coordonnées
  arrondies), enregistrés sous `data/departements.geojson`.

**OMA** (*ordures ménagères et assimilées*) = OMR + collectes séparées assurées par le service public. Elles
**excluent les déchèteries**.

### Adéquation avec le sujet

| Critère du sujet | Ce jeu de données |
|---|---|
| Portail approuvé | data.gouv.fr |
| Taille raisonnable | 2 355 lignes |
| Question métier / politique publique claire | réduction des OMR, déploiement des biodéchets |
| Dimension temporelle | 7 enquêtes, 2009-2021 |
| Dimension géographique | 13 régions, 96 départements + outre-mer |
| Mesures transformables en KPI | tonnes, population, kg/hab, 4 flux |
| Comparaisons possibles | départements, régions, années, flux |

---

## 3. Préparation des données (`src/data.py`)

1. Lecture du CSV en texte ; conversion des virgules décimales ; codes département conservés en texte (`01`, `2A`, `971`).
2. Contrôles qualité : valeurs manquantes (0), doublons année × département × flux (0), tonnages négatifs (0),
   codes de flux inconnus (0), population cohérente entre les flux d'un même département-année (0 incohérence).
3. **Validation :** kg/hab recalculés (`tonnes × 1000 / population`) et comparés au ratio publié : 0 écart
   supérieur à 0,01 kg (écart max 0,005 = arrondi).
4. Pivot en une ligne par département × année ; mesures dérivées : OMA, taux de collecte séparée, évolution vs
   enquête précédente et vs première enquête.
5. **Tous les agrégats sont pondérés par la population** (somme des tonnes / somme des populations), jamais une
   moyenne de ratios.
6. Détection d'anomalies : valeurs atypiques de Tukey (1,5×IQR) sur les OMR par année ; sauts de plus de ±20 %
   entre deux enquêtes.

**Hypothèses et limites (aussi affichées dans l'app)**

- Un flux biodéchets non déclaré pour un département-année est compté à 0 t (déclaré par 13 territoires en 2009,
  52 en 2021).
- 9 lignes à 0 t (surtout emballages/verre en outre-mer) sont conservées comme absences de service plausibles.
- L'outre-mer est exclu par défaut (couverture irrégulière : Mayotte, Saint-Martin, Polynésie, Nouvelle-Calédonie
  n'apparaissent que dans certaines enquêtes). Les 96 départements métropolitains sont présents dans les 7 enquêtes.
- Les ratios utilisent la population **résidente** : les départements touristiques sont mécaniquement pénalisés.
- La corrélation entre tri et OMR n'est pas une preuve de causalité. Dernières données : 2021.

---

## 4. KPI

| KPI | Définition | Question de pilotage |
|---|---|---|
| Déchets collectés (OMA) | Σ tonnes OMA / Σ population (kg/hab) | Combien le service public collecte-t-il ? |
| Ordures résiduelles (OMR) | Σ tonnes OMR / Σ population (kg/hab) | Combien reste non trié ? (KPI principal, plus bas = mieux) |
| Taux de collecte séparée | (emballages + verre + biodéchets) / OMA (%) | Quelle part de la collecte est triée ? |
| Emballages + verre triés | emballages et papiers + verre (kg/hab) | Le tri progresse-t-il ? |
| Couverture biodéchets | Nb de départements ≥ 1 kg/hab de biodéchets | L'obligation de 2024 est-elle préparée ? |
| Évolution des OMR depuis 2009 / vs enquête précédente | % | Progresse-t-on, et à quel rythme ? |
| Écart pire / meilleur | OMR max ÷ OMR min | Quelle est l'inégalité entre territoires ? |
| Score de performance composite | score min-max pondéré (voir l'app) | Qui sont les leaders et les retardataires ? |

---

## 5. Structure de l'application

```
app.py                    # point d'entrée : navigation et filtres globaux dans la barre latérale
src/data.py               # ingestion, nettoyage, validation, KPI (mis en cache avec st.cache_data)
src/charts.py             # graphiques Plotly, un système de couleurs cohérent
src/views.py              # une fonction par section du tableau de bord
tests/test_app.py         # tests de fumée (chaque section × plusieurs combinaisons de filtres)
scripts/download_data.py  # retélécharge les données brutes
data/sinoe_oma_dept.csv   # jeu de données brut (ADEME)
data/departements.geojson # contours des départements
.streamlit/config.toml    # thème
```

**Sections (fil narratif) :** 1 Pourquoi c'est important (accroche, utilisateur, questions, données) → 2 Vue
exécutive (10 KPI, phrase de synthèse générée automatiquement) → 3 Où ? (carte choroplèthe, Top/Flop N, régions
vs référence, distribution) → 4 Quand ? (composition empilée, évolution en indice, régions vs national, heatmap)
→ 5 Benchmark d'un département (exploration France → Région → Département, tableau valeur | référence | écart |
%) → 6 Zones d'attention (quadrant prioritaire, scorecard composite à poids réglables, anomalies) → 7 Simulation
→ 8 Données et qualité (tableau interactif, export CSV, rapport qualité) → **9 Aide à la décision /
Recommandations** (3 enseignements, 2 recommandations, 1 limite).

**Filtres globaux (barre latérale) :** année d'enquête, inclusion de l'outre-mer, régions, indicateur.
**Contrôles locaux :** Top/Flop N, régions mises en évidence, région/département/année du benchmark, poids du
score, curseurs de simulation, recherche et années du tableau.

### Correspondance avec les exigences minimales

| Exigence | Où |
|---|---|
| ≥ 5 KPI | Vue exécutive (10 indicateurs) |
| ≥ 5 visualisations interactives | 15 graphiques Plotly (carte, classements, barres, boîtes à moustaches, courbes, heatmap, nuage de points, scorecard…) |
| ≥ 4 filtres | 4 filtres globaux + 12 contrôles locaux |
| Tableau interactif | Explorateur de données, tableau du benchmark |
| Carte / série temporelle | Section 3 (carte), section 4 (tendances) |
| Comparaison / benchmark | Section 5 (valeur vs région vs national, écart, %), lignes de référence partout |
| Classement / segmentation | Top/Flop N, segmentation en quadrants, scorecard composite |
| 3 enseignements · 2 recommandations · 1 limite | Section 9 |
| Export | Téléchargement CSV du tableau et du scorecard |
| Cache | `st.cache_data` sur le chargement, le nettoyage et la transformation |

---

## 6. Lancer l'application

```bash
python -m venv .venv
source .venv/bin/activate          # Windows : .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Les données sont incluses dans `data/`, aucun téléchargement n'est nécessaire. Pour les rafraîchir :
`python scripts/download_data.py`. Tests : `python tests/test_app.py`.

La carte nécessite un accès internet dans le navigateur (Plotly charge un fond de carte depuis son CDN).

**Déploiement :** publier le dossier sur un dépôt GitHub, puis sur <https://share.streamlit.io> choisir le dépôt
et `app.py` comme point d'entrée.

---

## 7. Score composite : méthode et précautions

`Score = (w1·S_OMR + w2·S_tri + w3·S_amélioration) / (w1 + w2 + w3)`, poids par défaut 40/30/30.
Chaque sous-score est normalisé min-max sur 0-100 parmi les départements de la sélection (le niveau d'OMR et
l'évolution des OMR sont inversés pour que plus haut = mieux). Les valeurs d'amélioration manquantes sont
remplacées par la médiane. **Les poids sont un choix de l'auteure, pas une vérité objective** : les curseurs
permettent de vérifier la robustesse du classement.

## 8. Simulation : hypothèses

Clairement signalée comme **simulation**. Une part des OMR choisie par l'utilisateur est détournée vers la
collecte des biodéchets, et le tri des emballages et du verre augmente d'un pourcentage choisi, les tonnes
supplémentaires étant retirées de la poubelle résiduelle. Le total des OMA reste constant. Ce sont des scénarios,
pas des prévisions.
