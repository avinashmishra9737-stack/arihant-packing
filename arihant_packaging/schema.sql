-- ARIHANT PACKAGING
-- Create the database first in pgAdmin:
-- CREATE DATABASE arihant_packaging_db;
--
-- Then run this file inside that database.

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(80) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'admin'
        CHECK (role IN ('admin', 'viewer')),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS box_types (
    id SERIAL PRIMARY KEY,
    name VARCHAR(120) UNIQUE NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS production (
    id SERIAL PRIMARY KEY,
    production_date DATE NOT NULL,
    box_type_id INTEGER NOT NULL REFERENCES box_types(id) ON DELETE RESTRICT,
    auto_planted BIGINT NOT NULL CHECK (auto_planted >= 0),
    auto_waste BIGINT NOT NULL DEFAULT 0 CHECK (auto_waste >= 0),
    auto_missing BIGINT NOT NULL DEFAULT 0 CHECK (auto_missing >= 0),
    printed BIGINT NOT NULL DEFAULT 0 CHECK (printed >= 0),
    print_waste BIGINT NOT NULL DEFAULT 0 CHECK (print_waste >= 0),
    print_missing BIGINT NOT NULL DEFAULT 0 CHECK (print_missing >= 0),
    glued BIGINT NOT NULL DEFAULT 0 CHECK (glued >= 0),
    glue_waste BIGINT NOT NULL DEFAULT 0 CHECK (glue_waste >= 0),
    glue_missing BIGINT NOT NULL DEFAULT 0 CHECK (glue_missing >= 0),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS dispatch (
    id SERIAL PRIMARY KEY,
    dispatch_date DATE NOT NULL,
    box_type_id INTEGER NOT NULL REFERENCES box_types(id) ON DELETE RESTRICT,
    opening_balance BIGINT NOT NULL CHECK (opening_balance >= 0),
    new_production BIGINT NOT NULL CHECK (new_production >= 0),
    available_quantity BIGINT NOT NULL CHECK (available_quantity >= 0),
    dispatched_quantity BIGINT NOT NULL CHECK (dispatched_quantity >= 0),
    closing_balance BIGINT NOT NULL CHECK (closing_balance >= 0),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_production_date ON production(production_date);
CREATE INDEX IF NOT EXISTS idx_production_box ON production(box_type_id);
CREATE INDEX IF NOT EXISTS idx_dispatch_date ON dispatch(dispatch_date);
CREATE INDEX IF NOT EXISTS idx_dispatch_box ON dispatch(box_type_id);

INSERT INTO box_types (name) VALUES
('Carton A'), ('Carton B'), ('Shipping Box'), ('Custom Box')
ON CONFLICT (name) DO NOTHING;
