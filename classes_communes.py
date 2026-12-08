from pydantic import BaseModel, Field
from datetime import datetime, timezone
from enum import Enum
from typing import Any
import urllib.error
import urllib.request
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
        

class Metrique(BaseModel):
    nom: str
    valeur: float
    unite: str = ""
    seuil_warning: float | None = None
    seuil_critical: float | None = None
    horodatage: str = Field(default_factory=date_actuelle)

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

class Equipement(BaseModel):
    id_equipement: str
    nom: str
    adresse_ip: str
    type_equipement: str = "generique"
    est_actif: bool = True
    derniere_maj: str = Field(default_factory=date_actuelle)
    metriques: list[Metrique] = Field(default_factory=list)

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
            "derniere_maj": self.derniere_maj,
            "metriques": [metrique.to_dict() for metrique in self.metriques]
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Equipement:
        metriques = [Metrique.from_dict(metrique) for metrique in data.get("metriques", [])]
        return cls(
            id_equipement = data["id_equipement"],
            nom = data["nom"],
            adresse_ip = data["adresse_ip"],
            type_equipement = data.get("type_equipement", "generique"),
            est_actif = bool(data.get("est_actif", True)),
            derniere_maj = data.get("derniere_maj", date_actuelle()),
            metriques = metriques,
        )
    
class Alerte(BaseModel):
    id_alerte: str
    equipement_id: str
    severite: ImportanceAlerte
    message: str
    horodatage: str = Field(default_factory=date_actuelle)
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
            equipement_id = data["equipement_id"],
            severite = severite,
            message = data["message"],
            horodatage = data.get("horodatage", date_actuelle()),
            acquittee = bool(data.get("acquittee", False)),
            acquittee_par = data.get("acquittee_par"),
        )
    

class CollecteClient(BaseModel):
    base_url: str
    token: str | None = None
    timeout: float = 5.0
    max_retries: int = 3
    backoff_sec: float = 1.0

    def definir_token(self, token: str) -> None :
        self.token = token

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def envoyer_payload(self, endpoint: str, payload: dict) -> bool :
        url = f"{self.base_url.rstrip('/')}/{endpoint.lstrip('/')}"
        donnee = json.dumps(payload).encode("utf-8")

        for essai in range(1, self.max_retries + 1) :
            requete = urllib.request.Request(url=url, data = donnee, headers=self._headers(),method="POST")

            try:
                with urllib.request.urlopen(requete, timeout=self.timeout) as reponse :
                    return 200 <= reponse.status < 300
            except (urllib.error.URLError, TimeoutError) :
                if essai < self.max_retries :
                    time.sleep(self.backoff_sec * essai)
        return False

    def verifier_connexion(self) -> bool :
        url = f"{self.base_url.rstrip('/')}/health"
        requete = urllib.request.Request(url=url, headers=self._headers(), method="GET")
        try :
            with urllib.request.urlopen(requete, timeout=self.timeout) as reponse :
                return 200 <= reponse.status < 300
        except (urllib.error.URLError, TimeoutError) :
            return False