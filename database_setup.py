import pymysql
import os
from dotenv import load_dotenv

load_dotenv()

try:
    conn = pymysql.connect(
        host=os.getenv('DB_HOST'),
        user=os.getenv('DB_USER'),
        password=os.getenv('DB_PASSWORD')
    )
    cursor = conn.cursor()

    db_name = os.getenv('DB_NAME')
    cursor.execute(f"CREATE DATABASE IF NOT EXISTS {db_name}")
    conn.select_db(db_name)

    # --- Create 'employees' table (from last step) ---
    print("Ensuring 'employees' table exists...")
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS employees (
        id INTEGER PRIMARY KEY AUTO_INCREMENT,
        name TEXT NOT NULL,
        position TEXT NOT NULL,
        department TEXT NOT NULL,
        salary REAL NOT NULL,
        provident_fund REAL DEFAULT 0.0,
        professional_tax REAL DEFAULT 0.0,
        tds_percentage REAL DEFAULT 5.0
    )
    ''')

    # --- NEW: Create 'payslips' table ---
    print("Ensuring 'payslips' table exists...")
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS payslips (
        id INTEGER PRIMARY KEY AUTO_INCREMENT,
        employee_id INTEGER NOT NULL,
        pay_month INTEGER NOT NULL,
        pay_year INTEGER NOT NULL,
        gross_salary_monthly REAL NOT NULL,
        pf_deducted_monthly REAL NOT NULL,
        prof_tax_monthly REAL NOT NULL,
        tds_deducted_monthly REAL NOT NULL,
        net_pay_monthly REAL NOT NULL,
        run_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        
        -- Foreign key to link to the employees table
        FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE,
        
        -- Unique key to prevent duplicate payroll runs
        UNIQUE KEY unique_payslip (employee_id, pay_month, pay_year)
    )
    ''')
    
    print("All tables ensured successfully.")

except pymysql.Error as e:
    print(f"An error occurred: {e}")

finally:
    if 'conn' in locals() and conn:
        conn.close()
        print("MySQL connection closed.")

print("Database setup script finished.")

