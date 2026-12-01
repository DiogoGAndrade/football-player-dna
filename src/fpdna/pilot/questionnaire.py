"""Build the per-evaluator offline questionnaire packages and the private answer key.

The package an evaluator receives contains ONLY what is shown on screen (display labels of A and of
the two alternatives, in that evaluator's own order and left/right placement). Which alternative is
the model neighbour B, which comparator condition an item belongs to, ranks, strata and profile
codes exist only in the private key (never in a package).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from fpdna.pilot.selection import hkey

TEMPLATE = Path(__file__).parent / "templates" / "questionnaire.html"
LEAK_TOKENS = (
    "C_far",
    "C_ctx",
    "C_near",
    '"condition"',
    '"rank',
    '"distance',
    '"tertile"',
    '"band"',
    '"stability',
    '"model',
    '"profile',
    '"c10"',
    '"b":',
    '"c":',
    '"query"',
)


def display(label: dict) -> dict:
    """Only what a rater needs to recall the player. Nothing derived from the model."""
    return {
        "name": label["name"],
        "y": label.get("y"),
        "team": label["team"],
        "league": label["league"],
        "role": label["role"],
    }


def evaluator_plan(items: list[dict], pid: str, seeds: dict) -> list[dict]:
    """Independent per-evaluator order and side assignment (deterministic, seeded)."""
    order = sorted(items, key=lambda it: hkey(seeds["evaluator_order"], pid, it["item_id"]))
    plan = []
    for pos, it in enumerate(order, 1):
        b_left = hkey(seeds["evaluator_side"], pid, it["item_id"]) % 2 == 0
        plan.append({"item_id": it["item_id"], "position": pos, "b_left": bool(b_left)})
    return plan


def build_key(payload: dict, pids: list[str], seeds: dict) -> dict:
    """Private decoding key: item -> (condition, B, C, query) and per-evaluator side/order."""
    plans = {pid: evaluator_plan(payload["items"], pid, seeds) for pid in pids}
    return {
        "design_version": payload["design_version"],
        "config_sha256": payload["config_sha256"],
        "items": {
            it["item_id"]: {k: it[k] for k in ("query", "condition", "b", "c", "rank_c")}
            for it in payload["items"]
        },
        "queries": {
            q["query"]: {k: q[k] for k in ("role", "tertile", "band", "league")}
            for q in payload["queries"]
        },
        "labels": payload["labels"],
        "plans": plans,
    }


def package_json(payload: dict, pid: str, seeds: dict) -> dict:
    items = {it["item_id"]: it for it in payload["items"]}
    lab = payload["labels"]
    nonce = hashlib.sha256(
        f"{payload['config_sha256']}|{pid}|{seeds['evaluator_order']}".encode()
    ).hexdigest()[:12]
    out = []
    for step in evaluator_plan(payload["items"], pid, seeds):
        it = items[step["item_id"]]
        left, right = (it["b"], it["c"]) if step["b_left"] else (it["c"], it["b"])
        out.append(
            {
                "id": it["item_id"],
                "a": display(lab[it["query"]]),
                "l": display(lab[left]),
                "r": display(lab[right]),
            }
        )
    return {"design_version": payload["design_version"], "pid": pid, "nonce": nonce, "items": out}


def render_html(pkg: dict, template: Path = TEMPLATE) -> str:
    # "</" must not appear inside the JSON script block
    blob = json.dumps(pkg, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return template.read_text(encoding="utf-8").replace("__PACKAGE_JSON__", blob)


README_PT = """FOOTBALL PLAYER DNA - questionário de avaliação ({pid})
=====================================================

O que é: um estudo exploratório (piloto) em que compara o ESTILO DE JOGO de jogadores da época
2017/18 das cinco grandes ligas europeias. Não é uma validação científica definitiva.

Como fazer
1. Abra o ficheiro FPDNA_questionario_{pid}.html com um navegador (Chrome, Edge, Firefox ou Safari).
   Funciona offline; não precisa de Internet, conta ou instalação.
2. Leia a introdução, aceite o consentimento e responda às {n} comparações. Em cada uma escolha o
   jogador da esquerda, o da direita ou «Não consigo avaliar» (resposta válida: não adivinhe).
   Estilo de jogo não é qualidade.
3. Pode fazer em várias sessões (o navegador guarda as respostas; use também «Guardar ficheiro de
   progresso» se quiser uma cópia). Pode rever e alterar respostas antes de exportar.
   Use sempre o MESMO navegador e o mesmo computador, ou carregue o ficheiro de progresso.
4. No fim clique em «Terminar e exportar» e depois «Descarregar ficheiro de respostas». Será criado
   FPDNA_{pid}_respostas.json (pasta Transferências).
5. Envie esse ficheiro, em privado, a quem lhe enviou este questionário. Não o publique.

Tempo: cerca de 1 a 3 horas no total (varia consoante conhece os jogadores); o tempo é medido
apenas para planeamento. Pode parar quando quiser.

Privacidade: o questionário não envia nada para a Internet. Guarda o seu código ({pid}), as
respostas, familiaridade, o tempo por comparação e, opcionalmente, o conhecimento por liga e
comentários. Não escreva dados pessoais. Pode pedir a eliminação das suas respostas.
Não consulte outros avaliadores nem pesquise estatísticas/modelos; não copie nem partilhe imagens.

---- English ----
Open FPDNA_questionario_{pid}.html in a browser (works offline). Answer the {n} comparisons (left /
right / cannot judge; style, not quality), in one or several sessions. At the end click "Finish and
export" then "Download responses file" and privately send FPDNA_{pid}_respostas.json to whoever gave
you this questionnaire. Nothing is sent over the Internet by the questionnaire itself.
"""


def write_package(pkg: dict, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    html = out_dir / f"FPDNA_questionario_{pkg['pid']}.html"
    html.write_text(render_html(pkg), encoding="utf-8")
    readme = out_dir / f"LEIA-ME_{pkg['pid']}.txt"
    readme.write_text(README_PT.format(pid=pkg["pid"], n=len(pkg["items"])), encoding="utf-8")
    return {
        "html": str(html),
        "readme": str(readme),
        "sha256": hashlib.sha256(html.read_bytes()).hexdigest(),
    }


def leak_scan(html_text: str) -> list[str]:
    """Rater-facing text must not contain model, condition, rank or stratum information."""
    return [t for t in LEAK_TOKENS if t.lower() in _package_block(html_text).lower()]


def _package_block(html_text: str) -> str:
    start = html_text.index('<script id="pkg"')
    return html_text[start : html_text.index("</script>", start)]
