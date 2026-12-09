-- Tabela analitica da camada Refined: uma linha por pedido (order_id).
-- Executada pelo notebook 04_refined_ml_preprocessing.ipynb.

WITH
geo AS (
    -- Uma coordenada por prefixo de CEP (mediana das varias registradas)
    SELECT geolocation_zip_code_prefix AS cep,
           MEDIAN(geolocation_lat) AS lat,
           MEDIAN(geolocation_lng) AS lng
    FROM geolocation
    GROUP BY 1
),
distancias AS (
    -- Distancia de Haversine entre vendedor e cliente para cada item (raio da Terra = 6371 km)
    SELECT oi.order_id,
           oi.seller_id,
           2 * 6371 * ASIN(SQRT(
               POW(SIN(RADIANS(gv.lat - gc.lat) / 2), 2)
               + COS(RADIANS(gc.lat)) * COS(RADIANS(gv.lat)) * POW(SIN(RADIANS(gv.lng - gc.lng) / 2), 2)
           )) AS distancia_km
    FROM order_items oi
    JOIN orders o    ON oi.order_id = o.order_id
    JOIN customers c ON o.customer_id = c.customer_id
    JOIN sellers s   ON oi.seller_id = s.seller_id
    LEFT JOIN geo gc ON c.customer_zip_code_prefix = gc.cep
    LEFT JOIN geo gv ON s.seller_zip_code_prefix = gv.cep
),
distancias_agg AS (
    SELECT order_id,
           ROUND(AVG(distancia_km), 2) AS avg_distancia_km,
           COUNT(DISTINCT seller_id) AS total_sellers
    FROM distancias
    GROUP BY order_id
),
itens_agg AS (
    SELECT oi.order_id,
           ROUND(SUM(oi.price), 2) AS total_items_price,
           ROUND(SUM(oi.freight_value), 2) AS total_freight_value,
           COUNT(*) AS total_items_qty,
           -- COUNT(coluna) nao conta nulos: se for menor que COUNT(*), falta a medida de algum item
           CASE WHEN COUNT(*) = COUNT(p.product_weight_g)
                THEN ROUND(SUM(p.product_weight_g), 2) END AS total_weight_g,
           CASE WHEN COUNT(*) = COUNT(p.product_length_cm * p.product_height_cm * p.product_width_cm)
                THEN ROUND(SUM(p.product_length_cm * p.product_height_cm * p.product_width_cm), 2) END AS total_volume_cm3,
           MAX_BY(COALESCE(t.product_category_name_english, p.product_category_name), oi.price) AS main_product_category
    FROM order_items oi
    JOIN products p ON oi.product_id = p.product_id
    LEFT JOIN product_category_name_translation t ON p.product_category_name = t.product_category_name
    GROUP BY oi.order_id
),
pagamentos_agg AS (
    SELECT order_id,
           ROUND(SUM(payment_value), 2) AS payment_value,
           MAX(payment_installments) AS max_installments,
           MAX_BY(payment_type, payment_value) AS main_payment_type
    FROM order_payments
    GROUP BY order_id
),
avaliacoes_agg AS (
    SELECT order_id, ROUND(AVG(review_score), 1) AS review_score
    FROM order_reviews
    GROUP BY order_id
)
SELECT o.order_id,
       i.total_items_price,
       i.total_freight_value,
       i.total_items_qty,
       i.total_weight_g,
       i.total_volume_cm3,
       COALESCE(i.main_product_category, 'sem_categoria') AS main_product_category,
       p.main_payment_type,
       p.max_installments,
       c.customer_state,
       a.review_score,
       d.avg_distancia_km,
       d.total_sellers,
       p.payment_value  -- alvo
FROM orders o
JOIN itens_agg i      ON o.order_id = i.order_id
JOIN pagamentos_agg p ON o.order_id = p.order_id
JOIN customers c      ON o.customer_id = c.customer_id
LEFT JOIN avaliacoes_agg a ON o.order_id = a.order_id
LEFT JOIN distancias_agg d ON o.order_id = d.order_id
ORDER BY o.order_id;
