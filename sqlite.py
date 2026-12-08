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

    def save_equipement(self, equipement: Equipement) -> list[Alerte] :
        alertes_gen: list[Alerte] = []

        for metrique in equipement.metriques :
            if metrique.is_error() :
                alertes_gen.append(Alerte(id_alerte=f"{equipement.id_equipement}:{metrique.nom}:warning:{metrique.horodatage}",
                equipement_id=equipement. id_equipement,
                severite=ImportanceAlerte.CRITICAL,
                message=f"Avertissement critique sur {equipement.nom} ({metrique.formater_sortie()})",
                horodatage=metrique.horodatage,                         
                ))

            elif metrique.is_warning():
                alertes_gen.append(Alerte(id_alerte=f"{equipement.id_equipement}:{metrique.nom}:warning:{metrique.horodatage}",
                equipement_id=equipement. id_equipement,
                severite=ImportanceAlerte.WARNING,
                message=f"Avertissement sur {equipement.nom} ({metrique.formater_sortie()})",
                horodatage=metrique.horodatage,                         
                ))

            with self._connect() as connexion :
                connexion.execute("""
                INSERT INTO equipements (
                    id_equipement, nom, adresse_ip, type_equipement, est_actif, derniere_maj, metriques_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (id_equipement) DO UPDATE SET
                    nom = excluded.nom,
                    adresse_ip = excluded.adress_ip
                    type_equipement = excluded.type_equipement,
                    est_actif = excluded.est_actif,
                    derniere_maj = excluded.derniere_maj,
                    metriques_json = excluded.metriques_json;
                """,
                self.to_colone_sqlite(equipement),
                )

                for alerte in alertes_gen :
                    connexion.execute("""
                    INSERT OR IGNORE INTO alertes (
                        id_alerte, equipement_id, severite, message, horodatage, acquittee, acquittee_par    
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    self.to_alerte_sqlite(alerte)
                    )

            return alertes_gen

    def list_equipements(self, type_equipement: str | None = None) -> list[Equipement] :
        requete = "SELECT metriques_json FROM equipements"
        parametres: list[Any] = []
        if type_equipement:
            requete += " WHERE type_equipement = ?"
            parametres.append(type_equipement)
        requete += " ORDER BY nom ASC;"

        with self._connect() as connexion :
            colonnes = connexion.execute(requete, parametres).fetchall()

        return [Equipement.model_validate_json(colonne["metriques_json"]) for colonne in colonnes]

    def list_alertes(self, non_acquittee_uniquement: bool = False) -> list[Alerte] :
        requete = "SELECT * FROM alertes"
        if non_acquittee_uniquement:
            requete += " WHERE acquittee = 0"
        requete += " ORDER BY horodatage DESC;"

        with self._connect() as connexion :
            colonnes = connexion.execute(requete).fetchall()

        return [
            Alerte(
                id_alerte=colonne["id_alerte"],
                equipement_id=colonne["equipement_id"],
                severite=ImportanceAlerte(colonne["severite"]),
                message=colonne["message"],
                horodatage=colonne["horodatage"],
                acquittee=bool(colonne["acquittee"]),
                acquittee_par=colonne["acquittee_par"],
            )
            for colonne in colonnes]
    def acquitter_alerte(self, id_alerte: str, utilisateur: str) -> bool :
        with self._connect() as connexion :
            nb_alertes = connexion.execute("""
            UPDATE alertes
            SET acquittee = 1, acquittee_par = ?
            WHERE id_alerte = ?;
            """,
            (utilisateur, id_alerte),
            )
        return nb_alertes.rowcount > 0