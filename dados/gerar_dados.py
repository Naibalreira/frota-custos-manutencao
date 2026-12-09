"""
Gera os dados simulados da frota usados no projeto.

A frota é fictícia, mas as regras seguem a rotina de uma operação real de
gestão de frotas B2B:
- 600 veículos em contrato com 5 clientes corporativos, em 3 cidades
- manutenção preventiva a cada 10.000 km (SLA de 24h)
- manutenção corretiva com chance maior em veículos mais velhos e mais rodados (SLA de 48h)
- 12 oficinas credenciadas, cada uma com seu nível de pontualidade e de preço
- combustível mensal por veículo, com preço de referência por cidade

Período: jan/2024 a dez/2025. A semente é fixa, então os dados são sempre os mesmos.

Uso:
    python dados/gerar_dados.py
"""

from pathlib import Path

import numpy as np
import pandas as pd

SEMENTE = 42
PASTA = Path(__file__).parent
INICIO = pd.Timestamp("2024-01-01")
FIM = pd.Timestamp("2025-12-31")

SLA_HORAS = {"preventiva": 24, "corretiva": 48}
KM_ENTRE_PREVENTIVAS = 10_000

rng = np.random.default_rng(SEMENTE)

# ---------------------------------------------------------------------------
# Cadastros
# ---------------------------------------------------------------------------
MODELOS = [
    # modelo, categoria, consumo (km/l), combustível, peso na frota
    ("Fiat Strada", "picape leve", 11.5, "gasolina", 0.22),
    ("VW Saveiro", "picape leve", 11.0, "gasolina", 0.14),
    ("Fiat Fiorino", "furgão", 10.5, "gasolina", 0.14),
    ("Chevrolet Onix", "passeio", 13.5, "gasolina", 0.12),
    ("Renault Master", "van", 9.0, "diesel", 0.10),
    ("Toyota Hilux", "picape média", 9.5, "diesel", 0.14),
    ("Chevrolet S10", "picape média", 9.8, "diesel", 0.14),
]

CLIENTES = [
    # cliente, segmento, km médio por mês
    ("Cliente A", "Energia", 4200),
    ("Cliente B", "Alimentos", 3600),
    ("Cliente C", "Distribuição", 5200),
    ("Cliente D", "Telecom", 3000),
    ("Cliente E", "Saneamento", 3900),
]

CIDADES = {"Fortaleza": 0.45, "São Paulo": 0.35, "Recife": 0.20}

FORNECEDORES = [
    # nome, cidade, chance de cumprir o SLA, fator de preço
    ("Oficina Rota Norte", "Fortaleza", 0.95, 1.08),
    ("Mecânica Aldeota", "Fortaleza", 0.88, 0.98),
    ("AutoService Messejana", "Fortaleza", 0.62, 0.90),
    ("Centro Automotivo BR-116", "Fortaleza", 0.79, 1.00),
    ("Oficina Paulista Frotas", "São Paulo", 0.93, 1.15),
    ("Mecânica Ipiranga", "São Paulo", 0.71, 0.95),
    ("Garagem Zona Leste", "São Paulo", 0.55, 0.88),
    ("Tecnocar Osasco", "São Paulo", 0.86, 1.04),
    ("Oficina Boa Viagem", "Recife", 0.91, 1.05),
    ("Auto Center Imbiribeira", "Recife", 0.67, 0.92),
    ("Mecânica Capibaribe", "Recife", 0.83, 0.99),
    ("Frota Express PE", "Recife", 0.74, 0.96),
]

# Preço de referência do litro (valores simulados, na faixa praticada no período)
PRECO_BASE = {
    ("Fortaleza", "gasolina"): 6.05, ("Fortaleza", "diesel"): 6.10,
    ("São Paulo", "gasolina"): 5.95, ("São Paulo", "diesel"): 6.00,
    ("Recife", "gasolina"): 6.15, ("Recife", "diesel"): 6.20,
}

CATEGORIA_CUSTO_PREVENTIVA = {
    "passeio": 450, "picape leve": 550, "furgão": 600, "picape média": 950, "van": 1050,
}


