from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
from typing import Any

import pytest

from classes_communes import (
    Alerte,
    CollecteClient,
    Equipement,
    EtatEquipement,
    ImportanceAlerte,
    Metrique,
)


@pytest.mark.parametrize(
    "valeur,seuil_warn,seuil_crit,attendu_warn,attendu_err",
    [
        (40.0, 75.0, 90.0, False, False),   # Normal
        (75.0, 75.0, 90.0, True, False),    # Seuil warning atteint
        (85.0, 75.0, 90.0, True, False),    # Entre warning et critical
        (90.0, 75.0, 90.0, False, True),    # Seuil critical atteint (warning désactivé)
        (98.0, 75.0, 90.0, False, True),    # Au-dessus du critical
        (99.0, None, None, False, False),   # Aucun seuil défini
    ],
)
def test_metrique_seuils(
    valeur: float,
    seuil_warn: float | None,
    seuil_crit: float | None,
    attendu_warn: bool,
    attendu_err: bool,
) -> None:
    m = Metrique(
        nom="cpu_pct",
        valeur=valeur,
        unite="%",
        seuil_warning=seuil_warn,
        seuil_critical=seuil_crit,
    )
    assert m.is_warning() is attendu_warn
    assert m.is_error() is attendu_err


def test_metrique_formatage_et_dictionnaire() -> None:
    m = Metrique(nom="cpu_pct", valeur=82.5, unite="%", seuil_warning=75.0, seuil_critical=90.0)
    assert m.formater_sortie() == "cpu_pct: 82.5%"

    m_sans_unite = Metrique(nom="charge", valeur=1.4)
    assert m_sans_unite.formater_sortie() == "charge: 1.4"

    reconstruite = Metrique.from_dict(m.to_dict())
    assert reconstruite == m


def test_equipement_priorite_etats() -> None:
    m_ok = Metrique(nom="cpu_pct", valeur=30.0, seuil_warning=75.0, seuil_critical=90.0)
    m_warn = Metrique(nom="ram_pct", valeur=80.0, seuil_warning=75.0, seuil_critical=95.0)
    m_crit = Metrique(nom="cpu_pct", valeur=95.0, seuil_warning=75.0, seuil_critical=90.0)

    eq_warn = Equipement(
        id_equipement="sw-1", nom="Switch-1", adresse_ip="10.0.1.1", metriques=[m_ok, m_warn]
    )
    assert eq_warn.etat() == EtatEquipement.WARNING

    eq_crit = Equipement(
        id_equipement="rt-1", nom="Routeur-1", adresse_ip="10.0.1.254", metriques=[m_warn, m_crit]
    )
    assert eq_crit.etat() == EtatEquipement.CRITICAL

    eq_offline = Equipement(
        id_equipement="pc-1", nom="PC-1", adresse_ip="10.0.1.50", est_actif=False, metriques=[m_crit]
    )
    assert eq_offline.est_joingnable() is False
    assert eq_offline.etat() == EtatEquipement.OFFLINE


def test_equipement_serialization_aller_retour() -> None:
    m = Metrique(nom="latence_ms", valeur=12.5, unite="ms", seuil_warning=50.0, seuil_critical=100.0)
    eq = Equipement(
        id_equipement="rt-2",
        nom="Routeur-2",
        adresse_ip="10.0.2.1",
        type_equipement="routeur",
        metriques=[m],
    )
    reconstruit = Equipement.from_dict(eq.to_dict())
    assert reconstruit.id_equipement == eq.id_equipement
    assert reconstruit.etat() == eq.etat()
    assert len(reconstruit.metriques) == 1
    assert reconstruit.metriques[0].nom == "latence_ms"


def test_alerte_acquittement_et_dictionnaire() -> None:
    alerte = Alerte(
        id_alerte="alt-100",
        equipement_id="rt-1",
        severite=ImportanceAlerte.CRITICAL,
        message="CPU critique",
    )
    assert alerte.acquittee is False
    assert alerte.acquittee_par is None

    alerte.acquitter("operateur1")
    assert alerte.acquittee is True
    assert alerte.acquittee_par == "operateur1"

    reconstruite = Alerte.from_dict(alerte.to_dict())
    assert reconstruite.acquittee is True
    assert reconstruite.acquittee_par == "operateur1"
    assert reconstruite.severite == ImportanceAlerte.CRITICAL



@pytest.fixture
def serveur_collecte():
    recus: list[dict[str, Any]] = []
    en_tetes: list[dict[str, str]] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path == "/health":
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"status":"ok"}')
            else:
                self.send_response(404)
                self.end_headers()

        def do_POST(self) -> None:
            taille = int(self.headers.get("Content-Length", 0))
            corps = self.rfile.read(taille).decode("utf-8")
            recus.append(json.loads(corps))
            en_tetes.append(dict(self.headers))
            self.send_response(201)
            self.end_headers()
            self.wfile.write(b'{"status":"created"}')

        def log_message(self, format: str, *args: Any) -> None:
            return

    serveur = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = serveur.server_address[1]
    thread = threading.Thread(target=serveur.serve_forever, daemon=True)
    thread.start()

    try:
        yield f"http://127.0.0.1:{port}", recus, en_tetes
    finally:
        serveur.shutdown()
        serveur.server_close()


def test_collecte_client_health_et_envoi(serveur_collecte) -> None:
    base_url, recus, en_tetes = serveur_collecte
    client = CollecteClient(base_url=base_url, timeout=2.0)

    assert client.verifier_connexion() is True

    client.definir_token("mon-jwt-test")
    payload = {"id_equipement": "rt-1", "etat": "ok"}
    ok = client.envoyer_payload("/api/v1/collect/routers", payload)

    assert ok is True
    assert recus == [payload]
    assert en_tetes[0].get("Authorization") == "Bearer mon-jwt-test"


def test_collecte_client_echec_connexion() -> None:
    client = CollecteClient(
        base_url="http://127.0.0.1:59999",
        timeout=0.2,
        max_retries=2,
        backoff_sec=0.05,
    )
    assert client.verifier_connexion() is False
    assert client.envoyer_payload("/api/v1/collect/routers", {"test": 1}) is False