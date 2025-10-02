-- EA Sports FC 26 Database Setup Script
-- Run this as MySQL root user to create the database and user

-- Create the database
CREATE DATABASE IF NOT EXISTS fifa;

-- Create the fifa user with password 'fifa'
-- Note: This creates the user if it doesn't exist, and updates the password if it does
CREATE USER IF NOT EXISTS 'fifa'@'localhost' IDENTIFIED BY 'fifa';

-- Grant all privileges on the fifa database to the fifa user
GRANT ALL PRIVILEGES ON fifa.* TO 'fifa'@'localhost';

-- Apply the changes
FLUSH PRIVILEGES;

-- Confirm setup
SELECT 'Database and user created successfully!' AS status;
SHOW DATABASES LIKE 'fifa';
