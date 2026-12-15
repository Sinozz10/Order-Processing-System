DELIMITER $$

-- Example of a trigger that prevents negative stock quantity for books

CREATE TRIGGER before_insert_book
BEFORE UPDATE ON book
FOR EACH ROW
BEGIN
    IF NEW.stock_qty < 0 THEN
        SIGNAL SQLSTATE '45000' -- this is used to throw a custom error for a sql op 
            SET MESSAGE_TEXT = 'Book stock quantity cannot be negative';
    END IF;
END$$

DELIMITER ;
