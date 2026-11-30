"""Baixa o ranking oficial de Championship Points (TCG, América Latina) da Play! Pokémon
e gera arquivos leves para a página ranking-cp.html.

Saída (na raiz do repositório):
  cp-masters.json, cp-seniors.json, cp-juniors.json
  cp-base.json  (pontos de referência da semana, para mostrar quem subiu)
"""
import json, os, sys, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

API = "https://api.play.pokemon.com/services/spar/leaderboards/"
PERIOD = os.environ.get("CP_PERIOD", "1c13d02f09f3f0713f7e41986bef2f36")  # temporada 2027 (Mundial 2027)
DIVS = ["masters", "seniors", "juniors"]
PAGE = 200
UA = "Mozilla/5.0 (OrigemTCG ranking diario; +https://www.origemtcg.com.br)"
BRT = timezone(timedelta(hours=-3))


def get(params, tries=4):
    url = API + "?" + urllib.parse.urlencode(params)
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA, "Accept": "application/json",
                "Origin": "https://championships.pokemon.com",
                "Referer": "https://championships.pokemon.com/",
            })
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # rede instável: espera e tenta de novo
            print(f"  tentativa {i + 1} falhou: {e}", file=sys.stderr)
            time.sleep(5 * (i + 1))
    raise RuntimeError("Não consegui baixar " + url)


def fetch_div(div):
    rows, page, total, calc = [], 1, None, None
    while True:
        d = get({
            "product": "tcg", "region": "LA", "region_type": "zone", "division": div,
            "period": PERIOD, "page_size": PAGE, "page": page,
            "point_type": "championship", "sort_by": "ranking_order:asc",
        })
        res = d.get("results") or []
        total = d.get("count", total)
        for r in res:
            calc = calc or r.get("calculation_date")
            rows.append([
                r.get("rank"),
                (r.get("display_name") or "").strip(),
                r.get("player_country_code") or "",
                r.get("primary_point_total") or 0,
                r.get("secondary_point_total") or 0,
            ])
        print(f"  {div}: página {page}, {len(rows)}/{total}")
        if not d.get("next") or not res:
            break
        page += 1
        time.sleep(0.6)  # educado com o servidor
    return rows, total, calc


def key(r):
    return (r[1].lower() + "|" + r[2])


def main():
    now = datetime.now(BRT)
    base = {}
    if os.path.exists("cp-base.json"):
        with open("cp-base.json", encoding="utf-8") as f:
            base = json.load(f)
    old_date = base.get("data")
    refresh = not old_date or (now.date() - datetime.fromisoformat(old_date).date()).days >= 7
    new_base = {"data": old_date or now.date().isoformat(), "pts": base.get("pts", {})}
    if refresh:
        new_base = {"data": now.date().isoformat(), "pts": {}}

    for div in DIVS:
        rows, total, calc = fetch_div(div)
        if not rows or (total and len(rows) < total * 0.95):
            raise RuntimeError(f"{div}: vieram {len(rows)} de {total}, não vou publicar dados incompletos")
        ref = base.get("pts", {}).get(div, {})
        if refresh:
            new_base["pts"][div] = {key(r): r[3] for r in rows}
        else:
            new_base["pts"].setdefault(div, ref)
        out = []
        for r in rows:
            b = ref.get(key(r))
            out.append(r + [None if b is None else r[3] - b])
        doc = {"atualizado": now.isoformat(timespec="minutes"), "calculo": calc, "periodo": PERIOD,
               "divisao": div, "total": total, "base": old_date, "r": out}
        with open(f"cp-{div}.json", "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
        print(f"{div}: {len(out)} jogadores salvos")

    with open("cp-base.json", "w", encoding="utf-8") as f:
        json.dump(new_base, f, ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
