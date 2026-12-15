-- 1. Categories
INSERT INTO category (category_id, name) VALUES
    (1, 'Science'),
    (2, 'Art'),
    (3, 'Religion'),
    (4, 'History'),
    (5, 'Geography');

-- 2. Publishers
INSERT INTO publisher (publisher_id, name, address, phone) VALUES
    (1, 'Pearson Education',        '221 River St, Hoboken, NJ 07030',        '+1 (201) 236-7000'),
    (2, 'Oxford University Press',  'Great Clarendon St, Oxford OX2 6DP',     '+44 1865 556767'),
    (3, 'Penguin Random House',     '1745 Broadway, New York, NY 10019',      '+1 (212) 782-9000'),
    (4, 'Dar Al-Shorouk',           '8 Sibawayh Al-Masry St, Nasr City, EG',  '+20 (02) 2402-3399'),
    (5, 'National Geographic Books','1145 17th St NW, Washington, DC 20036',  '+1 (202) 857-7000');

-- 3. Authors
INSERT INTO author (author_id, name) VALUES
    (1,  'Ramez Elmasri'),
    (2,  'Shamkant B. Navathe'),
    (3,  'Abraham Silberschatz'),
    (4,  'Henry F. Korth'),
    (5,  'S. Sudarshan'),
    (6,  'Carl Sagan'),
    (7,  'Stephen Hawking'),
    (8,  'E. H. Gombrich'),
    (9,  'John Berger'),
    (10, 'Leonardo da Vinci'),
    (11, 'Karen Armstrong'),
    (12, 'Martin Lings'),
    (13, 'Al-Ghazali'),
    (14, 'Yuval Noah Harari'),
    (15, 'Ibn Khaldun'),
    (16, 'Tim Marshall'),
    (17, 'Jared Diamond'),
    (18, 'Simon Winchester');

-- 4. Books (16 books across all 5 categories; includes multi-author books,
--    threshold-edge books for reorder demo, and 1 out-of-stock book)
INSERT INTO book (isbn, title, publisher_id, category_id, publication_year, price, stock_qty, threshold) VALUES
    -- Science (category_id = 1)
    ('9780133970777', 'Fundamentals of Database Systems',        1, 1, 2015, 89.99, 12, 10),
    ('9780078022159', 'Database System Concepts',                1, 1, 2019, 94.50, 10, 10), -- drops below threshold on 1 sale!
    ('9780345539434', 'Cosmos',                                  3, 1, 2013, 18.00, 35, 10),
    ('9780553380163', 'A Brief History of Time',                 3, 1, 1998, 22.50,  0,  8), -- out of stock

    -- Art (category_id = 2)
    ('9780714832470', 'The Story of Art',                        2, 2, 1995, 45.00, 20,  8),
    ('9780140135152', 'Ways of Seeing',                          3, 2, 2008, 16.50, 28, 10),
    ('9780199299027', 'Notebooks of Leonardo da Vinci',          2, 2, 2008, 29.00, 11, 10),

    -- Religion (category_id = 3)
    ('9780345384560', 'A History of God',                        3, 3, 1994, 19.99, 24,  8),
    ('9781594771538', 'Muhammad: His Life Based on the Earliest Sources', 4, 3, 2006, 27.50, 18, 10),
    ('9781903682159', 'The Revival of the Religious Sciences',   4, 3, 2010, 34.00, 14,  8),

    -- History (category_id = 4)
    ('9780062316097', 'Sapiens: A Brief History of Humankind',   3, 4, 2015, 24.99, 40, 15),
    ('9780691166285', 'The Muqaddimah: An Introduction to History', 4, 4, 2015, 32.00, 15, 10),
    ('9780195176155', 'The Oxford History of the Classical World', 2, 4, 2001, 52.00,  7, 10), -- already below threshold (pending order seeded)

    -- Geography (category_id = 5)
    ('9781501121470', 'Prisoners of Geography',                  5, 5, 2016, 21.00, 30, 10),
    ('9780393317558', 'Guns, Germs, and Steel',                  5, 5, 1999, 23.50, 22, 10),
    ('9780060931803', 'The Map That Changed the World',          5, 5, 2002, 17.75, 16,  8);

