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

    def from_dict(cls, data: dict) -> Equipement :
        pass

@dataclass
class Metrique:
    nom: str
    valeur: float
    unite: str = ""
    seuil_warning: float | None = None
    seuil_critical: float | None = None
    horodatage: str = field(default_factory=date_actuelle)

    def is_warning(self) -> bool :
        pass

    def is_error(self) -> bool :
        pass

    def formater(self) -> str :
        pass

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
        pass

    def to_dict(self) -> dict :
        pass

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