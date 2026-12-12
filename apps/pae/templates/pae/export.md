{% load markdown_export %}{% autoescape off %}# PAÉ {{ doc.competence.number }}. {{ doc.competence.short_name|md }}

{{ doc.competence.name|md }}

{{ doc.student|md }} · niveau {{ doc.level }} · exporté le {{ doc.exported_on }}

## Apprentissages critiques ({{ doc.proven_count }} / {{ doc.outcomes|length }} prouvés)
{% for o in doc.outcomes %}
### {{ o.code|md }} {{ o.text|md }}

- Évaluation : {% if o.current %}{{ o.current.label }} ({{ o.current.date }}{% if o.current.situation %}, {{ o.current.situation|md }}{% endif %}){% else %}non évalué{% endif %}
{% if o.validations %}- Validé : {% for v in o.validations %}{{ v.date }}{% if v.situation %} ({{ v.situation|md }}){% endif %}{% if not forloop.last %} ; {% endif %}{% endfor %}
{% endif %}{% if o.axes %}- Axes de progrès : {% for a in o.axes %}{{ a|md }}{% if not forloop.last %} ; {% endif %}{% endfor %}
{% endif %}- Mon positionnement : {{ o.positioning|default:"—" }}
- Preuves : {% if o.proofs %}{% for t in o.proofs %}{{ t|md }}{% if not forloop.last %}, {% endif %}{% endfor %} ; degré de preuve : {{ o.strength }} ({{ o.validated }} validée{{ o.validated|pluralize }}){% else %}aucune{% endif %}
{% empty %}
Aucun AC ouvert.
{% endfor %}
{% if doc.components %}
## Composantes essentielles

{% for c in doc.components %}- **{{ c.code|md }}** {{ c.text|md }}
{% endfor %}{% endif %}
## Preuves ({{ doc.proofs|length }})
{% for p in doc.proofs %}
### {{ forloop.counter }}. {{ p.title|md }} ({% if p.complete %}complète{% else %}incomplète{% endif %}, {{ p.state }})

*Issue de : {% for s in p.situations %}{{ s|md }}{% if not forloop.last %}, {% endif %}{% endfor %}*
{% if p.outcomes %}
**AC :** {% for o in p.outcomes %}{{ o.code|md }} {{ o.text|md }}{% if not forloop.last %} ; {% endif %}{% endfor %}
{% endif %}{% if p.components %}
**CE cités :** {% for c in p.components %}{{ c.code|md }}{% if not forloop.last %}, {% endif %}{% endfor %}
{% endif %}{% for t in p.traces %}
#### {% if p.traces|length > 1 %}Trace {{ forloop.counter }} : {% endif %}{{ t.title|md }}

*{{ t.situation|md }} · {{ t.date }}*
{% if t.body %}
{{ t.body|md_block }}
{% endif %}{% if t.url %}
Lien : {{ t.url|md }}
{% endif %}{% if t.files %}
Fichiers : {% for f in t.files %}{{ f|md }}{% if not forloop.last %}, {% endif %}{% endfor %}
{% endif %}{% for label, text in t.context %}{% if text %}
**{{ label }}** {{ text|md_block }}
{% endif %}{% endfor %}{% endfor %}
{% for label, text in p.analysis %}
**{{ label }}**  
{% if text %}{{ text|md_block }}{% else %}*à rédiger*{% endif %}
{% endfor %}{% empty %}
Aucune preuve pour l'instant.
{% endfor %}{% endautoescape %}
