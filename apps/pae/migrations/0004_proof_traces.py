"""Preuve à plusieurs traces : la trace unique devient la première trace de la preuve, son titre celui de la preuve."""

import django.db.models.deletion
from django.db import migrations, models


def single_to_many(apps, schema_editor):
    Proof = apps.get_model("pae", "Proof")
    ProofTrace = apps.get_model("pae", "ProofTrace")
    for proof in Proof.objects.select_related("trace").iterator():
        ProofTrace.objects.create(proof=proof, trace_id=proof.trace_id, order=0)
        proof.title = proof.trace.title[:200]
        proof.save(update_fields=["title"])


def many_to_single(apps, schema_editor):
    Proof = apps.get_model("pae", "Proof")
    ProofTrace = apps.get_model("pae", "ProofTrace")
    for proof in Proof.objects.iterator():
        first = ProofTrace.objects.filter(proof=proof).order_by("order", "pk").first()
        if first is None:
            proof.delete()
        else:
            proof.trace_id = first.trace_id
            proof.save(update_fields=["trace"])


class Migration(migrations.Migration):
    dependencies = [
        ("pae", "0003_regression_decision"),
        ("traces", "0003_trace_components_trace_outcomes_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="proof",
            name="title",
            field=models.CharField(default="", max_length=200, verbose_name="titre"),
            preserve_default=False,
        ),
        migrations.CreateModel(
            name="ProofTrace",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("order", models.PositiveSmallIntegerField(default=0, verbose_name="ordre")),
                (
                    "proof",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, related_name="links", to="pae.proof"
                    ),
                ),
                (
                    "trace",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT, related_name="proof_links", to="traces.trace"
                    ),
                ),
            ],
            options={
                "verbose_name": "trace d'une preuve",
                "verbose_name_plural": "traces d'une preuve",
                "ordering": ["order", "pk"],
                "constraints": [models.UniqueConstraint(fields=("proof", "trace"), name="pae_proof_trace_unique")],
            },
        ),
        migrations.AlterField(
            model_name="proof",
            name="trace",
            field=models.ForeignKey(
                null=True, on_delete=django.db.models.deletion.PROTECT, related_name="+", to="traces.trace"
            ),
        ),
        migrations.RunPython(single_to_many, many_to_single),
        migrations.RemoveField(model_name="proof", name="trace"),
        migrations.AddField(
            model_name="proof",
            name="traces",
            field=models.ManyToManyField(related_name="proofs", through="pae.ProofTrace", to="traces.trace"),
        ),
    ]
