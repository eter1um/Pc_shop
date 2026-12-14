-- Выполняется владельцем в пустой базе. Роль подключения pc_shop_user создаётся отдельно.
CREATE TABLE roles (
    role_id smallint PRIMARY KEY,
    name varchar(40) NOT NULL UNIQUE
);

CREATE TABLE users (
    user_id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name varchar(120) NOT NULL,
    login varchar(50) NOT NULL UNIQUE,
    password_hash varchar(128) NOT NULL,
    role_id smallint NOT NULL REFERENCES roles
);

CREATE TABLE categories (
    category_id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name varchar(80) NOT NULL UNIQUE
);

CREATE TABLE manufacturers (
    manufacturer_id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name varchar(80) NOT NULL UNIQUE
);

CREATE TABLE suppliers (
    supplier_id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name varchar(120) NOT NULL,
    inn varchar(12) UNIQUE CHECK (inn ~ '^([0-9]{10}|[0-9]{12})$'),
    phone varchar(30),
    email varchar(120)
);

CREATE TABLE clients (
    client_id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name varchar(120) NOT NULL,
    phone varchar(30),
    email varchar(120)
);

CREATE TABLE products (
    product_id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    article varchar(32) NOT NULL UNIQUE,
    name varchar(140) NOT NULL,
    category_id integer NOT NULL REFERENCES categories,
    manufacturer_id integer NOT NULL REFERENCES manufacturers,
    supplier_id integer NOT NULL REFERENCES suppliers,
    price numeric(12,2) NOT NULL CHECK (price > 0),
    stock integer NOT NULL CHECK (stock >= 0),
    description text
);

CREATE TABLE order_statuses (
    status_id smallint PRIMARY KEY,
    name varchar(30) NOT NULL UNIQUE
);

CREATE TABLE orders (
    order_id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_date timestamp NOT NULL DEFAULT localtimestamp,
    client_id integer NOT NULL REFERENCES clients,
    user_id integer NOT NULL REFERENCES users,
    status_id smallint NOT NULL DEFAULT 1 REFERENCES order_statuses,
    total numeric(18,2) NOT NULL CHECK (total > 0)
);

CREATE TABLE order_items (
    order_id integer REFERENCES orders,
    product_id integer REFERENCES products,
    quantity integer NOT NULL CHECK (quantity > 0),
    sale_price numeric(12,2) NOT NULL CHECK (sale_price > 0),
    PRIMARY KEY (order_id, product_id)
);
CREATE INDEX orders_date_idx ON orders(order_date);
CREATE INDEX order_items_product_idx ON order_items(product_id);

-- Условные данные для демонстрации. Формат хеша: соль$PBKDF2-SHA256.
INSERT INTO roles VALUES (1, 'Администратор'), (2, 'Менеджер по продажам');
INSERT INTO order_statuses VALUES (1, 'Оформлен'), (2, 'Выдан'), (3, 'Отменён');
INSERT INTO users (full_name, login, password_hash, role_id) VALUES
('Иванов Иван Игоревич', 'admin', '23a049c4d3ec2402c8e149f5819c2202$85a653cf458dd756975735761e896c71928f2ee5671eb02fa489b384dbd1ebce', 1),
('Фомина Анна Олеговна', 'manager', '51df072c95f4a6c7b7832111102376ae$eb4b1b20cb7fcf907047b8fb0989f492eadfa20d2baee39c92d0f125fbb21392', 2);

INSERT INTO categories (name) VALUES
('Процессоры'), ('Видеокарты'), ('Память'), ('Накопители'),
('Мат. платы'), ('Блоки питания'), ('Корпуса'), ('Охлаждение');
INSERT INTO manufacturers (name) VALUES
('AMD'), ('MSI'), ('Kingston'), ('Samsung'), ('ASUS'), ('be quiet!'), ('Zalman'), ('DeepCool'), ('Intel');
INSERT INTO suppliers (name, inn, phone, email) VALUES
('Север', '4300000010', '+7 000 000-01-00', 'sale@sever.example'),
('Спектр', '4300000020', '+7 000 000-02-00', 'opt@spektr.example'),
('Вектор', '4300000030', '+7 000 000-03-00', 'info@vector.example');
INSERT INTO clients (name, phone, email) VALUES
('Смирнов Алексей Петрович', '+7 000 111-01-01', 's.a@example.org'),
('ООО "Меридиан"', '+7 000 111-01-02', 'mail@meridian.example'),
('Кузнецова Елена Викторовна', '+7 000 111-01-03', NULL),
('Петров Денис Сергеевич', '+7 000 111-01-04', NULL),
('ИП Соколова', NULL, 'shop@sokolova.example'),
('ООО "Пиксель"', '+7 000 111-01-06', NULL),
('Орлова Наталья Игоревна', '+7 000 111-01-07', NULL);

