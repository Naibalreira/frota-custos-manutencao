# Custos e Manutenção de Frota 🚚

Análise de dois anos de operação de uma frota corporativa de **600 veículos**: onde o dinheiro vai, quais oficinas atrasam, se trocar de oficina compensa e quais veículos já valeria renovar.

**[▶ Ver o painel online](https://naibalreira.github.io/frota-custos-manutencao/)** · [Notebook da análise](analise/analise_frota.ipynb) · [Consultas SQL](sql/consultas.sql)

## Por que este projeto

Trabalhei 4 anos na gestão de uma frota B2B com mais de 600 veículos. No dia a dia, as perguntas que mais importavam eram sempre as mesmas: *por que este mês saiu mais caro? qual oficina está segurando os carros? esse veículo ainda vale a pena?*

Neste projeto respondo essas perguntas com dados, do jeito que eu gostaria de ter respondido naquela época. Os dados são **simulados**, mas as regras que os geram vêm da operação real: preventiva a cada 10.000 km com **SLA de 24h**, corretiva com **SLA de 48h**, oficinas com pontualidade e preço diferentes, e veículos que dão mais problema conforme envelhecem.

## Perguntas de negócio

1. **Onde a frota gasta dinheiro?**
2. **Quais oficinas mais estouram o SLA, e trocar de oficina compensa?**
3. **A partir de que idade o veículo fica caro, e quais já valeria trocar?**
4. **Qual contrato custa mais para operar?**

## Principais resultados

| | |
|---|---|
| Custo total em 2 anos | **R$ 44,4 milhões** (79% combustível, 21% manutenção) |
| Custo médio por km | **R$ 0,77** |
| Serviços entregues dentro do SLA | **75,1%** (~20 atrasos por semana) |

![Custo mensal da frota](imagens/custo_mensal.svg)

### 1. As oficinas mais baratas são as que mais atrasam

![Pontualidade das oficinas](imagens/sla_oficinas.svg)

As 4 oficinas abaixo de 75% de pontualidade cobram menos (preventiva média de ~R$ 650, contra ~R$ 727 nas demais) e, por isso, recebem **45% dos serviços**. Juntas, respondem por **67% de todos os atrasos**. A economia na nota fiscal volta como veículo parado e cliente reclamando.

### 2. Trocar de oficina compensa? Depende do tipo de serviço

Simulei o envio dos serviços dessas 4 oficinas para as duas mais pontuais de cada cidade, usando o preço e a pontualidade que elas já praticam:

| Cenário | Atrasos evitados | Custo extra por mês | Custo por atraso evitado | Decisão |
|---|---|---|---|---|
| Só preventivas | 688 (−33%) | R$ 11,7 mil | R$ 408 | ✅ compensa |
| Também corretivas | +286 (−14%) | +R$ 18,9 mil | R$ 1.586 | 🔁 renegociar com multa por SLA |

### 3. O custo dispara a partir dos 7 anos

![Custo de manutenção por idade](imagens/custo_por_idade.svg)

Um veículo de 8 anos custa **3,3 vezes mais por km** em manutenção do que um de 1 ano e passa por **4 vezes mais corretivas**. **39 veículos** (6,5% da frota) têm custo de manutenção por km acima do dobro da média da própria categoria: juntos, consumiram **R$ 1,3 milhão** e ficaram mais de **670 dias parados** em corretivas.

### 4. Contratos que rodam pouco custam mais por km

O Cliente D (Telecom) roda ~3.100 km/mês por veículo, contra ~5.200 do Cliente C (Distribuição), e tem o maior custo por km: o custo fixo de manutenção se dilui em menos quilômetros. Isso precisa entrar na precificação do contrato.

## Recomendações

1. **Levar as preventivas para as oficinas mais pontuais:** −33% de atrasos por ~3% a mais no custo de manutenção.
2. **Renegociar o contrato das 4 oficinas que mais atrasam,** com multa por SLA descumprido, em vez de trocá-las nas corretivas.
3. **Planejar a renovação dos 39 veículos** que custam mais que o dobro da média, começando pelos de 2017 e 2018.
4. **Revisar o preço dos contratos de baixa quilometragem.**

## Como foi feito

```
dados/        gerador da frota simulada (Python); os CSVs são criados ao rodar o script
sql/          estrutura do banco (schema.sql) e consultas de negócio (consultas.sql)
analise/      script da análise, simulação e notebook com a narrativa
docs/         painel online (HTML + Chart.js), publicado no GitHub Pages
resultados/   saída de cada consulta em CSV (criada ao rodar a análise)
imagens/      gráficos usados neste README
```

| Etapa | Ferramentas |
|---|---|
| Geração dos dados | Python, NumPy, pandas |
| Banco e consultas | SQLite, SQL (CTEs, agregações, CASE, joins) |
| Análise e simulação | pandas, Jupyter |
| Visualização | Matplotlib, Chart.js |

**Dados gerados:** 600 veículos, 12 oficinas, 8.386 manutenções e 14.400 registros mensais de combustível. A semente é fixa, então qualquer pessoa que rodar o projeto obtém os mesmos números.

## Como rodar

```bash
pip install -r requirements.txt
python dados/gerar_dados.py      # gera os CSVs da frota em dados/
python analise/analise.py        # cria o banco, roda as consultas e atualiza gráficos e painel
```

Para ver o painel localmente, abra `docs/index.html` no navegador.

---

> Dados simulados para fins de estudo. Clientes, oficinas e placas são fictícios.

**Naiara Soares** · [LinkedIn](https://www.linkedin.com/in/naiara-soares-60a165330)