def gerar_fornecedores() -> pd.DataFrame:
    df = pd.DataFrame(FORNECEDORES, columns=["nome", "cidade", "chance_sla", "fator_preco"])
    df.insert(0, "fornecedor_id", [f"F{i:02d}" for i in range(1, len(df) + 1)])
    return df


def gerar_veiculos(n: int = 600) -> pd.DataFrame:
    pesos = np.array([m[4] for m in MODELOS])
    idx_modelo = rng.choice(len(MODELOS), size=n, p=pesos / pesos.sum())
    idx_cliente = rng.choice(len(CLIENTES), size=n)
    cidades = rng.choice(list(CIDADES), size=n, p=list(CIDADES.values()))
    ano = rng.choice(np.arange(2017, 2025), size=n,
                     p=[0.06, 0.08, 0.10, 0.12, 0.14, 0.16, 0.18, 0.16])

    # km já rodado no início de 2024: cresce com a idade do veículo
    idade_2024 = 2024 - ano
    km_inicial = (idade_2024 * rng.normal(42_000, 8_000, n)).clip(3_000).round(-2)

    letras = "ABCDEFGHJKLMNPRSTUVWXYZ"
    placas = [
        f"{''.join(rng.choice(list(letras), 3))}{rng.integers(0, 10)}"
        f"{rng.choice(list(letras))}{rng.integers(10, 100)}"
        for _ in range(n)
    ]

    return pd.DataFrame({
        "veiculo_id": [f"V{i:03d}" for i in range(1, n + 1)],
        "placa": placas,
        "modelo": [MODELOS[i][0] for i in idx_modelo],
        "categoria": [MODELOS[i][1] for i in idx_modelo],
        "combustivel": [MODELOS[i][3] for i in idx_modelo],
        "consumo_km_l": [MODELOS[i][2] for i in idx_modelo],
        "ano_fabricacao": ano,
        "cliente": [CLIENTES[i][0] for i in idx_cliente],
        "segmento": [CLIENTES[i][1] for i in idx_cliente],
        "cidade": cidades,
        "km_inicial": km_inicial.astype(int),
    })


def km_mes_do_cliente(cliente: str) -> float:
    return next(c[2] for c in CLIENTES if c[0] == cliente)


def escolher_fornecedor(fornecedores: pd.DataFrame, cidade: str) -> pd.Series:
    locais = fornecedores[fornecedores["cidade"] == cidade]
    # o volume não é igual entre oficinas: as mais baratas recebem mais serviço,
    # o que é comum quando a escolha é feita só pelo preço
    pesos = 1 / locais["fator_preco"] ** 4
    return locais.sample(1, weights=pesos, random_state=rng.integers(1e9)).iloc[0]


def duracao_horas(tipo: str, forn: pd.Series) -> float:
    sla = SLA_HORAS[tipo]
    if rng.random() < forn["chance_sla"]:
        return float(rng.uniform(0.35, 0.98) * sla)
    # atraso: de algumas horas a vários dias
    return float(sla + rng.gamma(2.0, sla * 0.6))


def custo_manutencao(tipo: str, veic: pd.Series, km_atual: float, forn: pd.Series) -> tuple:
    base = CATEGORIA_CUSTO_PREVENTIVA[veic["categoria"]]
    if tipo == "preventiva":
        total = base * rng.normal(1.0, 0.12)
    else:
        idade = 2025 - veic["ano_fabricacao"]
        total = base * rng.lognormal(0.55 + 0.06 * idade, 0.7)
    total = max(total, 120) * forn["fator_preco"]
    pecas = total * rng.uniform(0.45, 0.7)
    return round(pecas, 2), round(total - pecas, 2)


