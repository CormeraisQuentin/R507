from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any
import json
import time

def date_actuelle() -> str:
    return datetime.now(timezone.utc).isoformat()

class EtatEquipement(str, Enum):
    OK = "ok"
    WARNING = "warning"
    CRITICAL = "critical"
    OFFLINE = "offline"

class ImportanceAlerte(str, Enum):
    INFO = "info"
    WARNING ="warning"
    CRITICAL = "critical"

@dataclass
class Equipement:
    id_equipement: str
    nom: str
    adresse_ip: str
    type_equipement: str = "generique"
    est_actif: bool = True
    derniere_maj: str = field(default_factory=date_actuelle)
    metriques: list[Metrique] = field(default_factory=list)

    def est_joingnable(self) -> bool :
        return self.est_actif and bool(self.adresse_ip)

    def etat(self) -> EtatEquipement :
        if not self.est_joingnable():
            return EtatEquipement.OFFLINE

        if any(metrique.is_error() for metrique in self.metriques):
            return EtatEquipement.CRITICAL
        if any(metrique.is_warning() for metrique in self.metriques):
            return EtatEquipement.WARNING
        
        return EtatEquipement.OK

    def to_dict(self) -> dict :
        return {
            "id_equipement": self.id_equipement,
            "nom": self.nom,
            "adresse_ip": self.adresse_ip,
            "type_equipement": self.type_equipement,
            "est_actif": self.est_actif,
            "dernier_maj": self.derniere_maj,
            "metriques": [metrique.to_dict() for metrique in self.metriques]
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Equipement:
        metriques = [Metrique.from_dict(metrique) for metrique in data.get("metrique", [])]
        return cls(
            id_equipement = data["id_equipement"],
            nom = data["nom"],
            adresse_ip = data["adresse_ip"],
            type_equipement = data.get("type_equipement", "generique"),
            est_actif = bool(data.get("est_actif", True)),
            derniere_maj = data.get("derniere_maj", date_actuelle()),
            metriques = metriques,
        )
        

@dataclass
class Metrique:
    nom: str
    valeur: float
    unite: str = ""
    seuil_warning: float | None = None
    seuil_critical: float | None = None
    horodatage: str = field(default_factory=date_actuelle)

    def is_warning(self) -> bool :
        if self.seuil_warning is None :
            return False
        if self.seuil_critical is not None and self.is_error():
            return False

        return self.valeur >= self.seuil_warning

    def is_error(self) -> bool :
        if self.seuil_critical is None:
            return False
        return self.valeur >= self.seuil_critical

    def formater_sortie(self) -> str :
        unite_sortie = ""
        if self.unite :
            unite_sortie = f"{self.unite}"
        return f"{self.nom}: {self.valeur}{unite_sortie}"

    def to_dict(self) -> dict :
        return {
            "nom": self.nom,
            "valeur": self.valeur,
            "unite": self.unite,
            "seuil_warning": self.seuil_warning,
            "seuil_critical": self.seuil_critical,
            "horodatage": self.horodatage
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Metrique:
        return cls(
            nom = data["nom"],
            valeur = float(data["valeur"]),
            unite = data.get("unite", ""),
            seuil_warning = data.get("seuil_warning"),
            seuil_critical = data.get("seuil_critical"),
            horodatage = data.get("horodatage", date_actuelle()),
        )
    
@dataclass
class Alerte:
    id_alerte: str
    equipement_id: str
    severite: ImportanceAlerte
    message: str
    horodatage: str = field(default_factory=date_actuelle)
    acquittee: bool = False
    acquittee_par: str | None = None

    def acquitter(self, utilisateur: str) -> None : 
        self.acquittee = True
        self.acquittee_par = utilisateur

    def to_dict(self) -> dict :
        return {
            "id_alerte": self.id_alerte,
            "equipement_id": self.equipement_id,
            "severite": self.severite,
            "message": self.message,
            "horodatage": self.horodatage,
            "acquittee": self.acquittee,
            "acquittee_par": self.acquittee_par
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Alerte:
        severite_recup = data.get("severite", ImportanceAlerte.WARNING.value)
        severite = (
            severite_recup if isinstance(severite_recup, ImportanceAlerte) else ImportanceAlerte(severite_recup)
        )
        return cls(
            id_alerte = data["id_alerte"],
            equipement_is = data["equipement_id"],
            severite = severite,
            message = data["message"],
            horodatage = data.get("horodatage", date_actuelle()),
            acquittee = bool(data.get("acquittee", False)),
            acquittee_par = data.get("acquittee_par"),
        )
    
@dataclass
class CollecteClient:
    base_url: str
    token: str
    timeout: float

    def definir_token(self, token: str) -> None :
        pass

    def envoyer_payload(self, endpoint: str, payload: dict) -> bool :
        pass

    def verifier_connexion(self) -> bool :
        pass