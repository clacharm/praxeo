"""Export d'un PAÉ tel qu'il est : document autonome en HTML ou en Markdown.

Le contenu (AC, preuves, analyses, évaluations publiées) est rassemblé une fois dans un
dictionnaire, puis mis en forme par un gabarit. Les futures trames (J4) réutiliseront ce document.
"""

from __future__ import annotations

import datetime
import re
from typing import Any

from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.text import slugify

from apps.traces.models import Trace, TraceFile
from apps.traces.services.storage import protected_storage

from .models import Level, Portfolio, Positioning, Proof
from .pdf import Asset, html_to_pdf
from .proofs import STRENGTH_LABELS, proof_strength
from .services import open_outcomes, outcome_progress, student_level

PROVE_LABELS = {
    "why": "Pourquoi ce que j'ai fait est-il de qualité ?",
    "how": "Comment m'y suis-je pris ?",
    "mine": "Qu'est-ce qui montre que c'est moi qui sais le faire ?",
}
CONTEXT_LABELS = {"who": "Qui ?", "when": "Quand ?", "what": "Quoi ?", "where": "Où ?"}

FORMATS = {
    "html": ("pae/export.html", "text/html; charset=utf-8", "html"),
    "markdown": ("pae/export.md", "text/markdown; charset=utf-8", "md"),
    "pdf": ("pae/export.html", "application/pdf", "pdf"),
}


def _day(value: datetime.datetime | None) -> str:
    return timezone.localtime(value).strftime("%d/%m/%Y") if value else ""


def _assessed(entry: dict[str, Any] | None) -> dict[str, Any] | None:
    if entry is None:
        return None
    return {"label": Level(entry["level"]).label, "date": _day(entry["date"]), "situation": entry["situation"]}


def portfolio_document(portfolio: Portfolio) -> dict[str, Any]:
    """Tout ce que montre la page du PAÉ, prêt à mettre en forme."""
    student = portfolio.student
    level = student_level(student)
    outcomes = list(open_outcomes(portfolio, level))
    progress = outcome_progress(student.pk, [o.pk for o in outcomes])
    proofs = list(
        Proof.objects.filter(portfolio=portfolio)
        .prefetch_related("outcomes", "components", "links__trace__situation", "links__trace__files__stored_file")
        .order_by("order", "created_at")
    )
    proofs = [p for p in proofs if p.alive_traces()]
    proven: dict[Any, list[str]] = {}
    validated: dict[Any, int] = {}
    for proof in proofs:
        for outcome in proof.outcomes.all():
            proven.setdefault(outcome.pk, []).append(proof.title)
            if proof.state == Proof.State.VALIDATED:
                validated[outcome.pk] = validated.get(outcome.pk, 0) + 1

    def outcome_entry(outcome: Any) -> dict[str, Any]:
        state = progress[outcome.pk]
        positioning = state["positioning"]
        return {
            "code": outcome.code,
            "text": outcome.text,
            "level": outcome.level.number,
            "current": _assessed(state["current"]),
            "validations": [_assessed(v) for v in state["validations"]],
            "positioning": Positioning.Value(positioning["value"]).label if positioning else None,
            "axes": state["axes"],
            "proofs": proven.get(outcome.pk, []),
            "validated": validated.get(outcome.pk, 0),
            "strength": STRENGTH_LABELS[proof_strength(validated.get(outcome.pk, 0))],
        }

    def trace_entry(trace: Trace) -> dict[str, Any]:
        files = list(trace.files.all())
        return {
            "title": trace.title,
            "situation": trace.situation.title,
            "date": _day(trace.captured_at),
            "context": [(label, (trace.context or {}).get(key, "").strip()) for key, label in CONTEXT_LABELS.items()],
            "body": trace.body.strip(),
            "url": trace.url,
            "files": [_file_name(f, i) for i, f in enumerate(files, start=1)],
            "images": [
                {"src": _image_src(f), "caption": f.caption, "stored": f.stored_file}
                for f in files
                if f.stored_file.is_image
            ],
            "documents": [_file_name(f, i) for i, f in enumerate(files, start=1) if not f.stored_file.is_image],
        }

    def proof_entry(proof: Proof) -> dict[str, Any]:
        traces = [trace_entry(t) for t in proof.alive_traces()]
        return {
            "title": proof.title,
            "situations": list(dict.fromkeys(t["situation"] for t in traces)),
            "complete": proof.status == Proof.Status.COMPLETE,
            "state": Proof.State(proof.state).label.lower(),
            "outcomes": [{"code": o.code, "text": o.text} for o in proof.outcomes.all()],
            "components": [{"code": c.code, "text": c.text} for c in proof.components.all()],
            "analysis": [(label, (proof.analysis or {}).get(key, "").strip()) for key, label in PROVE_LABELS.items()],
            "traces": traces,
        }

    competence = portfolio.competence
    return {
        "student": f"{student.first_name} {student.last_name}".strip() or student.username,
        "competence": {"number": competence.number, "short_name": competence.short_name, "name": competence.name},
        "level": level,
        "exported_on": _day(timezone.now()),
        "outcomes": [outcome_entry(o) for o in outcomes],
        "proven_count": sum(1 for o in outcomes if validated.get(o.pk)),
        "components": [{"code": c.code, "text": c.text} for c in competence.components.all()],
        "proofs": [proof_entry(p) for p in proofs],
    }


def _file_name(file: TraceFile, position: int) -> str:
    return file.caption or f"fichier {position}"


def _image_src(file: TraceFile) -> str:
    """Nom de l'image jointe à la conversion PDF (le HTML la cite par ce nom, sans URL)."""
    return f"{file.stored_file.sha256}.{file.stored_file.extension}"


def _images(document: dict[str, Any]) -> list[Asset]:
    """Contenu des images des preuves, une seule fois chacune."""
    storage = protected_storage()
    assets: dict[str, Asset] = {}
    images = (i for proof in document["proofs"] for trace in proof["traces"] for i in trace["images"])
    for image in images:
        if image["src"] not in assets:
            stored = image["stored"]
            with storage.open(stored.storage_key) as handle:
                assets[image["src"]] = (image["src"], handle.read(), stored.mime)
    return list(assets.values())


def render_portfolio(portfolio: Portfolio, kind: str) -> tuple[str | bytes, str, str]:
    """(contenu, type MIME, nom de fichier) du PAÉ dans le format demandé : ``html``, ``markdown`` ou ``pdf``.

    Lève ``PdfUnavailable`` si le PDF ne peut pas être produit.
    """
    template, content_type, extension = FORMATS[kind]
    document = portfolio_document(portfolio)
    pdf = kind == "pdf"
    content: str = str(render_to_string(template, {"doc": document, "with_images": pdf}))
    if kind == "markdown":
        content = re.sub(r"\n{3,}", "\n\n", content).strip() + "\n"
    name = slugify(f"pae-{document['competence']['short_name']}-{document['student']}") or "pae"
    filename = f"{name}.{extension}"
    if pdf:
        return html_to_pdf(content, _images(document)), content_type, filename
    return content, content_type, filename
