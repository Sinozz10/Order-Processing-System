-- Order Processing System (Online Bookstore)
-- database/trigger_tests.sql        test cases for Phase 6 (Testing)
--
-- Run it on a database that has just been rebuilt, because the numbers
-- below assume the sample data exactly as seed.sql leaves it:
--
--     ./scripts/reset-db.sh
--     mysql --table order_processing < database/trigger_tests.sql
--
-- Sections 1, 4, 5 and 6 are commented out on purpose. Each of them is
-- supposed to fail, and the mysql client stops at the first error, so run
-- them one at a time by uncommenting the block you want. The expected
-- error is always ERROR 1644 (45000) with the message shown.
--
-- Everything that is left active runs top to bottom and prints the values
-- noted beside each query.

-- 1. Values that the triggers must refuse ------------------------------
--
-- a) new book with negative stock
--      EXPECT 1644  "Stock quantity cannot be negative"
-- INSERT INTO book (isbn, title, publisher_id, category_id,
--                   publication_year, price, stock_qty, threshold)
-- VALUES ('9999999999999', 'Bad Book', 1, 1, 2020, 10.00, -5, 5);
--
-- b) new book with a negative threshold
--      EXPECT 1644  "Stock threshold cannot be negative"
-- INSERT INTO book (isbn, title, publisher_id, category_id,
--                   publication_year, price, stock_qty, threshold)
-- VALUES ('9999999999999', 'Bad Book', 1, 1, 2020, 10.00, 5, -1);
--
-- c) driving an existing book's stock below zero
--      EXPECT 1644  "Insufficient stock: quantity cannot become negative"
-- UPDATE book SET stock_qty = -1 WHERE isbn = '9780078022159';
-- SELECT stock_qty FROM book WHERE isbn = '9780078022159';   -- still 10


-- 2. Automatic replenishment -------------------------------------------

SELECT '2a. stock 10, threshold 10, one copy sold: one order, quantity 50' AS test;
UPDATE book SET stock_qty = stock_qty - 1 WHERE isbn = '9780078022159';
SELECT stock_qty FROM book WHERE isbn = '9780078022159';          -- 9
SELECT order_id, quantity, status
  FROM publisher_order WHERE isbn = '9780078022159';              -- one Pending row, 50

SELECT '2b. same book sold again while already short: still one order' AS test;
UPDATE book SET stock_qty = stock_qty - 1 WHERE isbn = '9780078022159';
SELECT COUNT(*) AS orders_for_book
  FROM publisher_order WHERE isbn = '9780078022159';              -- 1

SELECT '2c. crossing while a Pending order is already waiting: no duplicate' AS test;
UPDATE book SET stock_qty = stock_qty - 3 WHERE isbn = '9780133970777';
SELECT stock_qty FROM book WHERE isbn = '9780133970777';          -- 9
SELECT COUNT(*) AS pending_for_book
  FROM publisher_order
 WHERE isbn = '9780133970777' AND status = 'Pending';             -- 1, the seeded one

SELECT '2d. threshold 0 means never reorder' AS test;
UPDATE book SET threshold = 0 WHERE isbn = '9780345539434';
UPDATE book SET stock_qty = 0 WHERE isbn = '9780345539434';
SELECT COUNT(*) AS orders_created
  FROM publisher_order WHERE isbn = '9780345539434';              -- 0

SELECT '2e. raising the threshold above current stock also reorders' AS test;
UPDATE book SET threshold = 20 WHERE isbn = '9780060931803';      -- stock 16
SELECT COUNT(*) AS orders_created
  FROM publisher_order WHERE isbn = '9780060931803';              -- 1

SELECT '2f. one UPDATE touching two books is judged row by row' AS test;
UPDATE book SET stock_qty = stock_qty - 2
 WHERE isbn IN ('9780199299027', '9780691166285');                -- 11->9 crosses, 15->13 does not
SELECT isbn, status FROM publisher_order
 WHERE isbn IN ('9780199299027', '9780691166285');                -- only ...9027


-- 3. Confirming a publisher order --------------------------------------

SELECT '3a. confirming adds the ordered quantity, once' AS test;
SELECT stock_qty AS before_confirm FROM book WHERE isbn = '9780078022159';   -- 8
UPDATE publisher_order SET status = 'Confirmed'
 WHERE isbn = '9780078022159' AND status = 'Pending';