def gerar_operacao(veiculos: pd.DataFrame, fornecedores: pd.DataFrame):
    meses = pd.date_range(INICIO, FIM, freq="MS")
    manut, combust = [], []
    contador = 0

    for _, v in veiculos.iterrows():
        km = float(v["km_inicial"])
        km_prox_prev = (km // KM_ENTRE_PREVENTIVAS + 1) * KM_ENTRE_PREVENTIVAS
        km_base_mes = km_mes_do_cliente(v["cliente"]) * rng.normal(1.0, 0.15)
        idade = 2024 - v["ano_fabricacao"]

        for mes in meses:
            km_mes = max(km_base_mes * rng.normal(1.0, 0.1), 500)
            dias_mes = mes.days_in_month

            # combustível do mês
            preco = PRECO_BASE[(v["cidade"], v["combustivel"])]
            meses_corridos = (mes.year - 2024) * 12 + mes.month - 1
            preco *= 1 + 0.0025 * meses_corridos + rng.normal(0, 0.012)
            consumo = v["consumo_km_l"] * rng.normal(1.0, 0.05) * (1 - 0.01 * idade)
            litros = km_mes / consumo
            combust.append({
                "veiculo_id": v["veiculo_id"],
                "mes": mes.strftime("%Y-%m"),
                "km_rodados": round(km_mes),
                "litros": round(litros, 1),
                "preco_litro": round(preco, 3),
                "custo_combustivel": round(litros * preco, 2),
            })

            # eventos de manutenção no mês
            eventos = []
            km_fim = km + km_mes
            while km_prox_prev <= km_fim:
                frac = (km_prox_prev - km) / km_mes
                eventos.append(("preventiva", frac, km_prox_prev))
                km_prox_prev += KM_ENTRE_PREVENTIVAS

            taxa_corretiva = 0.06 + 0.022 * idade + 0.00000035 * km
            for _ in range(rng.poisson(taxa_corretiva)):
                frac = rng.random()
                eventos.append(("corretiva", frac, km + frac * km_mes))

            for tipo, frac, km_evento in eventos:
                forn = escolher_fornecedor(fornecedores, v["cidade"])
                abertura = mes + pd.Timedelta(
                    hours=float(np.clip(frac, 0, 0.999) * dias_mes * 24))
                abertura = abertura.floor("h")
                horas = duracao_horas(tipo, forn)
                conclusao = abertura + pd.Timedelta(hours=horas)
                pecas, mao_obra = custo_manutencao(tipo, v, km_evento, forn)
                contador += 1
                manut.append({
                    "manutencao_id": f"M{contador:05d}",
                    "veiculo_id": v["veiculo_id"],
                    "fornecedor_id": forn["fornecedor_id"],
                    "tipo": tipo,
                    "km_veiculo": round(km_evento),
                    "data_abertura": abertura.strftime("%Y-%m-%d %H:%M"),
                    "data_conclusao": conclusao.floor("h").strftime("%Y-%m-%d %H:%M"),
                    "horas_parado": round(horas, 1),
                    "sla_horas": SLA_HORAS[tipo],
                    "dentro_sla": int(horas <= SLA_HORAS[tipo]),
                    "custo_pecas": pecas,
                    "custo_mao_obra": mao_obra,
                    "custo_total": round(pecas + mao_obra, 2),
                })
            km = km_fim

    return pd.DataFrame(manut), pd.DataFrame(combust)


def main():
    fornecedores = gerar_fornecedores()
    veiculos = gerar_veiculos()
    manutencoes, combustivel = gerar_operacao(veiculos, fornecedores)

    # o cadastro de fornecedores publicado não traz a "chance de cumprir o SLA":
    # ela é o que a análise precisa descobrir a partir dos dados
    fornecedores.drop(columns=["chance_sla", "fator_preco"]).to_csv(
        PASTA / "fornecedores.csv", index=False)
    veiculos.drop(columns=["consumo_km_l"]).to_csv(PASTA / "veiculos.csv", index=False)
    manutencoes.to_csv(PASTA / "manutencoes.csv", index=False)
    combustivel.to_csv(PASTA / "combustivel.csv", index=False)

    print(f"veículos:     {len(veiculos):>6}")
    print(f"fornecedores: {len(fornecedores):>6}")
    print(f"manutenções:  {len(manutencoes):>6}")
    print(f"combustível:  {len(combustivel):>6} (registros mensais)")


if __name__ == "__main__":
    main()