INSERT INTO products (article, name, category_id, manufacturer_id, supplier_id, price, stock, description) VALUES
('CPU-0012', 'Ryzen 5 7600', 1, 1, 1, 18990, 14, '6 ядер, сокет AM5'),
('GPU-0031', 'GeForce RTX 4060 8 ГБ', 2, 2, 2, 34500, 6, '8 ГБ GDDR6'),
('RAM-0102', 'Fury DDR5 32 ГБ', 3, 3, 1, 9490, 22, 'Два модуля по 16 ГБ'),
('SSD-0207', '980 PRO 1 ТБ', 4, 4, 2, 8790, 3, 'M.2, NVMe'),
('MB-0044', 'Prime B650M-A', 5, 5, 1, 15200, 9, 'AM5, mATX'),
('PSU-0015', 'Pure Power 750 Вт', 6, 6, 3, 10900, 11, '80 PLUS Gold'),
('CAS-0009', 'Zalman S3', 7, 7, 1, 5000, 8, 'Чёрный, ATX'),
('FAN-0023', 'AK400', 8, 8, 3, 2590, 4, 'Башенный кулер'),
('CPU-0042', 'Core i5-12400F', 1, 9, 2, 11190, 12, '6 ядер, сокет LGA1700'),
('SSD-0062', 'NV2 500 ГБ', 4, 3, 3, 3290, 0, 'NVMe'),
('GPU-0088', 'Radeon RX 7600', 2, 5, 1, 28990, 5, '8 ГБ GDDR6'),
('RAM-0017', 'Fury DDR4 16 ГБ', 3, 3, 3, 4190, 16, 'Два модуля по 8 ГБ');

-- stock уже отражает эти операции. Суммы заказов считаем по ценам на момент продажи.
WITH sample(days_ago, t, client, employee, state, product, qty) AS (VALUES
 (8,'10:00',3,2,2,5,1), (7,'14:20',2,1,2,2,2), (6,'11:10',5,2,2,4,3),
 (5,'09:15',1,2,2,6,1), (5,'15:25',4,1,2,3,1), (4,'13:00',6,2,2,1,3),
 (3,'09:10',7,2,2,8,2), (3,'13:50',1,1,2,11,1), (2,'12:48',5,2,2,9,2),
 (1,'10:05',4,2,3,4,1), (1,'14:20',3,1,2,12,4), (1,'17:15',2,2,2,7,2),
 (0,'08:30',2,2,2,2,1), (0,'09:35',1,2,1,3,2)
), dated AS (
 SELECT *, CASE WHEN days_ago = 0 THEN
     current_date + (localtime - time '00:00') * (CASE WHEN state = 1 THEN 0.9 ELSE 0.7 END)
     ELSE current_date - days_ago + t::time END AS moment
 FROM sample
), created AS (
 INSERT INTO orders (order_date, client_id, user_id, status_id, total)
 SELECT moment, client, employee, state, price * qty
 FROM dated JOIN products ON product_id = product ORDER BY 1
 RETURNING order_id, order_date
)
INSERT INTO order_items (order_id, product_id, quantity, sale_price)
SELECT order_id, product, qty, price FROM dated
JOIN created ON order_date = moment
JOIN products ON product_id = product;

REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO pc_shop_user;
GRANT SELECT ON roles, order_statuses TO pc_shop_user;
GRANT SELECT, INSERT, UPDATE, DELETE ON users, products, clients, categories,
    manufacturers, suppliers TO pc_shop_user;
GRANT SELECT, INSERT ON orders, order_items TO pc_shop_user;
GRANT UPDATE (status_id) ON orders TO pc_shop_user;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO pc_shop_user;
