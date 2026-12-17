DROP TRIGGER IF EXISTS before_insert_book;
DROP TRIGGER IF EXISTS trg_book_before_insert;
DROP TRIGGER IF EXISTS trg_book_before_update;
DROP TRIGGER IF EXISTS trg_book_after_update;
DROP TRIGGER IF EXISTS trg_publisher_order_before_update;
DROP TRIGGER IF EXISTS trg_publisher_order_after_update;

DELIMITER $$

CREATE TRIGGER trg_book_before_insert
BEFORE INSERT ON book
FOR EACH ROW
BEGIN
    IF NEW.stock_qty < 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Stock quantity cannot be negative';
    END IF;

    IF NEW.threshold < 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Stock threshold cannot be negative';
    END IF;
END$$

CREATE TRIGGER trg_book_before_update
BEFORE UPDATE ON book
FOR EACH ROW
BEGIN
    IF NEW.stock_qty < 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Insufficient stock: quantity cannot become negative';
    END IF;

    IF NEW.threshold < 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Stock threshold cannot be negative';
    END IF;
END$$

CREATE TRIGGER trg_book_after_update
AFTER UPDATE ON book
FOR EACH ROW
BEGIN
    DECLARE v_pending INT DEFAULT 0;

    IF OLD.stock_qty >= OLD.threshold
       AND NEW.stock_qty < NEW.threshold
       AND NEW.threshold > 0
    THEN
        SELECT COUNT(*) INTO v_pending
        FROM publisher_order
        WHERE isbn = NEW.isbn
          AND status = 'Pending';

        IF v_pending = 0 THEN
            INSERT INTO publisher_order (isbn, quantity, status)
            VALUES (NEW.isbn, 50, 'Pending');          -- REORDER_QTY
        END IF;
    END IF;
END$$

CREATE TRIGGER trg_publisher_order_before_update
BEFORE UPDATE ON publisher_order
FOR EACH ROW
BEGIN
    IF OLD.status = 'Confirmed' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'This publisher order is already confirmed and cannot be changed';
    END IF;
END$$

CREATE TRIGGER trg_publisher_order_after_update
AFTER UPDATE ON publisher_order
FOR EACH ROW
BEGIN
    IF OLD.status = 'Pending' AND NEW.status = 'Confirmed' THEN
        UPDATE book
        SET stock_qty = stock_qty + NEW.quantity
        WHERE isbn = NEW.isbn;
    END IF;
END$$

DELIMITER ;
