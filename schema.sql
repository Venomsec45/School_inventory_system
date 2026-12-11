-- School supply inventory system schema

CREATE TABLE supplier (
    supplier_id VARCHAR(40) PRIMARY KEY,
    supplier_name VARCHAR(45) NOT NULL
);

CREATE TABLE manufacturer (
    manufacturer_id INT AUTO_INCREMENT PRIMARY KEY,
    manufacturer VARCHAR(45) NOT NULL
);

CREATE TABLE category (
    category_id VARCHAR(25) PRIMARY KEY,
    category VARCHAR(45) NOT NULL
);

-- Added: item_stock.item_id had no table to point to. Without this,
-- an inventory system can track quantity/price but not what the item is.
-- supplier/manufacturer/category live here, not on item_stock, because
-- they describe the item itself, not a single stock movement (3NF).
CREATE TABLE item (
    item_id INT AUTO_INCREMENT PRIMARY KEY,
    item_name VARCHAR(100) NOT NULL,
    description VARCHAR(255),
    supplier_id VARCHAR(40) NOT NULL,
    manufacturer_id INT NOT NULL,
    category_id VARCHAR(25) NOT NULL,
    CONSTRAINT fk_item_supplier
        FOREIGN KEY (supplier_id) REFERENCES supplier (supplier_id)
        ON DELETE RESTRICT,
    CONSTRAINT fk_item_manufacturer
        FOREIGN KEY (manufacturer_id) REFERENCES manufacturer (manufacturer_id)
        ON DELETE RESTRICT,
    CONSTRAINT fk_item_category
        FOREIGN KEY (category_id) REFERENCES category (category_id)
        ON DELETE RESTRICT,
    INDEX idx_item_name (item_name)
);

CREATE TABLE users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(45) NOT NULL UNIQUE,
    email VARCHAR(255),
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(45) NOT NULL DEFAULT 'employee',
    birthday DATE,
    session_id VARCHAR(64),
    expires_at DATETIME,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_username (username),
    INDEX idx_email (email)
);

CREATE TABLE item_stock (
    id INT AUTO_INCREMENT PRIMARY KEY,
    item_id INT NOT NULL,
    price DECIMAL(10, 2) NOT NULL,
    quantity INT NOT NULL DEFAULT 0,
    reason ENUM('restock', 'sale', 'damaged', 'return', 'adjustment') NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_item_stock_item
        FOREIGN KEY (item_id) REFERENCES item (item_id)
        ON DELETE CASCADE,
    INDEX idx_item_stock_item_created (item_id, created_at)
);
