-- Consultas que respondem às perguntas de negócio do projeto (SQLite).
-- Cada bloco começa com "-- name:"; o script analise/analise.py lê e executa cada um.


-- name: visao_geral
-- Números gerais da frota no período (jan/2024 a dez/2025)
SELECT
    (SELECT COUNT(*) FROM veiculos)                                   AS veiculos,
    (SELECT SUM(km_rodados) FROM combustivel)                         AS km_total,
    (SELECT ROUND(SUM(custo_combustivel), 2) FROM combustivel)        AS custo_combustivel,
    (SELECT ROUND(SUM(custo_total), 2) FROM manutencoes)              AS custo_manutencao,
    (SELECT COUNT(*) FROM manutencoes)                                AS manutencoes,
    (SELECT ROUND(100.0 * AVG(dentro_sla), 1) FROM manutencoes)       AS pct_dentro_sla,
    (SELECT COUNT(*) FROM manutencoes WHERE dentro_sla = 0)           AS atrasos;


-- name: custo_mensal
-- Pergunta 1: quanto a frota custa por mês, e quanto é combustível x manutenção?
WITH comb AS (
    SELECT mes, SUM(custo_combustivel) AS combustivel, SUM(km_rodados) AS km
    FROM combustivel
    GROUP BY mes
),
manut AS (
    SELECT strftime('%Y-%m', data_abertura) AS mes,
           SUM(CASE WHEN tipo = 'preventiva' THEN custo_total ELSE 0 END) AS preventiva,
           SUM(CASE WHEN tipo = 'corretiva'  THEN custo_total ELSE 0 END) AS corretiva
    FROM manutencoes
    GROUP BY 1
)
SELECT c.mes,
       ROUND(c.combustivel, 2)                                        AS combustivel,
       ROUND(m.preventiva, 2)                                         AS preventiva,
       ROUND(m.corretiva, 2)                                          AS corretiva,
       ROUND((c.combustivel + m.preventiva + m.corretiva) / c.km, 3)  AS custo_por_km
FROM comb c
JOIN manut m ON m.mes = c.mes
ORDER BY c.mes;


-- name: custo_por_km_categoria
-- Pergunta 1: onde a frota perde dinheiro? Custo por km por categoria de veículo
WITH km AS (
    SELECT veiculo_id, SUM(km_rodados) AS km, SUM(custo_combustivel) AS combustivel
    FROM combustivel GROUP BY veiculo_id
),
manut AS (
    SELECT veiculo_id, SUM(custo_total) AS manutencao
    FROM manutencoes GROUP BY veiculo_id
)
SELECT v.categoria,
       COUNT(*)                                                         AS veiculos,
       ROUND(SUM(k.combustivel) / SUM(k.km), 3)                         AS combustivel_por_km,
       ROUND(SUM(COALESCE(m.manutencao, 0)) / SUM(k.km), 3)             AS manutencao_por_km,
       ROUND((SUM(k.combustivel) + SUM(COALESCE(m.manutencao, 0))) / SUM(k.km), 3) AS custo_por_km
FROM veiculos v
JOIN km k         ON k.veiculo_id = v.veiculo_id
LEFT JOIN manut m ON m.veiculo_id = v.veiculo_id
GROUP BY v.categoria
ORDER BY custo_por_km DESC;


-- name: sla_fornecedor
-- Pergunta 2: quais oficinas mais estouram o SLA (24h preventiva / 48h corretiva)?
SELECT f.fornecedor_id,
       f.nome,
       f.cidade,
       COUNT(*)                                             AS servicos,
       ROUND(100.0 * AVG(m.dentro_sla), 1)                  AS pct_dentro_sla,
       SUM(1 - m.dentro_sla)                                AS atrasos,
       ROUND(AVG(m.horas_parado), 1)                        AS horas_medias,
       ROUND(SUM(MAX(m.horas_parado - m.sla_horas, 0)), 0)  AS horas_alem_do_sla,
       ROUND(AVG(CASE WHEN m.tipo = 'preventiva' THEN m.custo_total END), 2) AS custo_medio_preventiva,
       ROUND(SUM(m.custo_total), 2)                         AS faturado
FROM manutencoes m
JOIN fornecedores f ON f.fornecedor_id = m.fornecedor_id
GROUP BY f.fornecedor_id
ORDER BY pct_dentro_sla;


-- name: atrasos_semana
-- Reclamações por atraso: manutenções concluídas fora do SLA, por semana
SELECT date(data_conclusao, 'weekday 0', '-6 days') AS semana,
       COUNT(*)                                     AS servicos,
       SUM(1 - dentro_sla)                          AS atrasos
