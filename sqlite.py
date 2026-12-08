from classes_communes import Alerte, Equipement, Metrique, EtatEquipement, ImportanceAlerte
from pathlib import Path
from typing import Any
import sqlite3
import json

class DepotSQLite:
    def __init__(self, chemin_db: str = "./collecteur.db") -> None :
        self.chemin_db = chemin_db
        Path(self.chemin_db).parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection :
        connexion = sqlite3.connect(self.chemin_db, timeout=10.0)
        connexion.row_factory = sqlite3.Row
        connexion.execute("PRAGMA journal_mode=WAL;")   #Modification de la configuration SQLite
        connexion.execute("PRAGMA foreign_keys=ON;")
        return connexion

    def _init_db(self) -> None :    #Méthode de création de la base de donnée SQLite
        with self._connect() as connexion :
            connexion.execute("""
            CREATE TABLE IF NOT EXISTS equipements (
                id_equipement TEXT PRIMARY KEY,
                nom TEXT NOT NULL,
                adresse_ip TEXT NOT NULL,
                est_actif INTEGER NOT NULL,
                derniere_maj TEXT NOT NULL,
                metriques_json TEXT NOT NULL
                );
                """)    #Création du tableau equipement

            connexion.execute("""
            CREATE TABLE IF NOT EXISTS alertes (
                id_alerte TEXT PRIMARY KEY,
                equipement_id TEXT NOT NULL,
                severite TEXT NOT NUL,
                message TEXT NOT NULL,
                horodatage TEXT NOT NULL,
                acquittee INTEGER NOT NULL,
                acquittee_par TEXT,
                FOREIGN KEY (equipement_id) REFERENCES equipements(id_equipement)
            );
            """)    #Création de la table alertes

    @staticmethod #Méthode statique
    def to_colone_sqlite(equipement: Equipement) -> tuple[Any, ...] :
        return (
            equipement.id_equipement,
            equipement.nom,
            equipement.adresse_ip,
            equipement.type_equipement,
            int(equipement.est_actif),
            equipement.derniere_maj,
            json.dumps([metriques.to_dict() for metriques in equipement.metriques])
        )

    @staticmethod
    def to_alerte_sqlite(alerte: Alerte) -> tuple[Any, ...] :
        return(
            alerte.id_alerte,
            alerte.equipement_id,
            alerte.severite.value,
            alerte.message,
            alerte.horodatage,
            int(alerte.acquittee),
            alerte.acquittee_par,
        )