SELECT stock_qty AS after_confirm FROM book WHERE isbn = '9780078022159';    -- 58
SELECT COUNT(*) AS pending_left
  FROM publisher_order
 WHERE isbn = '9780078022159' AND status = 'Pending';                       -- 0

SELECT '3b. a Pending order can still be edited, and the edit is what arrives' AS test;
UPDATE publisher_order SET quantity = 60 WHERE order_id = 4;      -- book ...0163, stock 0
UPDATE publisher_order SET status = 'Confirmed' WHERE order_id = 4;
SELECT stock_qty FROM book WHERE isbn = '9780553380163';          -- 60


-- 4. A confirmed order is final ----------------------------------------
--    Run after section 3, where order 7 was confirmed.
--    All three EXPECT 1644
--    "This publisher order is already confirmed and cannot be changed"
--
-- UPDATE publisher_order SET status   = 'Confirmed' WHERE order_id = 7;  -- twice
-- UPDATE publisher_order SET status   = 'Pending'   WHERE order_id = 7;  -- revert
-- UPDATE publisher_order SET quantity = 99          WHERE order_id = 7;  -- edit
-- SELECT stock_qty FROM book WHERE isbn = '9780078022159';   -- still 58


-- 5. A new book never triggers an order --------------------------------
--
-- INSERT INTO book (isbn, title, publisher_id, category_id,
--                   publication_year, price, stock_qty, threshold)
-- VALUES ('9999999999999', 'Out Of Stock On Arrival', 1, 1, 2020, 10.00, 0, 5);
-- SELECT COUNT(*) AS orders FROM publisher_order
--  WHERE isbn = '9999999999999';                              -- 0
-- DELETE FROM book WHERE isbn = '9999999999999';


-- 6. An over-sized checkout leaves nothing behind -----------------------
--    The UPDATE fails, so the whole transaction rolls back: no sale row,
--    no sale items, and the stock is untouched.
--    EXPECT 1644 "Insufficient stock: quantity cannot become negative"
--
-- SELECT COUNT(*) AS sales_before FROM sale;                   -- 14
-- START TRANSACTION;
--   INSERT INTO sale (account_id, card_last4) VALUES (4, '4111');
--   INSERT INTO sale_item (sale_id, isbn, quantity, unit_price)
--   VALUES (LAST_INSERT_ID(), '9780195176155', 99, 52.00);
--   UPDATE book SET stock_qty = stock_qty - 99 WHERE isbn = '9780195176155';
-- COMMIT;
-- ROLLBACK;
-- SELECT stock_qty FROM book WHERE isbn = '9780195176155';     -- still 7
-- SELECT COUNT(*) AS sales_after FROM sale;                    -- still 14


-- 7. The chain a demo should show --------------------------------------
--    Reset the database first, then run this section on its own.
--
-- INSERT INTO cart_item (account_id, isbn, quantity) VALUES (3, '9780078022159', 2);
-- START TRANSACTION;
--   INSERT INTO sale (account_id, card_last4) VALUES (3, '4242');
--   SET @sid = LAST_INSERT_ID();
--   INSERT INTO sale_item (sale_id, isbn, quantity, unit_price)
--     SELECT @sid, ci.isbn, ci.quantity, b.price
--       FROM cart_item ci JOIN book b ON b.isbn = ci.isbn
--      WHERE ci.account_id = 3;
--   UPDATE book b JOIN cart_item ci ON ci.isbn = b.isbn AND ci.account_id = 3
--      SET b.stock_qty = b.stock_qty - ci.quantity;
--   DELETE FROM cart_item WHERE account_id = 3;
-- COMMIT;
-- SELECT stock_qty FROM book WHERE isbn = '9780078022159';     -- 8
-- SELECT order_id, quantity, status FROM publisher_order
--  WHERE isbn = '9780078022159';                               -- Pending, 50
-- UPDATE publisher_order SET status = 'Confirmed'
--  WHERE isbn = '9780078022159' AND status = 'Pending';
-- SELECT stock_qty FROM book WHERE isbn = '9780078022159';     -- 58