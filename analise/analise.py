"""
Análise de custos e manutenção da frota.

1. Cria o banco SQLite (frota.db) a partir dos CSVs em dados/
2. Executa as consultas de sql/consultas.sql e salva os resultados em resultados/
3. Simula a troca das oficinas que mais atrasam
4. Gera os gráficos do README (imagens/, em SVG) e os dados do painel (docs/dados.js)

Uso:
    python analise/analise.py
"""

import json
import re
import sqlite3
from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")
matplotlib.rcParams["svg.hashsalt"] = "frota"  # SVG idêntico a cada execução
matplotlib.rcParams["svg.fonttype"] = "none"   # texto como texto: SVG menor
import matplotlib.pyplot as plt  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
DADOS = RAIZ / "dados"
SQL = RAIZ / "sql"
RESULTADOS = RAIZ / "resultados"
IMAGENS = RAIZ / "imagens"
DOCS = RAIZ / "docs"
BANCO = RAIZ / "frota.db"

# Oficinas abaixo desta pontualidade entram na simulação de troca
LIMITE_SLA = 75.0

AZUL = "#1F4E79"
LARANJA = "#E07A1F"
CINZA = "#8C8C8C"


# ---------------------------------------------------------------------------
# Banco e consultas
# ---------------------------------------------------------------------------
def criar_banco() -> sqlite3.Connection:
    if BANCO.exists():
        BANCO.unlink()
    con = sqlite3.connect(BANCO)
    con.executescript((SQL / "schema.sql").read_text(encoding="utf-8"))
    for tabela in ["fornecedores", "veiculos", "manutencoes", "combustivel"]:
        df = pd.read_csv(DADOS / f"{tabela}.csv")
        df.to_sql(tabela, con, if_exists="append", index=False)
    con.commit()
    return con


def ler_consultas() -> dict:
    texto = (SQL / "consultas.sql").read_text(encoding="utf-8")
    blocos = re.split(r"^-- name:\s*", texto, flags=re.MULTILINE)[1:]
    consultas = {}
    for bloco in blocos:
        nome, corpo = bloco.split("\n", 1)
        consultas[nome.strip()] = corpo.strip()
    return consultas


def executar_consultas(con: sqlite3.Connection) -> dict:
    RESULTADOS.mkdir(exist_ok=True)
    resultados = {}
    for nome, sql in ler_consultas().items():
        df = pd.read_sql_query(sql, con)
        df.to_csv(RESULTADOS / f"{nome}.csv", index=False)
        resultados[nome] = df
    return resultados


