from classes_communes import Alerte, Equipement, Metrique, EtatEquipement, ImportanceAlerte
from pydantic import BaseModel, Field
from fastapi import FastAPI, HTTPException

app = FastAPI()

class GestionDonnee(BaseModel): #Classe de gestion des données 
    equipements_par_type: list
    alertes: list[Alerte]

    def enregistrer_equipements(type_equipement: str, items: list[dict]) -> None :
        pass

    def lister_equipements(type_equipement: str) -> list[dict] :
        pass

    def obtenir_equipement(type_equipement: str, equipement_id: str) -> dict | None :
        pass

    def ajouter_alerte(alerte: Alerte) -> None :
        pass

class Runtime(BaseModel):   #Classe de traitement des données
    depot: GestionDonnee

    def traiter_collecte(type_equipement: str, payloads: list[dict]) -> dict :
        pass

    def calculer_vue_globale() -> dict :
        pass

    def lister_alertes(non_acquittees_uniquement: bool = False) -> list[dict] : 
        pass

class Affichage(BaseModel): #Classe d'affichage
    run: Runtime

    def get_overview() -> dict :
        pass

    def get_liste(categorie: str) -> list[dict] :
        pass

    def get_detail() -> dict :
        pass

    def rendre_tableau_de_bord() -> str :
        pass
