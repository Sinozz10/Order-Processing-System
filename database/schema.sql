CREATE TABLE publisher (
    publisher_id INT AUTO_INCREMENT PRIMARY KEY,
    name         VARCHAR(150) NOT NULL UNIQUE,
    address      VARCHAR(255) NOT NULL,
    phone        VARCHAR(20)  NOT NULL,
    CONSTRAINT chk_publisher_phone CHECK (
        CHAR_LENGTH(phone) BETWEEN 7 AND 20
        AND phone REGEXP '^\\+?(\\([0-9]+\\)|[0-9]+)([ -]?(\\([0-9]+\\)|[0-9]+))*$'
        AND CHAR_LENGTH(REGEXP_REPLACE(phone, '[^0-9]', '')) BETWEEN 7 AND 15
    ),
    CONSTRAINT chk_publisher_name CHECK (TRIM(name) <> ''),
    CONSTRAINT chk_publisher_address CHECK (TRIM(address) <> '')
);

CREATE TABLE category (
    category_id TINYINT PRIMARY KEY,
    name        VARCHAR(20) NOT NULL UNIQUE,
    CONSTRAINT chk_category_name CHECK (name IN ('Science','Art','Religion','History','Geography'))
);

CREATE TABLE author (
    author_id INT AUTO_INCREMENT PRIMARY KEY,
    name      VARCHAR(150) NOT NULL,
    INDEX idx_author_name (name),
    CONSTRAINT chk_author_name CHECK (TRIM(name) <> '')
);

CREATE TABLE book (
    isbn             CHAR(13)      PRIMARY KEY,
    title            VARCHAR(255)  NOT NULL,
    publisher_id     INT           NOT NULL,
    category_id      TINYINT       NOT NULL,
    publication_year SMALLINT      NOT NULL,
    price            DECIMAL(10,2) NOT NULL,
    stock_qty        INT           NOT NULL DEFAULT 0,
    threshold        INT           NOT NULL DEFAULT 0,
    CONSTRAINT chk_book_isbn      CHECK (isbn REGEXP '^[0-9]{13}$'),
    CONSTRAINT chk_book_price     CHECK (price > 0),
    CONSTRAINT chk_book_stock     CHECK (stock_qty >= 0),
    CONSTRAINT chk_book_threshold CHECK (threshold >= 0),
    CONSTRAINT chk_book_year      CHECK (publication_year BETWEEN 1450 AND 2100),
    CONSTRAINT fk_book_publisher  FOREIGN KEY (publisher_id) REFERENCES publisher(publisher_id),
    CONSTRAINT fk_book_category   FOREIGN KEY (category_id)  REFERENCES category(category_id),
    CONSTRAINT chk_book_title CHECK (TRIM(title) <> ''),
    INDEX idx_book_title (title)
);

CREATE TABLE book_author (
    isbn      CHAR(13) NOT NULL,
    author_id INT      NOT NULL,
    PRIMARY KEY (isbn, author_id),
    CONSTRAINT fk_ba_book   FOREIGN KEY (isbn)      REFERENCES book(isbn)       ON DELETE CASCADE,
    CONSTRAINT fk_ba_author FOREIGN KEY (author_id) REFERENCES author(author_id)
);

CREATE TABLE account (
    account_id       INT AUTO_INCREMENT PRIMARY KEY,
    username         VARCHAR(50)  NOT NULL UNIQUE,
    password_hash    VARCHAR(255) NOT NULL,
    first_name       VARCHAR(50)  NOT NULL,
    last_name        VARCHAR(50)  NOT NULL,
    email            VARCHAR(100) NOT NULL UNIQUE,
    phone            VARCHAR(20),
    shipping_address VARCHAR(255),
    role             ENUM('customer','admin') NOT NULL DEFAULT 'customer',
    CONSTRAINT chk_account_email CHECK (email REGEXP '^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}$'),
    CONSTRAINT chk_account_customer_info CHECK (
        role = 'admin' OR (
            phone IS NOT NULL AND 
            shipping_address IS NOT NULL AND
            TRIM(shipping_address) <> ''
        )
    ),
    CONSTRAINT chk_account_phone CHECK (
        phone IS NULL OR (
            CHAR_LENGTH(phone) BETWEEN 7 AND 20
            AND phone REGEXP '^\\+?(\\([0-9]+\\)|[0-9]+)([ -]?(\\([0-9]+\\)|[0-9]+))*$'
            AND CHAR_LENGTH(REGEXP_REPLACE(phone, '[^0-9]', '')) BETWEEN 7 AND 15
        )
    ),
    CONSTRAINT chk_account_first_name CHECK (TRIM(first_name) <> ''),
    CONSTRAINT chk_account_last_name CHECK (TRIM(last_name) <> ''),
    CONSTRAINT chk_account_username CHECK (TRIM(username) <> '')
);

-- One cart per customer, so the cart is just its items.
CREATE TABLE cart_item (
    account_id INT      NOT NULL,
    isbn       CHAR(13) NOT NULL,
    quantity   INT      NOT NULL,
    PRIMARY KEY (account_id, isbn),
    CONSTRAINT chk_cart_qty CHECK (quantity > 0),
    CONSTRAINT fk_cart_account FOREIGN KEY (account_id) REFERENCES account(account_id) ON DELETE CASCADE,
    CONSTRAINT fk_cart_book    FOREIGN KEY (isbn)       REFERENCES book(isbn)
);

CREATE TABLE sale (
    sale_id    INT AUTO_INCREMENT PRIMARY KEY,
    account_id INT      NOT NULL,
    sale_date  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    card_last4 CHAR(4)  NOT NULL,
    CONSTRAINT chk_sale_card CHECK (card_last4 REGEXP '^[0-9]{4}$'),
    CONSTRAINT fk_sale_account FOREIGN KEY (account_id) REFERENCES account(account_id),
    INDEX idx_sale_date (sale_date)
);

CREATE TABLE sale_item (
    sale_id    INT           NOT NULL,
    isbn       CHAR(13)      NOT NULL,
    quantity   INT           NOT NULL,
    unit_price DECIMAL(10,2) NOT NULL,
    PRIMARY KEY (sale_id, isbn),
    CONSTRAINT chk_si_qty   CHECK (quantity > 0),
    CONSTRAINT chk_si_price CHECK (unit_price > 0),
    CONSTRAINT fk_si_sale FOREIGN KEY (sale_id) REFERENCES sale(sale_id) ON DELETE CASCADE,
    CONSTRAINT fk_si_book FOREIGN KEY (isbn)    REFERENCES book(isbn)
);

CREATE TABLE publisher_order (
    order_id   INT AUTO_INCREMENT PRIMARY KEY,
    isbn       CHAR(13) NOT NULL,
    quantity   INT      NOT NULL,
    order_date DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status     ENUM('Pending','Confirmed') NOT NULL DEFAULT 'Pending',
    CONSTRAINT chk_po_qty CHECK (quantity > 0),
    CONSTRAINT fk_po_book FOREIGN KEY (isbn) REFERENCES book(isbn),
    INDEX idx_po_status (status)
);