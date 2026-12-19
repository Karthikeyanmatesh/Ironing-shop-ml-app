CREATE DATABASE iron_shop_db;

-- Step 2: Select database
USE iron_shop_db;

-- Step 3: Create customers table
CREATE TABLE customers (
    customer_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    phone VARCHAR(15) UNIQUE NOT NULL,
    email VARCHAR(100) UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Step 4: Check customers table
DESCRIBE customers;

-- Step 5: Create Customer table
CREATE TABLE employees (
    employee_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    phone VARCHAR(15) UNIQUE NOT NULL,
    email VARCHAR(100) UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    employee_code VARCHAR(20) UNIQUE NOT NULL,
    qr_code VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
DESCRIBE employees;


-- Step 6: Connect customers and employees
CREATE TABLE customer_employee (
    customer_id INT PRIMARY KEY,
    employee_id INT NOT NULL,
    connected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id),

    FOREIGN KEY (employee_id)
        REFERENCES employees(employee_id)
);
DESCRIBE customer_employee;


-- Step 7: Create orders table
CREATE TABLE orders (
    order_id INT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT NOT NULL,
    employee_id INT NOT NULL,

    service_type VARCHAR(30) NOT NULL,
    order_date DATE NOT NULL,
    order_time TIME NOT NULL,

    order_status VARCHAR(20) DEFAULT 'Received',

    estimated_ready_time DATETIME,
    actual_completed_time DATETIME,

    total_cost DECIMAL(10,2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id),

    FOREIGN KEY (employee_id)
        REFERENCES employees(employee_id)
);
DESCRIBE orders;


-- Step 8: Store clothing details for each order
CREATE TABLE order_items (
    order_item_id INT AUTO_INCREMENT PRIMARY KEY,
    order_id INT NOT NULL,
    item_name VARCHAR(100) NOT NULL,
    item_category VARCHAR(30) NOT NULL,
    quantity INT NOT NULL,

    FOREIGN KEY (order_id)
        REFERENCES orders(order_id)
);
DESCRIBE order_items;


-- Step 9: Store payment details
CREATE TABLE payments (
    payment_id INT AUTO_INCREMENT PRIMARY KEY,
    order_id INT NOT NULL,
    customer_id INT NOT NULL,

    amount DECIMAL(10,2) NOT NULL,
    payment_method VARCHAR(30),
    payment_status VARCHAR(20) DEFAULT 'Pending',

    transaction_id VARCHAR(100) UNIQUE,
    paid_at TIMESTAMP NULL DEFAULT NULL,

    FOREIGN KEY (order_id)
        REFERENCES orders(order_id),

    FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);
DESCRIBE payments;

SHOW TABLES;

-- Step 10: Per-employee service prices (used by the app; missing from the
-- original script). Safe to run if the table already exists.
CREATE TABLE IF NOT EXISTS service_prices (
    price_id INT AUTO_INCREMENT PRIMARY KEY,
    employee_id INT NOT NULL,
    item_name VARCHAR(100) NOT NULL,
    service_type VARCHAR(30) NOT NULL,
    price DECIMAL(10,2) NOT NULL,

    FOREIGN KEY (employee_id)
        REFERENCES employees(employee_id)
);