-- 5. Book <-> Author links (including multi-author books)
INSERT INTO book_author (isbn, author_id) VALUES
    -- Multi-author: Elmasri & Navathe
    ('9780133970777', 1),
    ('9780133970777', 2),
    -- Multi-author: Silberschatz, Korth & Sudarshan
    ('9780078022159', 3),
    ('9780078022159', 4),
    ('9780078022159', 5),
    -- Single-author books
    ('9780345539434', 6),
    ('9780553380163', 7),
    ('9780714832470', 8),
    ('9780140135152', 9),
    ('9780199299027', 10),
    ('9780345384560', 11),
    ('9781594771538', 12),
    ('9781903682159', 13),
    ('9780062316097', 14),
    ('9780691166285', 15),
    ('9780195176155', 14),
    ('9780195176155', 15), -- multi-author anthology demo
    ('9781501121470', 16),
    ('9780393317558', 17),
    ('9780060931803', 18);

-- 6. Accounts (1 admin + 7 customers so Top-5 Customers report filters & ranks)
INSERT INTO account (account_id, username, password_hash, first_name, last_name, email, phone, shipping_address, role) VALUES
    (1, 'admin',
        'pbkdf2_sha256$260000$9e579609534adb8c66c7f99060aae222$356b57091650b69a4855bfa509260dfcc74b5691703f73e095d5544d613b6b45',
        'System', 'Admin', 'admin@bookstore.edu', NULL, NULL, 'admin'),

    (2, 'omar',
        'pbkdf2_sha256$260000$94bc7e1380f5f16245f204d7e47bb9b2$265b382da88976a07873d8dfc024892e82c824ba370420632c71645c4cdf7abd',
        'Omar', 'Hassan', 'omar.hassan@example.com', '+20 100 111 2233', '14 Fouad St, Alexandria, Egypt', 'customer'),

    (3, 'sara',
        'pbkdf2_sha256$260000$94bc7e1380f5f16245f204d7e47bb9b2$265b382da88976a07873d8dfc024892e82c824ba370420632c71645c4cdf7abd',
        'Sara', 'Nabil', 'sara.nabil@example.com', '+20 101 222 3344', '22 Smouha Blvd, Alexandria, Egypt', 'customer'),

    (4, 'karim',
        'pbkdf2_sha256$260000$94bc7e1380f5f16245f204d7e47bb9b2$265b382da88976a07873d8dfc024892e82c824ba370420632c71645c4cdf7abd',
        'Karim', 'Adel', 'karim.adel@example.com', '+20 102 333 4455', '8 Stanley Corniche, Alexandria, Egypt', 'customer'),

    (5, 'nadia',
        'pbkdf2_sha256$260000$94bc7e1380f5f16245f204d7e47bb9b2$265b382da88976a07873d8dfc024892e82c824ba370420632c71645c4cdf7abd',
        'Nadia', 'Fathy', 'nadia.fathy@example.com', '+20 103 444 5566', '5 Gleem St, Alexandria, Egypt', 'customer'),

    (6, 'tarek',
        'pbkdf2_sha256$260000$94bc7e1380f5f16245f204d7e47bb9b2$265b382da88976a07873d8dfc024892e82c824ba370420632c71645c4cdf7abd',
        'Tarek', 'Mansour', 'tarek.mansour@example.com', '+20 104 555 6677', '31 Roushdy St, Alexandria, Egypt', 'customer'),

    (7, 'mona',
        'pbkdf2_sha256$260000$94bc7e1380f5f16245f204d7e47bb9b2$265b382da88976a07873d8dfc024892e82c824ba370420632c71645c4cdf7abd',
        'Mona', 'El-Sayed', 'mona.elsayed@example.com', '+20 105 666 7788', '19 Sporting St, Alexandria, Egypt', 'customer'),

    (8, 'youssef',
        'pbkdf2_sha256$260000$94bc7e1380f5f16245f204d7e47bb9b2$265b382da88976a07873d8dfc024892e82c824ba370420632c71645c4cdf7abd',
        'Youssef', 'Ibrahim', 'youssef.ibrahim@example.com', '+20 106 777 8899', '77 Sidi Gaber St, Alexandria, Egypt', 'customer');