FROM manutencoes
WHERE data_conclusao < '2026-01-01'
GROUP BY semana
ORDER BY semana;


-- name: custo_por_idade
-- Pergunta 3: a partir de que idade o veículo começa a custar caro?
WITH km AS (
    SELECT veiculo_id, SUM(km_rodados) AS km FROM combustivel GROUP BY veiculo_id
),
manut AS (
    SELECT veiculo_id,
           SUM(custo_total) AS manutencao,
           SUM(tipo = 'corretiva') AS corretivas
    FROM manutencoes GROUP BY veiculo_id
)
SELECT 2025 - v.ano_fabricacao                                   AS idade_anos,
       COUNT(*)                                                  AS veiculos,
       ROUND(SUM(COALESCE(m.manutencao, 0)) / SUM(k.km), 3)      AS manutencao_por_km,
       ROUND(1.0 * SUM(COALESCE(m.corretivas, 0)) / COUNT(*), 1) AS corretivas_por_veiculo
FROM veiculos v
JOIN km k         ON k.veiculo_id = v.veiculo_id
LEFT JOIN manut m ON m.veiculo_id = v.veiculo_id
GROUP BY idade_anos
ORDER BY idade_anos;


-- name: veiculos_renovacao
-- Pergunta 3: quais veículos já valeria a pena trocar?
-- Critério: custo de manutenção por km acima do dobro da média da própria categoria
WITH km AS (
    SELECT veiculo_id, SUM(km_rodados) AS km FROM combustivel GROUP BY veiculo_id
),
manut AS (
    SELECT veiculo_id,
           SUM(custo_total)                   AS manutencao,
           SUM(tipo = 'corretiva')            AS corretivas,
           SUM(CASE WHEN tipo = 'corretiva' THEN horas_parado ELSE 0 END) AS horas_parado_corretiva
    FROM manutencoes GROUP BY veiculo_id
),
por_veiculo AS (
    SELECT v.veiculo_id, v.placa, v.modelo, v.categoria, v.ano_fabricacao, v.cliente,
           k.km,
           COALESCE(m.manutencao, 0)                 AS manutencao,
           COALESCE(m.corretivas, 0)                 AS corretivas,
           COALESCE(m.horas_parado_corretiva, 0)     AS horas_parado_corretiva,
           COALESCE(m.manutencao, 0) / k.km          AS manut_por_km
    FROM veiculos v
    JOIN km k         ON k.veiculo_id = v.veiculo_id
    LEFT JOIN manut m ON m.veiculo_id = v.veiculo_id
),
media_categoria AS (
    SELECT categoria, SUM(manutencao) / SUM(km) AS media_manut_por_km
    FROM por_veiculo GROUP BY categoria
)
SELECT p.veiculo_id, p.placa, p.modelo, p.ano_fabricacao, p.cliente,
       p.corretivas,
       ROUND(p.horas_parado_corretiva, 0)               AS horas_parado_corretiva,
       ROUND(p.manutencao, 2)                           AS manutencao_2_anos,
       ROUND(p.manut_por_km, 3)                         AS manut_por_km,
       ROUND(p.manut_por_km / c.media_manut_por_km, 1)  AS vezes_a_media
FROM por_veiculo p
JOIN media_categoria c ON c.categoria = p.categoria
WHERE p.manut_por_km > 2 * c.media_manut_por_km
ORDER BY vezes_a_media DESC;


-- name: custo_por_cliente
-- Pergunta 4: qual contrato custa mais para operar, por km rodado?
WITH km AS (
    SELECT veiculo_id, SUM(km_rodados) AS km, SUM(custo_combustivel) AS combustivel
    FROM combustivel GROUP BY veiculo_id
),
manut AS (
    SELECT veiculo_id, SUM(custo_total) AS manutencao, SUM(1 - dentro_sla) AS atrasos
    FROM manutencoes GROUP BY veiculo_id
)
SELECT v.cliente, v.segmento,
       COUNT(*)                                                           AS veiculos,
       ROUND(SUM(k.km) / COUNT(*) / 24.0, 0)                              AS km_mes_por_veiculo,
       ROUND((SUM(k.combustivel) + SUM(COALESCE(m.manutencao, 0))) / SUM(k.km), 3) AS custo_por_km,
       SUM(COALESCE(m.atrasos, 0))                                        AS atrasos
FROM veiculos v
JOIN km k         ON k.veiculo_id = v.veiculo_id
LEFT JOIN manut m ON m.veiculo_id = v.veiculo_id
GROUP BY v.cliente
ORDER BY custo_por_km DESC;
