-- 1. Остатки до оформления, после оформления и после отмены.
-- Поставьте курсор в этот запрос и нажмите Ctrl+Enter.
SELECT article AS "Артикул", name AS "Товар",
       price AS "Цена, руб.", stock AS "На складе, шт."
FROM products
WHERE article IN ('CPU-0012', 'RAM-0102', 'SSD-0207')
ORDER BY article;

-- 2. Состав последнего заказа. При отмене строки сохраняются.
SELECT o.order_id AS "Заказ", s.name AS "Статус", c.name AS "Клиент",
       p.article AS "Артикул", i.quantity AS "Количество",
       i.sale_price AS "Цена, руб.", i.quantity * i.sale_price AS "Сумма, руб."
FROM orders o
JOIN clients c USING (client_id)
JOIN order_statuses s USING (status_id)
JOIN order_items i USING (order_id)
JOIN products p USING (product_id)
WHERE o.order_id = (SELECT max(order_id) FROM orders)
ORDER BY p.article;

-- 3. Список таблиц и количество полей в схеме public.
SELECT t.relname AS "Таблица", count(*) AS "Полей"
FROM pg_class t
JOIN pg_attribute a ON a.attrelid = t.oid
WHERE t.relnamespace = 'public'::regnamespace
  AND t.relkind = 'r' AND a.attnum > 0 AND NOT a.attisdropped
GROUP BY t.relname
ORDER BY t.relname;

-- 4. Все связи. В каждой строке показан один внешний ключ.
SELECT conrelid::regclass AS "Таблица",
       pg_get_constraintdef(oid) AS "Связь"
FROM pg_constraint
WHERE contype = 'f' AND connamespace = 'public'::regnamespace
ORDER BY 1, 2;