# ---------------------------------------------------------------------------
# Simulação: e se os serviços das oficinas que mais atrasam fossem para as melhores?
# ---------------------------------------------------------------------------
def simular_troca_oficinas(con: sqlite3.Connection, sla: pd.DataFrame) -> dict:
    manut = pd.read_sql_query(
        """SELECT m.*, f.cidade FROM manutencoes m
           JOIN fornecedores f ON f.fornecedor_id = m.fornecedor_id""", con)

    # horas que o veículo ficou parado além do prazo combinado
    manut["horas_alem"] = (manut["horas_parado"] - manut["sla_horas"]).clip(lower=0)

    # desempenho observado de cada oficina, por tipo de serviço
    perf = manut.groupby(["fornecedor_id", "tipo"]).agg(
        pct_sla=("dentro_sla", "mean"),
        custo_medio=("custo_total", "mean"),
        horas_alem=("horas_alem", "mean"),
    )

    piores = sla[sla["pct_dentro_sla"] < LIMITE_SLA]
    linhas = []
    for cidade, grupo in sla.groupby("cidade"):
        origem = piores[piores["cidade"] == cidade]["fornecedor_id"].tolist()
        if not origem:
            continue
        # destino: as 2 oficinas mais pontuais da cidade, dividindo o volume
        destino = grupo.sort_values("pct_dentro_sla", ascending=False)["fornecedor_id"].head(2).tolist()
        movidos = manut[manut["fornecedor_id"].isin(origem)]
        for tipo, servs in movidos.groupby("tipo"):
            n = len(servs)
            atrasos_hoje = (1 - servs["dentro_sla"]).sum()
            atrasos_novos = n * sum(1 - perf.loc[(d, tipo), "pct_sla"] for d in destino) / len(destino)
            custo_hoje = servs["custo_total"].sum()
            custo_novo = n * sum(perf.loc[(d, tipo), "custo_medio"] for d in destino) / len(destino)
            horas_hoje = servs["horas_alem"].sum()
            horas_novas = n * sum(perf.loc[(d, tipo), "horas_alem"] for d in destino) / len(destino)
            linhas.append({
                "cidade": cidade, "tipo": tipo, "servicos_movidos": n,
                "atrasos_hoje": atrasos_hoje, "atrasos_simulados": atrasos_novos,
                "custo_hoje": custo_hoje, "custo_simulado": custo_novo,
                "horas_alem_hoje": horas_hoje, "horas_alem_simuladas": horas_novas,
                "de": ", ".join(origem), "para": ", ".join(destino),
            })

    df = pd.DataFrame(linhas)
    df.round(2).to_csv(RESULTADOS / "simulacao_troca_oficinas.csv", index=False)

    total_atrasos = int(manut["dentro_sla"].eq(0).sum())
    evitados = df["atrasos_hoje"].sum() - df["atrasos_simulados"].sum()
    resumo = {
        "oficinas_trocadas": piores["nome"].tolist(),
        "servicos_movidos": int(df["servicos_movidos"].sum()),
        "atrasos_hoje": total_atrasos,
        "atrasos_evitados": int(round(evitados)),
        "reducao_atrasos_pct": round(100 * evitados / total_atrasos, 1),
        "atrasos_semana_hoje": round(total_atrasos / 104, 1),
        "atrasos_semana_simulado": round((total_atrasos - evitados) / 104, 1),
        "custo_extra_2_anos": round(df["custo_simulado"].sum() - df["custo_hoje"].sum(), 2),
        "custo_manutencao_2_anos": round(manut["custo_total"].sum(), 2),
        "horas_parado_evitadas": int(round(df["horas_alem_hoje"].sum() - df["horas_alem_simuladas"].sum())),
    }
    resumo["custo_extra_pct"] = round(100 * resumo["custo_extra_2_anos"] / resumo["custo_manutencao_2_anos"], 1)
    resumo["dias_veiculo_parado_evitados"] = round(resumo["horas_parado_evitadas"] / 24)

    # o mesmo resultado separado por tipo de serviço: onde a troca compensa mais?
    por_tipo = {}
    for tipo, g in df.groupby("tipo"):
        evit = g["atrasos_hoje"].sum() - g["atrasos_simulados"].sum()
        extra = g["custo_simulado"].sum() - g["custo_hoje"].sum()
        dias = (g["horas_alem_hoje"].sum() - g["horas_alem_simuladas"].sum()) / 24
        por_tipo[tipo] = {
            "atrasos_evitados": int(round(evit)),
            "reducao_atrasos_pct": round(100 * evit / total_atrasos, 1),
            "custo_extra_2_anos": round(extra, 2),
            "custo_por_atraso_evitado": round(extra / evit, 2),
            "dias_parado_evitados": round(dias),
            "custo_extra_por_dia_evitado": round(extra / dias, 2),
        }
    resumo["por_tipo"] = por_tipo
    (RESULTADOS / "simulacao_resumo.json").write_text(
        json.dumps(resumo, ensure_ascii=False, indent=2), encoding="utf-8")
    return resumo


# ---------------------------------------------------------------------------
# Gráficos
# ---------------------------------------------------------------------------
def _estilo(ax, titulo):
    ax.set_title(titulo, loc="left", fontsize=12, fontweight="bold", color="#222")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.25)


def grafico_custo_mensal(df):
    fig, ax = plt.subplots(figsize=(10, 4.2))
    meses = pd.to_datetime(df["mes"])
    ax.bar(meses, df["combustivel"] / 1e3, width=20, color=AZUL, label="Combustível")
    ax.bar(meses, df["preventiva"] / 1e3, width=20, bottom=df["combustivel"] / 1e3,
           color="#6FA8DC", label="Manutenção preventiva")
    ax.bar(meses, df["corretiva"] / 1e3, width=20,
           bottom=(df["combustivel"] + df["preventiva"]) / 1e3, color=LARANJA,
           label="Manutenção corretiva")
    ax.set_ylabel("R$ mil")
    ax.legend(frameon=False, ncol=3, loc="upper left", bbox_to_anchor=(0, -0.12))
    _estilo(ax, "Custo mensal da frota (600 veículos)")
    fig.tight_layout()
    fig.savefig(IMAGENS / "custo_mensal.svg")
    plt.close(fig)