-- 7. Historical Sales (spanning >3 months and within last 3 months)
INSERT INTO sale (sale_id, account_id, sale_date, card_last4) VALUES
    -- Older than 3 months (excluded from "Last 3 Months" Top 5 Customers report)
    (1,  8, NOW() - INTERVAL 130 DAY, '1111'),
    (2,  7, NOW() - INTERVAL 110 DAY, '2222'),
    -- Within last 3 months
    (3,  2, NOW() - INTERVAL 75 DAY,  '4242'),
    (4,  3, NOW() - INTERVAL 60 DAY,  '5555'),
    (5,  4, NOW() - INTERVAL 52 DAY,  '4111'),
    (6,  5, NOW() - INTERVAL 45 DAY,  '3782'),
    (7,  6, NOW() - INTERVAL 38 DAY,  '6011'),
    (8,  2, NOW() - INTERVAL 30 DAY,  '4242'),
    (9,  3, NOW() - INTERVAL 24 DAY,  '5555'),
    (10, 7, NOW() - INTERVAL 18 DAY,  '2222'),
    (11, 4, NOW() - INTERVAL 12 DAY,  '4111'),
    (12, 8, NOW() - INTERVAL  9 DAY,  '1111'),
    (13, 5, NOW() - INTERVAL  5 DAY,  '3782'),
    (14, 2, NOW() - INTERVAL  2 DAY,  '4242');

INSERT INTO sale_item (sale_id, isbn, quantity, unit_price) VALUES
    -- Older than 3 months (Youssef & Mona spent big 4 months ago)
    (1,  '9780133970777', 5, 89.99),
    (1,  '9780078022159', 4, 94.50),
    (2,  '9780714832470', 6, 45.00),
    -- Within last 3 months
    (3,  '9780133970777', 3, 89.99),
    (3,  '9780345539434', 2, 18.00),
    (4,  '9780078022159', 4, 94.50),
    (4,  '9780714832470', 2, 45.00),
    (5,  '9780062316097', 5, 24.99),
    (5,  '9781501121470', 4, 21.00),
    (6,  '9781594771538', 3, 27.50),
    (6,  '9781903682159', 2, 34.00),
    (7,  '9780393317558', 3, 23.50),
    (7,  '9780060931803', 2, 17.75),
    (8,  '9780195176155', 4, 52.00),
    (8,  '9780691166285', 2, 32.00),
    (9,  '9780133970777', 2, 89.99),
    (9,  '9780140135152', 3, 16.50),
    (10, '9780345384560', 4, 19.99),
    (10, '9780199299027', 1, 29.00),
    (11, '9780062316097', 6, 24.99),
    (11, '9780553380163', 3, 22.50),
    (12, '9781501121470', 1, 21.00),
    (13, '9780714832470', 4, 45.00),
    (13, '9780140135152', 2, 16.50),
    (14, '9780078022159', 2, 94.50),
    (14, '9781594771538', 2, 27.50);

-- 8. Publisher Replenishment Orders (mix of Confirmed & Pending for Reports 6d & 6e)
INSERT INTO publisher_order (order_id, isbn, quantity, order_date, status) VALUES
    (1, '9780133970777', 50, NOW() - INTERVAL 90 DAY, 'Confirmed'),
    (2, '9780133970777', 50, NOW() - INTERVAL 40 DAY, 'Confirmed'),
    (3, '9780062316097', 50, NOW() - INTERVAL 25 DAY, 'Confirmed'),
    (4, '9780553380163', 50, NOW() - INTERVAL  6 DAY, 'Pending'),
    (5, '9780195176155', 50, NOW() - INTERVAL  3 DAY, 'Pending'),
    (6, '9780133970777', 50, NOW() - INTERVAL  1 DAY, 'Pending');

-- 9. Active Cart Items (for quick demo of view cart / checkout / logout)
INSERT INTO cart_item (account_id, isbn, quantity) VALUES
    (2, '9780345539434', 2),
    (2, '9781501121470', 1);
