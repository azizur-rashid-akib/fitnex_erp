CREATE DATABASE IF NOT EXISTS fitnex_erp CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE fitnex_erp;

CREATE TABLE IF NOT EXISTS users (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(160) NOT NULL,
    username VARCHAR(80) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL,
    secret_pin_hash VARCHAR(255) NULL,
    salary_or_commission DECIMAL(12,2) NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_users_role CHECK (role IN ('Owner', 'Manager', 'Trainer'))
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS members (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    member_code VARCHAR(40) NOT NULL UNIQUE,
    qr_token VARCHAR(80) NOT NULL UNIQUE,
    full_name VARCHAR(160) NOT NULL,
    phone VARCHAR(30) NOT NULL,
    photo_path VARCHAR(255) NULL,
    package_months INT NOT NULL,
    monthly_fee DECIMAL(12,2) NOT NULL,
    start_date DATE NOT NULL,
    expiry_date DATE NOT NULL,
    status VARCHAR(20) NOT NULL,
    due_balance DECIMAL(12,2) NOT NULL DEFAULT 0,
    member_pin_hash VARCHAR(255) NOT NULL,
    issued_by_user_id INT UNSIGNED NOT NULL,
    assigned_trainer_id INT UNSIGNED NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_members_issuer FOREIGN KEY (issued_by_user_id) REFERENCES users(id) ON DELETE RESTRICT,
    CONSTRAINT fk_members_trainer FOREIGN KEY (assigned_trainer_id) REFERENCES users(id) ON DELETE SET NULL,
    CONSTRAINT chk_member_status CHECK (status IN ('Active', 'Expired', 'Frozen'))
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS freeze_logs (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    member_id INT UNSIGNED NOT NULL,
    approved_by_user_id INT UNSIGNED NOT NULL,
    reason VARCHAR(50) NOT NULL,
    freeze_days INT NOT NULL,
    freeze_start DATE NOT NULL,
    old_expiry_date DATE NOT NULL,
    new_expiry_date DATE NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_freeze_member FOREIGN KEY (member_id) REFERENCES members(id) ON DELETE RESTRICT,
    CONSTRAINT fk_freeze_approver FOREIGN KEY (approved_by_user_id) REFERENCES users(id) ON DELETE RESTRICT,
    CONSTRAINT chk_freeze_reason CHECK (reason IN ('Exam', 'Illness', 'Travel', 'Injury'))
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS fitness_records (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    member_id INT UNSIGNED NOT NULL,
    trainer_id INT UNSIGNED NOT NULL,
    weight_kg DECIMAL(6,2) NOT NULL,
    height_cm DECIMAL(6,2) NOT NULL,
    bmi DECIMAL(5,2) NOT NULL,
    chest_in DECIMAL(6,2) NULL,
    waist_in DECIMAL(6,2) NULL,
    arms_in DECIMAL(6,2) NULL,
    workout_plan TEXT NOT NULL,
    diet_chart TEXT NOT NULL,
    recorded_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_fitness_member FOREIGN KEY (member_id) REFERENCES members(id) ON DELETE CASCADE,
    CONSTRAINT fk_fitness_trainer FOREIGN KEY (trainer_id) REFERENCES users(id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS supplements (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    item_name VARCHAR(160) NOT NULL UNIQUE,
    category VARCHAR(80) NOT NULL,
    unit_price DECIMAL(12,2) NOT NULL,
    stock_qty INT NOT NULL DEFAULT 0,
    low_stock_threshold INT NOT NULL DEFAULT 0
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS transactions (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    member_id INT UNSIGNED NULL,
    staff_id INT UNSIGNED NOT NULL,
    supplement_id INT UNSIGNED NULL,
    tx_type VARCHAR(30) NOT NULL,
    amount DECIMAL(12,2) NOT NULL,
    payment_mode VARCHAR(20) NOT NULL,
    notes TEXT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_tx_member FOREIGN KEY (member_id) REFERENCES members(id) ON DELETE RESTRICT,
    CONSTRAINT fk_tx_staff FOREIGN KEY (staff_id) REFERENCES users(id) ON DELETE RESTRICT,
    CONSTRAINT fk_tx_supplement FOREIGN KEY (supplement_id) REFERENCES supplements(id) ON DELETE RESTRICT,
    CONSTRAINT chk_tx_type CHECK (tx_type IN ('Admission', 'Renewal', 'POS_Cash', 'POS_Due', 'Due_Payment', 'Expense')),
    CONSTRAINT chk_payment_mode CHECK (payment_mode IN ('Cash', 'bKash', 'Card', 'Due'))
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS audit_logs (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    actor_user_id INT UNSIGNED NOT NULL,
    action_type VARCHAR(80) NOT NULL,
    target_entity VARCHAR(160) NOT NULL,
    details TEXT NOT NULL,
    timestamp DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_audit_actor FOREIGN KEY (actor_user_id) REFERENCES users(id) ON DELETE RESTRICT
) ENGINE=InnoDB;