def grafico_sla_fornecedor(df):
    df = df.sort_values("pct_dentro_sla")
    fig, ax = plt.subplots(figsize=(10, 5))
    cores = [LARANJA if p < LIMITE_SLA else AZUL for p in df["pct_dentro_sla"]]
    rotulos = [f"{n} ({c})" for n, c in zip(df["nome"], df["cidade"])]
    ax.barh(rotulos, df["pct_dentro_sla"], color=cores)
    ax.axvline(LIMITE_SLA, color=CINZA, ls="--", lw=1)
    ax.text(LIMITE_SLA + 0.5, -0.9, f"limite {LIMITE_SLA:.0f}%", color=CINZA, fontsize=9)
    for y, (p, s) in enumerate(zip(df["pct_dentro_sla"], df["servicos"])):
        ax.text(p + 0.5, y, f"{p:.0f}%  ·  {s} serviços", va="center", fontsize=9)
    ax.set_xlim(0, 112)
    ax.set_xlabel("% de serviços entregues dentro do SLA")
    ax.grid(axis="x", alpha=0.25)
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_title("Pontualidade das oficinas (SLA 24h preventiva / 48h corretiva)",
                 loc="left", fontsize=12, fontweight="bold")
    fig.tight_layout()
    fig.savefig(IMAGENS / "sla_oficinas.svg")
    plt.close(fig)


def grafico_custo_idade(df):
    fig, ax1 = plt.subplots(figsize=(10, 4.2))
    ax1.bar(df["idade_anos"], df["manutencao_por_km"], color=AZUL)
    ax1.set_xlabel("Idade do veículo (anos)")
    ax1.set_ylabel("R$ de manutenção por km")
    for x, y in zip(df["idade_anos"], df["manutencao_por_km"]):
        ax1.text(x, y + 0.003, f"{y:.2f}", ha="center", fontsize=9)
    _estilo(ax1, "Custo de manutenção por km, pela idade do veículo")
    fig.tight_layout()
    fig.savefig(IMAGENS / "custo_por_idade.svg")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Dados do painel online
# ---------------------------------------------------------------------------
def exportar_painel(res: dict, simulacao: dict):
    def registros(df):
        return json.loads(df.to_json(orient="records", force_ascii=False))

    painel = {
        "visao_geral": registros(res["visao_geral"])[0],
        "custo_mensal": registros(res["custo_mensal"]),
        "custo_por_km_categoria": registros(res["custo_por_km_categoria"]),
        "sla_fornecedor": registros(res["sla_fornecedor"]),
        "atrasos_semana": registros(res["atrasos_semana"]),
        "custo_por_idade": registros(res["custo_por_idade"]),
        "veiculos_renovacao": registros(res["veiculos_renovacao"]),
        "custo_por_cliente": registros(res["custo_por_cliente"]),
        "simulacao": simulacao,
        "limite_sla": LIMITE_SLA,
    }
    DOCS.mkdir(exist_ok=True)
    (DOCS / "dados.js").write_text(
        "// Gerado por analise/analise.py. Não edite à mão.\n"
        f"window.PAINEL = {json.dumps(painel, ensure_ascii=False)};\n",
        encoding="utf-8")


def main():
    IMAGENS.mkdir(exist_ok=True)
    con = criar_banco()
    res = executar_consultas(con)
    simulacao = simular_troca_oficinas(con, res["sla_fornecedor"])

    grafico_custo_mensal(res["custo_mensal"])
    grafico_sla_fornecedor(res["sla_fornecedor"])
    grafico_custo_idade(res["custo_por_idade"])
    exportar_painel(res, simulacao)
    con.close()

    vg = res["visao_geral"].iloc[0]
    print("Visão geral")
    print(f"  custo total: R$ {(vg.custo_combustivel + vg.custo_manutencao) / 1e6:.1f} milhões")
    print(f"  dentro do SLA: {vg.pct_dentro_sla}%  |  atrasos: {vg.atrasos}")
    print("\nSimulação de troca de oficinas")
    for k, v in simulacao.items():
        print(f"  {k}: {v}")
    print(f"\nVeículos para renovação: {len(res['veiculos_renovacao'])}")


if __name__ == "__main__":
    main()
