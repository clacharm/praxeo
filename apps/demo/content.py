"""Contenu de la base de démonstration : équipe, SAÉ et travail de trois étudiants factices.

Tout est inventé : NIP ``99…``, courriels ``example.org``, noms tirés au hasard.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime

from apps.authz.roles import Role

from . import images

DEPARTMENT = ("GEII", "Génie électrique et informatique industrielle")
YEAR = "2026-2027"
SEMESTER = 1

FRANCK, EDOUARD, MARCELLE = "99000101", "99000102", "99000103"


@dataclass(frozen=True)
class Staff:
    username: str
    first_name: str
    last_name: str
    role: str
    # Périmètre : ("department", ""), ("situation", clé de SAÉ), ("competence", numéro), ("group", nom).
    scope: tuple[str, str]


STAFF = [
    Staff("demo.direction", "Isabelle", "Fournier", Role.DIRECTOR, ("department", "")),
    Staff("demo.sae101", "Julien", "Fabre", Role.SITUATION_LEAD, ("situation", "sae101")),
    Staff("demo.sae102", "Nadia", "Benali", Role.SITUATION_LEAD, ("situation", "sae102")),
    Staff("demo.verifier", "Thomas", "Roux", Role.COMPETENCE_LEAD, ("competence", "2")),
    Staff("demo.referent", "Hélène", "Mercier", Role.PAE_REFERENT, ("group", "TD1")),
]
DIRECTOR = "demo.direction"


@dataclass(frozen=True)
class Sae:
    key: str
    title: str
    description: str
    starts_on: date
    ends_on: date
    outcomes: tuple[str, ...]


SAES = [
    Sae(
        "sae101",
        "SAÉ 1.01 — Concevoir une alimentation 5 V pour carte de TP",
        "Par binôme : analyse fonctionnelle, choix des composants, prototype sur plaque d'essai "
        "et dossier de fabrication.",
        date(2026, 9, 14),
        date(2026, 11, 6),
        ("AC11.01", "AC11.02", "AC11.03"),
    ),
    Sae(
        "sae102",
        "SAÉ 1.02 — Mesurer et vérifier un montage électronique",
        "Appliquer une procédure de tests et mesures sur l'alimentation de la SAÉ 1.01 "
        "et rédiger le procès-verbal d'essais.",
        date(2026, 11, 9),
        date(2026, 12, 18),
        ("AC12.01", "AC12.02"),
    ),
]

PERSONAL = {
    "student": FRANCK,
    "title": "Club robotique de l'IUT",
    "description": "Préparation de la Coupe de France de robotique : je m'occupe de la carte de puissance des moteurs.",
    "starts_on": "2026-10-01",
}


@dataclass(frozen=True)
class Attachment:
    name: str
    content: Callable[[], bytes]
    caption: str


@dataclass(frozen=True)
class TraceData:
    key: str
    student: str
    situation: str  # clé de SAÉ, ou "perso"
    when: datetime
    title: str
    body: str
    url: str = ""
    files: tuple[Attachment, ...] = ()
    context: dict[str, str] | None = None


def _analysis_pdf() -> bytes:
    return images.pdf(
        [
            "Analyse fonctionnelle — alimentation 5 V",
            "SAÉ 1.01 · binôme B4 · jalon 1",
            "",
            "Fonction principale : fournir 5 V continus (500 mA max.)",
            "à la carte de TP à partir du secteur 230 V.",
            "Contraintes : ondulation < 50 mV, protection court-circuit,",
            "encombrement 80 x 60 mm.",
        ]
    )


TRACES = [
    TraceData(
        "proto",
        FRANCK,
        "sae101",
        datetime(2026, 10, 9, 11, 30),
        "Prototype de l'alimentation sur plaque d'essai",
        "Premier montage complet : régulateur LM7805, condensateurs de filtrage et LED témoin.",
        files=(Attachment("IMG_2041.jpg", lambda: images.jpeg(images.breadboard), "Vue de dessus du prototype"),),
        context={
            "who": "En binôme avec Inès. J'ai fait le câblage et le choix des condensateurs ; "
            "Inès a fait le calcul du dissipateur.",
            "when": "Séance de TP du 9 octobre, 3 h.",
            "what": "Réaliser le prototype de l'alimentation 5 V / 500 mA à partir du schéma validé la semaine précédente.",
            "where": "Salle de TP électronique, SAÉ 1.01.",
        },
    ),
    TraceData(
        "analyse",
        FRANCK,
        "sae101",
        datetime(2026, 9, 25, 16, 0),
        "Analyse fonctionnelle de l'alimentation",
        "Diagramme bête à cornes et schéma fonctionnel de niveau 1, rendus au jalon 1.",
        files=(Attachment("analyse-fonctionnelle.pdf", _analysis_pdf, "Version rendue au jalon 1"),),
        context={
            "who": "En binôme ; j'ai rédigé le cahier des charges fonctionnel, Inès a dessiné le schéma.",
            "when": "Semaine du 21 septembre, rendu le 25.",
            "what": "Analyse fonctionnelle demandée au jalon 1 : besoin, fonctions, contraintes.",
            "where": "SAÉ 1.01, travail en autonomie et en TD.",
        },
    ),
    TraceData(
        "journal",
        FRANCK,
        "sae101",
        datetime(2026, 10, 16, 17, 45),
        "Journal : la LED ne s'allumait pas",
        "La LED témoin restait éteinte. J'ai vérifié le sens de la LED, puis mesuré : la résistance de 10 kΩ "
        "était trop forte. Avec 330 Ω, elle s'allume. À retenir : toujours recalculer la résistance de limitation.",
        context={"who": "Seul.", "when": "16 octobre, fin de séance.", "what": "", "where": ""},
    ),
    TraceData(
        "mesure",
        FRANCK,
        "sae102",
        datetime(2026, 11, 20, 10, 15),
        "Mesure de l'ondulation en charge",
        "Ondulation mesurée à 38 mV crête à crête pour 450 mA : conforme au cahier des charges (< 50 mV).",
        files=(
            Attachment(
                "oscillo-ondulation.jpg",
                lambda: images.jpeg(images.oscilloscope),
                "Voie 1 : sortie 5 V (couplage AC), voie 2 : courant de charge",
            ),
        ),
        context={
            "who": "Seul pour la mesure ; procédure commune au groupe TD1.",
            "when": "20 novembre, TP de mesures.",
            "what": "Appliquer la procédure d'essai n° 3 (ondulation en charge) et relever les valeurs dans le PV.",
            "where": "SAÉ 1.02, banc de mesure n° 6.",
        },
    ),
    TraceData(
        "datasheet",
        FRANCK,
        "sae102",
        datetime(2026, 11, 13, 14, 0),
        "Documentation du régulateur LM7805",
        "Fiche technique utilisée pour vérifier la tension de décrochage et la dissipation.",
        url="https://www.ti.com/lit/ds/symlink/lm7800.pdf",
    ),
    TraceData(
        "robot",
        FRANCK,
        "perso",
        datetime(2026, 11, 28, 15, 0),
        "Carte de puissance des moteurs du robot",
        "Choix d'un pont en H pour les deux moteurs de propulsion. Premier essai : un moteur tourne dans le "
        "mauvais sens, inversion des fils.",
        context={
            "who": "Équipe de 5 au club ; je suis responsable de la carte de puissance.",
            "when": "Samedi 28 novembre, après-midi au club.",
            "what": "Câbler et tester la carte de puissance avant la présélection de janvier.",
            "where": "Local du club robotique, IUT.",
        },
    ),
    TraceData(
        "soudure",
        EDOUARD,
        "sae101",
        datetime(2026, 10, 23, 10, 0),
        "Soudure de la carte d'alimentation",
        "Passage du prototype à la carte : 14 soudures, deux reprises sur le connecteur d'entrée.",
        files=(Attachment("carte-soudee.jpg", lambda: images.jpeg(images.solder), "Face soudures, avant nettoyage"),),
        context={
            "who": "Seul, avec l'aide du technicien pour la première soudure.",
            "when": "23 octobre, TP de fabrication.",
            "what": "Souder la carte d'alimentation à partir du typon fourni.",
            "where": "Atelier de câblage, SAÉ 1.01.",
        },
    ),
    TraceData(
        "regulateur",
        EDOUARD,
        "sae101",
        datetime(2026, 10, 2, 9, 0),
        "Choix du régulateur",
        "J'ai hésité entre un LM7805 et un convertisseur à découpage ; le binôme a choisi le LM7805.",
        context={"who": "En binôme avec Lucie.", "when": "2 octobre.", "what": "", "where": ""},
    ),
    TraceData(
        "notes",
        MARCELLE,
        "sae102",
        datetime(2026, 11, 20, 11, 0),
        "Notes de TP : relevés de tension",
        "Relevés à vide et en charge, à recopier dans le PV.",
    ),
]


@dataclass(frozen=True)
class ProofData:
    student: str
    competence: str  # nom court
    trace: str  # clé de trace
    outcomes: tuple[str, ...]
    components: tuple[str, ...] = ()
    analysis: dict[str, str] = field(default_factory=dict)


PROOFS = [
    ProofData(
        FRANCK,
        "Concevoir",
        "proto",
        ("AC11.02",),
        ("CE1.01",),
        {
            "why": "Le prototype fournit 5,02 V à vide et 4,97 V à 450 mA : l'écart reste sous les 2 % du "
            "cahier des charges.",
            "how": "J'ai comparé un régulateur linéaire et un convertisseur à découpage ; j'ai gardé le LM7805, "
            "plus simple à câbler pour 500 mA, et ajouté un dissipateur après le calcul d'Inès.",
            "mine": "J'ai câblé seul la plaque et choisi les condensateurs : je saurais refaire le "
            "dimensionnement du filtrage.",
        },
    ),
    ProofData(
        FRANCK,
        "Concevoir",
        "analyse",
        ("AC11.01",),
        analysis={
            "why": "Les fonctions et les contraintes sont toutes chiffrées (tension, courant, ondulation, encombrement).",
            "how": "",
            "mine": "",
        },
    ),
    ProofData(
        FRANCK,
        "Vérifier",
        "mesure",
        ("AC12.01", "AC12.02"),
        analysis={
            "why": "J'ai suivi la procédure d'essai n° 3 et relevé 38 mV crête à crête, sous le seuil de 50 mV.",
            "how": "Couplage AC sur la voie 1 et sonde de courant sur la voie 2, pour mesurer l'ondulation à "
            "charge connue.",
            "mine": "J'ai réglé seul l'oscilloscope et rempli le PV ; j'ai repéré une erreur de calibre lors du "
            "premier relevé.",
        },
    ),
    ProofData(
        EDOUARD,
        "Concevoir",
        "soudure",
        ("AC11.02",),
        analysis={"why": "La carte fonctionne du premier coup après les deux reprises.", "how": "", "mine": ""},
    ),
]

# (étudiant, code d'AC, valeur, SAÉ ou None pour un positionnement global)
POSITIONINGS = [
    (FRANCK, "AC12.01", "acquired", "sae102"),
    (FRANCK, "AC12.02", "acquired", "sae102"),
    (FRANCK, "AC11.01", "in_progress", None),
]


@dataclass(frozen=True)
class AssessmentData:
    student: str
    sae: str
    assessor: str
    publish: bool
    comment: str
    outcomes: tuple[tuple[str, str, str], ...]  # (AC, niveau, commentaire)
    criteria: tuple[tuple[str, str, str], ...] = ()  # (critère, niveau, commentaire)
    axes: tuple[tuple[str, tuple[str, ...]], ...] = ()  # (texte, AC)
    confirm_regression: bool = False


ASSESSMENTS = [
    AssessmentData(
        FRANCK,
        "sae102",
        "demo.sae102",
        True,
        "Bon travail de mesure ; le PV doit mieux conclure.",
        (
            ("AC12.01", "acquired", "Procédure suivie pas à pas, relevés complets."),
            ("AC12.02", "in_progress", "PV rempli, mais les conclusions restent trop brèves."),
        ),
        (
            ("approach", "acquired", ""),
            ("critical_review", "in_progress", "Repère l'erreur de calibre, sans en tirer de règle."),
        ),
        (
            ("Indiquer le calibre et la sonde utilisés pour chaque relevé.", ("AC12.01", "AC12.02")),
            ("Conclure chaque essai par « conforme » ou « non conforme », avec l'écart chiffré.", ("AC12.02",)),
        ),
    ),
    AssessmentData(
        EDOUARD,
        "sae101",
        "demo.sae101",
        False,
        "",
        (
            ("AC11.01", "in_progress", "Besoin compris, contraintes pas encore chiffrées."),
            ("AC11.02", "acquired", "Carte fonctionnelle."),
        ),
    ),
    # Marcelle : AC12.01 validé, puis redescendu : la régression attend le responsable de « Vérifier ».
    AssessmentData(
        MARCELLE,
        "sae102",
        "demo.sae102",
        True,
        "Premier passage au banc.",
        (("AC12.01", "acquired", "Procédure appliquée sans erreur."),),
        axes=(("Préparer le PV avant la séance.", ("AC12.01",)),),
    ),
    AssessmentData(
        MARCELLE,
        "sae102",
        "demo.sae102",
        True,
        "Second passage au banc.",
        (("AC12.01", "in_progress", "Mesures refaites sans suivre la procédure : relevés incohérents."),),
        axes=(
            ("Relire la procédure avant chaque mesure.", ("AC12.01",)),
            ("Vérifier la cohérence des relevés avant de quitter le banc.", ("AC12.01",)),
        ),
        confirm_regression=True,
    ),
]
