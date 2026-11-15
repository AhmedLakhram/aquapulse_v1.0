# Limites administratives de la Tunisie — source et licence

Fichier : `tunisia_adm.json` (24 gouvernorats + 264 délégations), produit par `backend/scripts/build_boundaries.py`.

| | |
|---|---|
| Fournisseur | [geoBoundaries](https://www.geoboundaries.org) (William & Mary geoLab), jeu **gbOpen** |
| Identifiants | ADM1 `TUN-ADM1-13205935`, ADM2 `TUN-ADM2-11933810` |
| Source d'origine | OpenStreetMap, Wambacher |
| Licence | **Open Data Commons Open Database License 1.0 (ODbL)** — <https://opendatacommons.org/licenses/odbl/1-0/> |
| Attribution à afficher | « © les contributeurs d'OpenStreetMap (ODbL) — limites via geoBoundaries » |
| État représenté | 2017 (mise à jour de la source : 19/01/2023, publication geoBoundaries : 12/12/2023) |
| Géométries | versions « simplifiées » de geoBoundaries |

## Traitements appliqués (aucune donnée inventée)
- « El Kef » renommé « Le Kef » (orthographe utilisée par l'application) ; les autres gouvernorats sont identiques.
- Noms des délégations **gardés tels que fournis** (en arabe pour la plupart, quelques coquilles de la source comprises).
- La source ne dit pas à quel gouvernorat appartient chaque délégation : le script la rattache au gouvernorat
  qui contient le plus de ses sommets. Résultat : Tunis 21, Sfax 16, Nabeul 16, Sousse 16, Bizerte 14, Monastir 13,
  Kasserine 13, Ben Arous 12, Sidi Bouzid 12, Gafsa 11, Kairouan 11, Le Kef 11, Mahdia 11, Siliana 11, Gabès 10,
  Béja 9, Jendouba 9, Médenine 9, Manouba 8, Ariana 7, Tataouine 7, Kébili 6, Zaghouan 6, Tozeur 5 (264 au total).
- Coordonnées arrondies à 5 décimales (≈ 1 m).

## Obligations ODbL
- Afficher l'attribution partout où ces limites sont montrées (page « À propos » ; carte à venir en phase 4).
- La base dérivée (ce fichier) reste sous ODbL : si elle est diffusée publiquement, la diffuser sous la même licence.

## Limites
- Ce n'est pas un découpage officiel de l'INS ou du ministère de l'Intérieur : à remplacer par la source officielle si
  l'administration la fournit. Les géométries simplifiées peuvent être imprécises de quelques centaines de mètres en
  limite de zone ; hors de tout polygone (bord de mer), l'application retombe sur le gouvernorat le plus proche et le dit.

## Régénérer
```powershell
# télécharger dans un dossier vide : meta_ADM1.json / meta_ADM2.json (API https://www.geoboundaries.org/api/current/gbOpen/TUN/ADM1/ …)
# et les fichiers simplifiedGeometryGeoJSON indiqués dans ces réponses, renommés TUN_ADM1_simplified.geojson / TUN_ADM2_simplified.geojson
cd backend
python scripts/build_boundaries.py <dossier>
```
