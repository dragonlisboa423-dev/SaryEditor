import json
from pathlib import Path
from pprint import pformat

from studio.engine import project, subtitles

DEMOS = {
    "saryquest": ("Fotossíntese", "leaf", "#a78bfa", [
        ("Fotossíntese", "Como as plantas transformam luz em energia.", "As plantas capturam a luz para produzir açúcares.", 6),
        ("A energia da luz", "A clorofila absorve luz nos cloroplastos.", "A energia da luz sustenta reações que liberam oxigênio a partir da água.", 6),
        ("Do carbono à glicose", "O ciclo de Calvin incorpora carbono do CO₂.", "O ciclo de Calvin usa energia química para fixar carbono.", 6),
    ]),
    "trilhume": ("A função quadrática", "graph", "#7cd9ed", [
        ("A função quadrática", "O gráfico de y = x² é uma parábola.", "A função y = x² eleva cada entrada ao quadrado.", 5),
        ("Vértice e simetria", "O ponto (0, 0) é o mínimo.", "O eixo y divide a parábola em duas metades simétricas.", 5),
        ("Valores espelhados", "Para x = −2 e x = 2, y = 4.", "Entradas opostas têm o mesmo quadrado.", 5),
    ]),
    "sinal-de-valor": ("Sinal de Valor", "motion", "#c68aff", [
        ("Sinal de Valor", "Uma identidade que se movimenta.", "Make every detail count.", 4),
        ("Clareza em movimento", "Dê forma às ideias que importam.", "Give shape to the ideas that matter.", 4),
        ("Deixe seu sinal", "Comunicação com intenção.", "Leave your mark.", 4),
    ]),
}

for slug, (title, kind, accent, entries) in DEMOS.items():
    folder = Path("demos") / slug
    folder.mkdir(parents=True, exist_ok=True)
    label = {"saryquest":"SARYQUEST  /  CIÊNCIA", "trilhume":"TRILHUME  /  MATEMÁTICA", "sinal-de-valor":"SINAL DE VALOR  /  MOTION"}[slug]
    scenes = [dict(title=a, subtitle=b, eyebrow=label, caption=c if slug != "sinal-de-valor" else b, duration=d,
                   accent=accent, kind=kind, voice="pt" if slug == "saryquest" else "en",
                   narration=c if slug in ("sinal-de-valor", "saryquest") else "") for a,b,c,d in entries]
    data = project(dict(title=title, scenes=scenes))
    (folder / "projeto.sary").write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    (folder / "animacao.py").write_text("PROJECT = "+pformat(data, width=100, sort_dicts=False)+"\n", encoding="utf-8")
    (folder / "roteiro.md").write_text(f"# {title}\n\n"+"\n".join(f"- **{a} ({d}s)** — {b} {c}" for a,b,c,d in entries)+"\n", encoding="utf-8")
    (folder / "legendas.srt").write_text(subtitles(data), encoding="utf-8")
