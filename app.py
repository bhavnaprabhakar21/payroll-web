from flask import Flask, render_template, request, redirect, url_for, flash
import pymysql
import os
from dotenv import load_dotenv
import datetime
import calendar # <-- 1. ADD THIS IMPORT

load_dotenv()
app = Flask(__name__)
app.secret_key = os.getenv('FLASK_SECRET_KEY', 'a_very_secure_default_secret_key')


def get_db():
    conn = pymysql.connect(
        host=os.getenv('DB_HOST'),
        user=os.getenv('DB_USER'),
        password=os.getenv('DB_PASSWORD'),
        database=os.getenv('DB_NAME'),
        cursorclass=pymysql.cursors.DictCursor
    )
    return conn

@app.route('/')
def index():
    conn = get_db()
    cursor = conn.cursor()
    
    # ... (all your existing query logic) ...
    search_query = request.args.get('search', '')
    department_filter = request.args.get('department', '')
    
    query = "SELECT * FROM employees WHERE 1=1"
    params = []
    
    if search_query:
        query += " AND (name LIKE %s OR position LIKE %s)"
        search_pattern = f"%{search_query}%"
        params.extend([search_pattern, search_pattern])
        
    if department_filter:
        query += " AND department = %s"
        params.append(department_filter)
        
    cursor.execute(query, tuple(params))
    employees = cursor.fetchall()
    
    cursor.execute("SELECT DISTINCT department FROM employees ORDER BY department")
    departments = [row['department'] for row in cursor.fetchall() if row['department']]

    cursor.execute('SELECT SUM(salary) AS total_payroll FROM employees')
    total_payroll = cursor.fetchone()['total_payroll'] or 0.0

    cursor.execute('SELECT COUNT(id) AS employee_count FROM employees')
    employee_count = cursor.fetchone()['employee_count'] or 0
    
    cursor.execute('SELECT AVG(salary) AS avg_salary FROM employees')
    avg_salary = cursor.fetchone()['avg_salary'] or 0.0
    
    cursor.close()
    conn.close()
    
    now = datetime.datetime.now()
    current_month = now.month
    current_year = now.year
    
    # --- 2. ADD THIS LINE ---
    # (calendar.month_name[0] is an empty string, so we start from index 1)
    month_names = list(calendar.month_name)[1:] 
    
    return render_template(
        'index.html', 
        employees=employees, 
        total_payroll=total_payroll,
        employee_count=employee_count,
        avg_salary=avg_salary,
        departments=departments,
        search_query=search_query,
        department_filter=department_filter,
        current_month=current_month,
        current_year=current_year,
        month_names=month_names # <-- 3. PASS THE NEW LIST
    )

# --- (All other routes remain exactly the same) ---
@app.route('/run-payroll', methods=['POST'])
# ... (no changes) ...
def run_payroll():
    try:
        pay_month = int(request.form['month'])
        pay_year = int(request.form['year'])
        
        conn = get_db()
        cursor = conn.cursor()

        # 1. Get all employees
        cursor.execute("SELECT * FROM employees")
        employees = cursor.fetchall()
        
        if not employees:
            flash("No employees found in the system.", "warning")
            return redirect(url_for('index'))

        payslips_to_insert = []
        for emp in employees:
            # 2. Calculate monthly figures from annual data
            gross_monthly = emp['salary'] / 12
            pf_monthly = emp['provident_fund'] / 12
            prof_tax_monthly = emp['professional_tax'] / 12
            # Calculate TDS based on the monthly gross
            tds_monthly = (gross_monthly * (emp['tds_percentage'] / 100))
            
            # Calculate net pay
            net_pay = gross_monthly - pf_monthly - prof_tax_monthly - tds_monthly
            
            # Add to our list for bulk insert
            payslips_to_insert.append((
                emp['id'], pay_month, pay_year,
                gross_monthly, pf_monthly, prof_tax_monthly, tds_monthly, net_pay
            ))

        # 3. Insert all payslips in a single, fast operation
        query = """
        INSERT INTO payslips 
        (employee_id, pay_month, pay_year, gross_salary_monthly, pf_deducted_monthly, 
         prof_tax_monthly, tds_deducted_monthly, net_pay_monthly)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """
        
        cursor.executemany(query, payslips_to_insert)
        conn.commit()
        
        flash(f"Successfully ran payroll for {pay_month}/{pay_year} for {len(payslips_to_insert)} employees.", "success")

    except pymysql.err.IntegrityError:
        # This triggers if our UNIQUE KEY constraint fails
        conn.rollback()
        flash(f"Payroll for {pay_month}/{pay_year} has already been run. No changes were made.", "error")
    except Exception as e:
        conn.rollback()
        flash(f"An error occurred: {e}", "error")
    finally:
        if 'conn' in locals() and conn:
            conn.close()

    # Redirect to the new payslips history page
    return redirect(url_for('show_payslips'))


@app.route('/payslips')
# ... (no changes) ...
def show_payslips():
    conn = get_db()
    cursor = conn.cursor()
    
    # Query to get all payslips, joining with employee name
    query = """
    SELECT p.*, e.name, e.position
    FROM payslips p
    JOIN employees e ON p.employee_id = e.id
    ORDER BY p.pay_year DESC, p.pay_month DESC, e.name
    """
    cursor.execute(query)
    payslips = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('payslips.html', payslips=payslips)


@app.route('/add', methods=['POST'])
# ... (no changes) ...
def add_employee():
    # (No changes to this function)
    if request.method == 'POST':
        name = request.form['name']
        position = request.form['position']
        department = request.form['department']
        salary = request.form['salary']
        provident_fund = request.form['provident_fund']
        professional_tax = request.form['professional_tax']
        tds_percentage = request.form['tds_percentage']
        
        conn = get_db()
        cursor = conn.cursor()
        
        query = """
        INSERT INTO employees 
        (name, position, department, salary, provident_fund, professional_tax, tds_percentage) 
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        """
        cursor.execute(query, (name, position, department, salary, provident_fund, professional_tax, tds_percentage))
        
        conn.commit()
        cursor.close()
        conn.close()
    
    return redirect(url_for('index'))

@app.route('/edit/<int:id>', methods=['GET'])
# ... (no changes) ...
def show_edit_form(id):
    # (No changes to this function)
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM employees WHERE id = %s', (id,))
    employee = cursor.fetchone()
    cursor.close()
    conn.close()
    
    if employee is None:
        return "Employee not found", 404
        
    return render_template('edit.html', employee=employee)

@app.route('/update/<int:id>', methods=['POST'])
# ... (no changes) ...
def update_employee(id):
    # (No changes to this function)
    if request.method == 'POST':
        name = request.form['name']
        position = request.form['position']
        department = request.form['department']
        salary = request.form['salary']
        provident_fund = request.form['provident_fund']
        professional_tax = request.form['professional_tax']
        tds_percentage = request.form['tds_percentage']
        
        conn = get_db()
        cursor = conn.cursor()
        
        query = """
        UPDATE employees 
        SET name = %s, position = %s, department = %s, salary = %s, 
            provident_fund = %s, professional_tax = %s, tds_percentage = %s
        WHERE id = %s
        """
        cursor.execute(query, (name, position, department, salary, provident_fund, professional_tax, tds_percentage, id))
        
        conn.commit()
        cursor.close()
        conn.close()
    
    return redirect(url_for('index'))

@app.route('/delete/<int:id>')
# ... (no changes) ...
def delete_employee(id):
    # (No changes to this function)
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM employees WHERE id = %s', (id,))
    conn.commit()
    cursor.close()
    conn.close()
    
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(debug=True)

