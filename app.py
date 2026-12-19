from flask import Flask, render_template, request, redirect, session, flash, url_for
from werkzeug.security import generate_password_hash, check_password_hash
from database import get_connection
import uuid
import qrcode
from datetime import timedelta
import os
from pathlib import Path
import sys
from datetime import datetime, timedelta

app = Flask(__name__)


app.secret_key = os.getenv("SECRET_KEY")
if not app.secret_key:
    raise RuntimeError("SECRET_KEY is missing. Add it to your .env file.")
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=7)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

app.config["BASE_URL"] = os.getenv(
    "IRON_SHOP_BASE_URL",
    "http://127.0.0.1:5000"
)


# Payment mode: "demo" simulates an online gateway (no real money moves).
# Set IRON_SHOP_PAYMENT_MODE to another value only after a real gateway
# (e.g. Razorpay) has been wired into the checkout routes below.
# Extra hours added on top of the ML ready-time prediction. The model was
# trained on hands-on processing time only, so washing/drying time is added
# here. Change these numbers to match how your shop works.
EXTRA_SERVICE_HOURS = {
    "Iron": 0,
    "Wash": 24,
    "Wash+Iron": 24,
}

app.config["PAYMENT_MODE"] = os.getenv("IRON_SHOP_PAYMENT_MODE", "demo")


def message_page(title, message, kind="info", links=None, status=200):
    """Friendly result page with navigation (replaces bare text responses)."""
    return (
        render_template(
            "message.html",
            title=title,
            message=message,
            kind=kind,
            links=links or [{"url": "/", "label": "Back to home"}],
        ),
        status,
    )


import importlib.util

# Import Model 1: Ready-Time Prediction
ready_model_path = (
    Path(__file__).resolve().parent / "Estimation of Ready time" / "src" / "predict.py"
)

ready_spec = importlib.util.spec_from_file_location(
    "ready_prediction", ready_model_path
)
ready_module = importlib.util.module_from_spec(ready_spec)
ready_spec.loader.exec_module(ready_module)

predict_ready_time = ready_module.predict_ready_time


# Import Model 2: Workload Prediction
workload_model_path = (
    Path(__file__).resolve().parent / "Workload Prediction Model" / "src" / "predict.py"
)

workload_spec = importlib.util.spec_from_file_location(
    "workload_prediction", workload_model_path
)
workload_module = importlib.util.module_from_spec(workload_spec)
workload_spec.loader.exec_module(workload_module)

predict_workload = workload_module.predict_workload

@app.route("/")
def home():

    if "customer_id" in session:
        return redirect("/customer/dashboard")

    if "employee_id" in session:
        return redirect("/employee/orders")

    return render_template("welcome.html")


@app.route("/customer/dashboard")
def customer_dashboard():

    if "customer_id" not in session:
        return redirect("/customer/login")

    customer_id = session["customer_id"]

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT customer_id, name, phone, email
            FROM customers
            WHERE customer_id = %s
        """, (customer_id,))

        customer = cursor.fetchone()

        cursor.execute("""
            SELECT e.name
            FROM customer_employee ce
            JOIN employees e ON ce.employee_id = e.employee_id
            WHERE ce.customer_id = %s
        """, (customer_id,))
        connected_employee = cursor.fetchone()

        cursor.execute("""
            SELECT COUNT(*) AS unpaid
            FROM payments
            WHERE customer_id = %s AND payment_status = 'Pending'
        """, (customer_id,))
        pending_payments = cursor.fetchone()["unpaid"]

    finally:
        cursor.close()
        connection.close()

    if not customer:
        session.clear()
        return redirect("/customer/login")

    return render_template(
        "customer_dashboard.html",
        customer=customer,
        connected_employee=connected_employee,
        pending_payments=pending_payments,
    )

@app.route("/customer/order")
def customer_order():

    if "customer_id" not in session:
        return redirect("/customer/login")

    customer_id = session["customer_id"]

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT
                e.employee_id,
                e.name,
                e.employee_code
            FROM customer_employee ce
            JOIN employees e
                ON ce.employee_id = e.employee_id
            WHERE ce.customer_id = %s
        """, (customer_id,))

        connected_employee = cursor.fetchone()

        prices = []

        if connected_employee:
            employee_id = connected_employee["employee_id"]

            cursor.execute("""
                SELECT item_name, service_type, price
                FROM service_prices
                WHERE employee_id = %s
                ORDER BY item_name, service_type
            """, (employee_id,))

            prices = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "customer_order.html",
        prices=prices,
        connected_employee=connected_employee
    )


@app.route("/customer/register", methods=["GET", "POST"])
def customer_register():

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        email = request.form.get("email", "").strip() or None
        password = request.form.get("password", "")

        # Validate input
        if not name or not phone or not password:
            flash("Please fill in all required fields.")
            return redirect("/customer/register")

        if len(password) < 8:
            flash("Password must contain at least 8 characters.")
            return redirect("/customer/register")

        password_hash = generate_password_hash(password)

        connection = get_connection()
        cursor = connection.cursor()

        try:
            cursor.execute(
                """
                INSERT INTO customers
                (name, phone, email, password_hash)
                VALUES (%s, %s, %s, %s)
            """,
                (name, phone, email, password_hash),
            )

            connection.commit()

            flash("Registration successful! Please log in.")
            return redirect("/customer/login")

        except Exception as e:
            connection.rollback()

            if "Duplicate entry" in str(e):
                flash("Phone number or email already registered.")
                return redirect("/customer/register")

            raise

        finally:
            cursor.close()
            connection.close()

    return render_template("customer_register.html")


@app.route("/customer/login", methods=["GET", "POST"])
def customer_login():

    if request.method == "POST":
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")

        connection = get_connection()
        cursor = connection.cursor(dictionary=True)

        try:
            cursor.execute(
                """
                SELECT customer_id, name, password_hash
                FROM customers
                WHERE phone = %s
            """,
                (phone,),
            )

            customer = cursor.fetchone()

            if customer and check_password_hash(customer["password_hash"], password):

                # Preserve employee code if customer came through QR
                pending_employee_code = session.get("pending_employee_code")

                session.clear()

                session["customer_id"] = customer["customer_id"]
                session["customer_name"] = customer["name"]

                # Make session permanent
                session.permanent = True

                # Restore pending employee code
                if pending_employee_code:
                    session["pending_employee_code"] = pending_employee_code
                    return redirect(
                        f"/employee/connect/{pending_employee_code}"
                    )

                return redirect("/customer/dashboard")

            flash("Invalid phone number or password.")
            return redirect("/customer/login")

        finally:
            cursor.close()
            connection.close()

    return render_template("customer_login.html")


@app.route("/employee/login", methods=["GET", "POST"])
def employee_login():

    if request.method == "POST":

        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")

        connection = get_connection()
        cursor = connection.cursor(dictionary=True)

        try:
            cursor.execute(
                """
                SELECT employee_id, name, password_hash
                FROM employees
                WHERE phone = %s
            """,
                (phone,),
            )

            employee = cursor.fetchone()

            if employee and check_password_hash(employee["password_hash"], password):

                session.clear()
                session["employee_id"] = employee["employee_id"]
                session["employee_name"] = employee["name"]

                return redirect("/employee/orders")

            flash("Invalid phone number or password.")
            return redirect("/employee/login")

        finally:
            cursor.close()
            connection.close()

    return render_template("employee_login.html")


@app.route("/employee/register", methods=["GET", "POST"])
def employee_register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")

        if not name or not phone or not password:
            flash("Please fill in all required fields.")
            return redirect("/employee/register")

        if len(password) < 8:
            flash("Password must contain at least 8 characters.")
            return redirect("/employee/register")

        password_hash = generate_password_hash(password)

        # Generate a unique employee code
        employee_code = "EMP" + uuid.uuid4().hex[:8].upper()

        connection = get_connection()
        cursor = connection.cursor()

        try:
            cursor.execute(
                """
                INSERT INTO employees
                (name, phone, password_hash, employee_code)
                VALUES (%s, %s, %s, %s)
            """,
                (name, phone, password_hash, employee_code),
            )

            # Get the newly registered employee ID
            employee_id = cursor.lastrowid

            
            # Generate employee connection URL
            connection_url = (
                f"{app.config['BASE_URL']}/employee/connect/{employee_code}"
            )

            # Generate QR code using connection URL
            qr = qrcode.make(connection_url)

            # Create QR code directory if it doesn't exist
            qr_folder = os.path.join("static", "qrcodes")
            os.makedirs(qr_folder, exist_ok=True)

            # Save QR code image
            qr_filename = f"{employee_code}.png"
            qr_path = os.path.join(qr_folder, qr_filename)

            qr.save(qr_path)
            cursor.execute(
                """
                UPDATE employees
                SET qr_code = %s
                WHERE employee_id = %s
            """,
                (qr_path.replace("\\", "/"), employee_id),
            )

            # Default prices for the new employee
            default_prices = [
                ("Shirt", "Iron", 9.00),
                ("Shirt", "Wash", 10.00),
                ("Shirt", "Wash+Iron", 20.00),
                ("Pant", "Iron", 10.00),
                ("Pant", "Wash", 10.00),
                ("Pant", "Wash+Iron", 20.00),
                ("T-shirt", "Iron", 7.00),
                ("T-shirt", "Wash", 9.00),
                ("T-shirt", "Wash+Iron", 19.00),
                ("Saree", "Iron", 25.00),
                ("Saree", "Wash", 40.00),
                ("Saree", "Wash+Iron", 75.00),
                ("Bedsheet", "Iron", 31.00),
                ("Bedsheet", "Wash", 50.00),
                ("Bedsheet", "Wash+Iron", 70.00),
                ("Blanket", "Iron", 35.00),
                ("Blanket", "Wash", 50.00),
                ("Blanket", "Wash+Iron", 70.00),
            ]

            # Insert default prices for this employee
            cursor.executemany(
                """
                INSERT INTO service_prices
                (employee_id, item_name, service_type, price)
                VALUES (%s, %s, %s, %s)
            """,
                [
                    (employee_id, item, service, price)
                    for item, service, price in default_prices
                ],
            )

            # Commit employee and prices together
            connection.commit()

            print("Employee registered successfully!")
            print("Employee ID:", employee_id)
            print("Employee Code:", employee_code)

            flash("Employee registration successful! Please log in.")
            return redirect("/employee/login")

        except Exception as e:
            connection.rollback()

            print("EMPLOYEE REGISTRATION ERROR:", repr(e))

            if "Duplicate entry" in str(e):
                flash("This phone number or employee code is already registered.")
                return redirect("/employee/register")

            flash("Registration failed. Please check the server error.")
            return redirect("/employee/register")
        finally:
            cursor.close()
            connection.close()

    return render_template("employee_register.html")


@app.route("/employee/connect/<employee_code>")
def connect_employee(employee_code):

    # Check customer login
    if "customer_id" not in session:
        session["pending_employee_code"] = employee_code
        return redirect("/customer/login")

    customer_id = session["customer_id"]

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT employee_id, name, employee_code
            FROM employees
            WHERE employee_code = %s
        """, (employee_code,))

        employee = cursor.fetchone()

    finally:
        cursor.close()
        connection.close()

    if not employee:
        return message_page(
            "Employee not found",
            "We couldn't find an employee with that code. Check it and try again.",
            "error",
            [{"url": "/customer/connect-employee", "label": "Try again"},
             {"url": "/customer/dashboard", "label": "Back to dashboard"}],
            404,
        )

    return render_template(
        "connect_employee.html",
        employee=employee
    )


@app.route("/customer/connect-employee", methods=["GET", "POST"])
def customer_connect_employee():

    if "customer_id" not in session:
        return redirect("/customer/login")

    if request.method == "POST":

        employee_code = request.form.get(
            "employee_code", ""
        ).strip().upper()

        if not employee_code:
            flash("Please enter an employee code.")
            return redirect("/customer/connect-employee")

        return redirect(
            f"/employee/connect/{employee_code}"
        )

    return render_template("customer_connect_employee.html")


@app.route("/employee/connect/<employee_code>/confirm", methods=["POST"])
def confirm_employee_connection(employee_code):

    # Check customer login
    if "customer_id" not in session:
        return redirect("/customer/login")

    customer_id = session["customer_id"]

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        # Find employee
        cursor.execute("""
            SELECT employee_id, name
            FROM employees
            WHERE employee_code = %s
        """, (employee_code,))

        employee = cursor.fetchone()

        if not employee:
            return message_page(
                "Employee not found",
                "We couldn't find an employee with that code. Check it and try again.",
                "error",
                [{"url": "/customer/connect-employee", "label": "Try again"},
                 {"url": "/customer/dashboard", "label": "Back to dashboard"}],
                404,
            )

        employee_id = employee["employee_id"]

        # Check existing customer connection
        cursor.execute("""
            SELECT employee_id
            FROM customer_employee
            WHERE customer_id = %s
        """, (customer_id,))

        existing_connection = cursor.fetchone()

        if existing_connection:
            if existing_connection["employee_id"] == employee_id:
                return message_page(
                    "Already connected",
                    f"You are already connected with {employee['name']}.",
                    "success", [{"url": "/customer/dashboard", "label": "Go to dashboard"}, {"url": "/customer/order", "label": "Place an order"}])

            return message_page(
                "Already connected to another shop",
                "Your account is linked to a different employee, so it can't be linked to a second one.",
                "error", [{"url": "/customer/dashboard", "label": "Go to dashboard"}, {"url": "/customer/order", "label": "Place an order"}])

        # Save new connection
        cursor.execute("""
            INSERT INTO customer_employee
            (customer_id, employee_id)
            VALUES (%s, %s)
        """, (customer_id, employee_id))

        connection.commit()

        return message_page(
            "Connected",
            f"You are now connected with {employee['name']}.",
            "success", [{"url": "/customer/dashboard", "label": "Go to dashboard"}, {"url": "/customer/order", "label": "Place an order"}])

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()


@app.route("/employee/logout")
def employee_logout():
    session.clear()
    flash("You have been logged out successfully.")
    return redirect("/employee/login")


@app.route("/customer/logout")
def customer_logout():
    session.clear()
    flash("You have been logged out successfully.")
    return redirect("/customer/login")


@app.route("/db-test")
def db_test():
    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute("SHOW TABLES")
        tables = cursor.fetchall()

        return {
            "message": "Database connected successfully!",
            "tables": [table[0] for table in tables],
        }
    finally:
        cursor.close()
        connection.close()



@app.route("/my-orders")
def my_orders():

    # Check whether the customer is logged in
    if "customer_id" not in session:
        return redirect("/customer/login")

    # Get the logged-in customer's ID
    customer_id = session["customer_id"]

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                o.order_id,
                o.service_type,
                o.order_status,
                o.estimated_ready_time,
                COALESCE(SUM(oi.quantity), 0) AS total_clothes,
                p.amount AS payment_amount,
                p.payment_status,
                p.payment_method,
                p.paid_at

            FROM orders o

            LEFT JOIN order_items oi
                ON o.order_id = oi.order_id

            LEFT JOIN payments p
                ON o.order_id = p.order_id

            WHERE o.customer_id = %s

            GROUP BY
                o.order_id,
                o.service_type,
                o.order_status,
                o.estimated_ready_time,
                p.amount,
                p.payment_status,
                p.payment_method,
                p.paid_at

            ORDER BY o.order_id DESC
            """,
            (customer_id,),
        )

        orders = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template("my_orders.html", orders=orders)



@app.route("/predict-ready-time", methods=["POST"])
def predict_ready_time_route():
    # Check whether the customer is logged in
    if "customer_id" not in session:
        return redirect("/customer/login")

    customer_id = session["customer_id"]
    # Receive clothing quantities from the form
    shirts = int(request.form["shirts"])
    pants = int(request.form["pants"])
    tshirts = int(request.form["tshirts"])
    sarees = int(request.form["sarees"])
    bedsheets = int(request.form["bedsheets"])
    blankets = int(request.form["blankets"])

    # Calculate total clothes
    no_of_clothes = shirts + pants + tshirts + sarees + bedsheets + blankets

    # Validate minimum order quantity
    if no_of_clothes < 2:
        flash("Please select at least 2 clothes to place an order.", "error")
        return redirect(url_for("customer_order"))

    # Number of heavy items (bedsheets + blankets). The ready-time model was
    # trained on this count (0-7), not on a yes/no flag.
    heavy_item = bedsheets + blankets

    service_type = request.form["service_type"]

    # Get the current day and hour
    now = datetime.now()
    order_hour = now.hour
    day_of_week = now.strftime("%A")

    # Retrieve current pending workload from MySQL
    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute("""
            SELECT
                COALESCE(SUM(oi.quantity), 0),
                COUNT(DISTINCT o.order_id)
            FROM orders o
            LEFT JOIN order_items oi ON o.order_id = oi.order_id
            WHERE o.order_status IN ('Received', 'Processing')
        """)

        pending_clothes, pending_order = cursor.fetchone()
    finally:
        cursor.close()
        connection.close()

    # Call the saved ML model
    predicted_hours = predict_ready_time(
        order_hour=order_hour,
        no_of_clothes=no_of_clothes,
        heavy_item=heavy_item,
        pending_clothes=pending_clothes,
        pending_order=pending_order,
        service_type=service_type,
        day_of_week=day_of_week,
    )

    # Add washing/drying time that the model does not know about
    predicted_hours += EXTRA_SERVICE_HOURS.get(service_type, 0)

    # Convert predicted duration into an estimated ready timestamp
    estimated_ready_time = now + timedelta(hours=predicted_hours)

    # Find the customer's connected employee
    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            SELECT employee_id
            FROM customer_employee
            WHERE customer_id = %s
        """,
            (customer_id,),
        )

        result = cursor.fetchone()

        if result is None:
            return message_page(
                "Connect to a shop first",
                "You need to connect with an employee before placing an order.",
                "error",
                [{"url": "/customer/connect-employee", "label": "Connect employee"},
                 {"url": "/customer/dashboard", "label": "Back to dashboard"}],
                400,
            )

        employee_id = result[0]

        # Clothing details
        items = [
            ("Shirt", "Normal", shirts),
            ("Pant", "Normal", pants),
            ("T-Shirt", "Normal", tshirts),
            ("Saree", "Normal", sarees),
            ("Bedsheet", "Heavy", bedsheets),
            ("Blanket", "Heavy", blankets),
        ]

        cursor.execute(
            """
            SELECT item_name, price
            FROM service_prices
            WHERE service_type = %s
            AND employee_id = %s
        """,
            (service_type, employee_id),
        )

        price_rows = cursor.fetchall()

        # Create a dictionary of item prices
        prices = {item_name.lower(): float(price) for item_name, price in price_rows}

        # Calculate total order cost
        total_cost = 0

        for item_name, category, quantity in items:
            if quantity > 0:
                price = prices.get(item_name.lower())

                if price is None:
                    return message_page(
                        "Price not available",
                        f"Your shop hasn't set a price for {item_name} ({service_type}) yet.",
                        "error",
                        [{"url": "/customer/order", "label": "Back to order"}],
                        400,
                    )

                total_cost += price * quantity

        # Save the main order with total cost
        cursor.execute(
            """
            INSERT INTO orders (
                customer_id,
                employee_id,
                service_type,
                order_date,
                order_time,
                estimated_ready_time,
                total_cost
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                customer_id,
                employee_id,
                service_type,
                now.date(),
                now.time(),
                estimated_ready_time,
                total_cost,
            ),
        )

        # Get the newly created order ID
        order_id = cursor.lastrowid
        # Create a pending payment record for this order
        cursor.execute("""
            INSERT INTO payments
            (order_id, customer_id, amount, payment_status)
            VALUES (%s, %s, %s, %s)
        """, (
            order_id,
            customer_id,
            total_cost,
            "Pending"
        ))

        for item_name, category, quantity in items:
            if quantity > 0:
                cursor.execute(
                    """
                    INSERT INTO order_items (
                        order_id,
                        item_name,
                        item_category,
                        quantity
                    )
                    VALUES (%s, %s, %s, %s)
                """,
                    (order_id, item_name, category, quantity),
                )

        # Save both the order and its clothing items
        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "prediction_result.html",
        order_id=order_id,
        total_clothes=no_of_clothes,
        predicted_hours=round(predicted_hours, 2),
        estimated_ready_time=estimated_ready_time.strftime("%d-%m-%Y %I:%M %p"),
        total_cost=total_cost,
    )




@app.route("/employee/orders")
def employee_orders():

    if "employee_id" not in session:
        return redirect("/employee/login")

    employee_id = session["employee_id"]

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        # 1. Dashboard Statistics
        cursor.execute("""
            SELECT
                (
                    SELECT COUNT(*)
                    FROM orders
                    WHERE employee_id = %s
                      AND DATE(order_date) = CURDATE()
                ) AS todays_orders,

                (
                    SELECT COUNT(*)
                    FROM orders
                    WHERE employee_id = %s
                ) AS total_orders,

                (
                    SELECT COUNT(*)
                    FROM orders
                    WHERE employee_id = %s
                      AND order_status IN ('Received', 'Processing')
                ) AS pending_orders,

                (
                    SELECT COUNT(*)
                    FROM orders
                    WHERE employee_id = %s
                      AND order_status = 'Completed'
                ) AS completed_orders,

                (
                    SELECT COALESCE(SUM(p.amount), 0)
                    FROM payments p
                    INNER JOIN orders o ON p.order_id = o.order_id
                    WHERE o.employee_id = %s
                      AND p.payment_status = 'Paid'
                      AND DATE(p.paid_at) = CURDATE()
                ) AS todays_revenue,

                (
                    SELECT COALESCE(SUM(p.amount), 0)
                    FROM payments p
                    INNER JOIN orders o ON p.order_id = o.order_id
                    WHERE o.employee_id = %s
                      AND p.payment_status = 'Paid'
                ) AS total_revenue,

                (
                    SELECT COUNT(*)
                    FROM payments p
                    INNER JOIN orders o ON p.order_id = o.order_id
                    WHERE o.employee_id = %s
                      AND p.payment_status = 'Pending'
                ) AS pending_payments
        """, (
            employee_id,
            employee_id,
            employee_id,
            employee_id,
            employee_id,
            employee_id,
            employee_id
        ))

        dashboard_stats = cursor.fetchone()

        # 2. Fetch Incoming Orders
        cursor.execute("""
            SELECT
                o.order_id,
                o.customer_id,
                c.name AS customer_name,
                c.phone AS customer_phone,
                o.service_type,
                o.total_cost,
                o.order_date,
                o.estimated_ready_time,
                o.order_status,
                SUM(oi.quantity) AS total_clothes,
                p.payment_status,
                p.payment_method

            FROM orders o

            LEFT JOIN customers c
                ON o.customer_id = c.customer_id

            LEFT JOIN order_items oi
                ON o.order_id = oi.order_id

            LEFT JOIN payments p
                ON o.order_id = p.order_id

            WHERE o.employee_id = %s

            GROUP BY
                o.order_id,
                o.customer_id,
                c.name,
                c.phone,
                o.service_type,
                o.total_cost,
                o.order_date,
                o.order_time,
                o.order_status,
                o.estimated_ready_time,
                p.payment_status,
                p.payment_method

            ORDER BY o.order_id DESC
        """, (employee_id,))

        orders = cursor.fetchall()

        # 3. Fetch Employee Profile
        cursor.execute("""
            SELECT
                name,
                phone,
                email,
                employee_code,
                qr_code
            FROM employees
            WHERE employee_id = %s
        """, (employee_id,))

        employee = cursor.fetchone()

    finally:
        cursor.close()
        connection.close()

    return render_template(
    "employee_orders.html",
    orders=orders,
    dashboard_stats=dashboard_stats,
    employee=employee
    )


@app.route("/employee/customers")
def employee_customers():

    if "employee_id" not in session:
        return redirect("/employee/login")

    employee_id = session["employee_id"]

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        # Every customer connected to this employee, with order summary
        cursor.execute("""
            SELECT
                c.customer_id,
                c.name,
                c.phone,
                ce.connected_at,
                COUNT(o.order_id) AS total_orders,
                COALESCE(SUM(o.total_cost), 0) AS total_value,
                MAX(o.order_date) AS last_order_date,
                COALESCE(SUM(
                    CASE WHEN p.payment_status = 'Pending' THEN 1 ELSE 0 END
                ), 0) AS unpaid_orders
            FROM customer_employee ce
            JOIN customers c
                ON ce.customer_id = c.customer_id
            LEFT JOIN orders o
                ON o.customer_id = c.customer_id
               AND o.employee_id = ce.employee_id
            LEFT JOIN payments p
                ON p.order_id = o.order_id
            WHERE ce.employee_id = %s
            GROUP BY
                c.customer_id,
                c.name,
                c.phone,
                ce.connected_at
            ORDER BY last_order_date DESC, c.name
        """, (employee_id,))

        customers = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template("employee_customers.html", customers=customers)


@app.route("/employee/update-status/<int:order_id>", methods=["POST"])
def update_order_status(order_id):

    if "employee_id" not in session:
        return redirect("/employee/login")

    employee_id = session["employee_id"]
    new_status = request.form.get("order_status")

    allowed_statuses = ["Received", "Processing", "Completed"]

    if new_status not in allowed_statuses:
        return "Invalid order status", 400

    connection = get_connection()
    cursor = connection.cursor()

    try:
        if new_status == "Completed":
            cursor.execute(
                """
                UPDATE orders
                SET order_status = %s,
                    actual_completed_time = NOW()
                WHERE order_id = %s
                  AND employee_id = %s
                """,
                (new_status, order_id, employee_id),
            )
        else:
            cursor.execute(
                """
                UPDATE orders
                SET order_status = %s
                WHERE order_id = %s
                  AND employee_id = %s
                """,
                (new_status, order_id, employee_id),
            )

        if cursor.rowcount == 0:
            connection.rollback()
            return "Order not found or no change was made", 404

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()

    return redirect("/employee/orders")


@app.route("/employee/update-payment/<int:order_id>", methods=["POST"])
def update_payment(order_id):

    # Check employee login
    if "employee_id" not in session:
        return redirect("/employee/login")

    employee_id = session["employee_id"]

    payment_method = request.form.get("payment_method")

    if payment_method not in ["Cash", "UPI", "Card"]:
        return "Invalid payment method", 400

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        # Verify that the order belongs to this employee
        # and has been completed
        cursor.execute("""
            SELECT o.order_id
            FROM orders o
            WHERE o.order_id = %s
              AND o.employee_id = %s
              AND o.order_status = 'Completed'
        """, (order_id, employee_id))

        order = cursor.fetchone()

        if not order:
            return "Order not found or not completed.", 400

        # Update payment only if it is still pending
        cursor.execute("""
            UPDATE payments
            SET payment_method = %s,
                payment_status = 'Paid',
                paid_at = CURRENT_TIMESTAMP
            WHERE order_id = %s
              AND payment_status = 'Pending'
        """, (payment_method, order_id))

        if cursor.rowcount == 0:
            connection.rollback()
            return "Payment is already completed or payment record is missing.", 400

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()

    return redirect("/employee/orders")


@app.route("/employee/manage-prices")
def manage_prices():

    # Check whether the employee is logged in
    if "employee_id" not in session:
        return redirect("/employee/login")

    employee_id = session["employee_id"]

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT item_name, service_type, price
            FROM service_prices
            WHERE employee_id = %s
            ORDER BY item_name, service_type
        """,
            (employee_id,),
        )

        prices = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template("manage_prices.html", prices=prices)


@app.route("/employee/update-prices", methods=["POST"])
def update_prices():

    # Check whether the employee is logged in
    if "employee_id" not in session:
        return redirect("/employee/login")

    employee_id = session["employee_id"]

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT price_id, item_name, service_type
            FROM service_prices
            WHERE employee_id = %s
        """,
            (employee_id,),
        )

        prices = cursor.fetchall()

        for item in prices:
            field_name = f"price_{item['item_name']}_{item['service_type']}"
            new_price = request.form.get(field_name)

            if new_price is None:
                return "Missing price value", 400

            new_price = float(new_price)

            if new_price < 0:
                return "Price cannot be negative", 400

            cursor.execute(
                """
                UPDATE service_prices
                SET price = %s
                WHERE price_id = %s AND employee_id = %s
            """,
                (new_price, item["price_id"], employee_id),
            )

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()

    return redirect("/employee/manage-prices")



@app.route("/employee/workload")
def employee_workload():

    # Check whether the employee is logged in
    if "employee_id" not in session:
        return redirect("/employee/login")

    # Get logged-in employee ID
    employee_id = session["employee_id"]

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        # Get today's workload statistics
        cursor.execute("""
            SELECT
                COUNT(*) AS total_orders,

                COALESCE((
                    SELECT SUM(oi.quantity)
                    FROM order_items oi
                    INNER JOIN orders o2
                        ON oi.order_id = o2.order_id
                    WHERE o2.employee_id = %s
                      AND DATE(o2.order_date) = CURDATE()
                ), 0) AS total_clothes,

                COALESCE(SUM(
                    CASE
                        WHEN o.order_status IN ('Received', 'Processing')
                        THEN 1 ELSE 0
                    END
                ), 0) AS pending_orders,

                COALESCE(SUM(o.total_cost), 0) AS total_revenue

            FROM orders o

            WHERE o.employee_id = %s
              AND DATE(o.order_date) = CURDATE()
        """, (employee_id, employee_id))

        stats = cursor.fetchone()

    finally:
        cursor.close()
        connection.close()

    # Predict tomorrow's workload
    today = datetime.now()
    tomorrow = today + timedelta(days=1)

    if stats["total_orders"] == 0:
        predicted_workload = 0
    else:
        predicted_workload = predict_workload(
            day=tomorrow.strftime("%A"),
            festival=0,
            orders=stats["total_orders"],
            clothes=stats["total_clothes"],
            pending=stats["pending_orders"],
            revenue=float(stats["total_revenue"])
        )

    return render_template(
        "employee_workload.html",
        stats=stats,
        predicted_workload=predicted_workload,
        tomorrow=tomorrow.strftime("%d-%m-%Y")
    )



# ----------------------------------------------------------------------
# Customer payments
#
# Flow: Pay now -> choose method -> (UPI/Card) checkout -> receipt
#       Cash   -> recorded as the customer's choice; the employee confirms
#                 it with "Mark paid" when the money is received.
# In "demo" mode the checkout page simulates a gateway. To go live, replace
# the body of customer_checkout() with a call to the real gateway (create the
# gateway order on GET, verify the signature/webhook before marking Paid).
# ----------------------------------------------------------------------

PAY_ONLINE_METHODS = ("UPI", "Card")


def _get_customer_payment(cursor, order_id, customer_id):
    """Return the order + payment row only if it belongs to this customer."""
    cursor.execute(
        """
        SELECT
            o.order_id,
            o.service_type,
            o.order_status,
            p.amount,
            p.payment_status,
            p.payment_method,
            p.transaction_id,
            p.paid_at,
            COALESCE((
                SELECT SUM(oi.quantity)
                FROM order_items oi
                WHERE oi.order_id = o.order_id
            ), 0) AS total_clothes
        FROM orders o
        JOIN payments p ON p.order_id = o.order_id
        WHERE o.order_id = %s
          AND o.customer_id = %s
        """,
        (order_id, customer_id),
    )
    return cursor.fetchone()


def _payment_not_found():
    return message_page(
        "Order not found",
        "We couldn't find that order on your account.",
        "error",
        [{"url": "/my-orders", "label": "Back to my orders"}],
        404,
    )


@app.route("/customer/pay/<int:order_id>", methods=["GET", "POST"])
def customer_pay(order_id):

    if "customer_id" not in session:
        return redirect("/customer/login")

    customer_id = session["customer_id"]
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        order = _get_customer_payment(cursor, order_id, customer_id)

        if not order:
            return _payment_not_found()

        if order["payment_status"] == "Paid":
            return redirect(f"/customer/receipt/{order_id}")

        if request.method == "POST":
            method = request.form.get("payment_method")

            if method not in ("Cash",) + PAY_ONLINE_METHODS:
                flash("Please choose a payment method.", "error")
                return redirect(f"/customer/pay/{order_id}")

            cursor.execute(
                """
                UPDATE payments
                SET payment_method = %s
                WHERE order_id = %s
                  AND customer_id = %s
                  AND payment_status = 'Pending'
                """,
                (method, order_id, customer_id),
            )
            connection.commit()

            if method == "Cash":
                flash(
                    f"Order #{order_id}: pay cash at the shop when you collect your clothes."
                )
                return redirect("/my-orders")

            return redirect(f"/customer/pay/{order_id}/checkout")

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "pay.html",
        order=order,
        demo_mode=app.config["PAYMENT_MODE"] == "demo",
    )


@app.route("/customer/pay/<int:order_id>/checkout", methods=["GET", "POST"])
def customer_checkout(order_id):

    if "customer_id" not in session:
        return redirect("/customer/login")

    customer_id = session["customer_id"]
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        order = _get_customer_payment(cursor, order_id, customer_id)

        if not order:
            return _payment_not_found()

        if order["payment_status"] == "Paid":
            return redirect(f"/customer/receipt/{order_id}")

        if order["payment_method"] not in PAY_ONLINE_METHODS:
            return redirect(f"/customer/pay/{order_id}")

        if request.method == "POST":

            if request.form.get("result") != "success":
                flash("Payment cancelled. Your order is still unpaid.", "error")
                return redirect("/my-orders")

            # DEMO GATEWAY: replace this block with real gateway verification.
            transaction_id = "DEMO-" + uuid.uuid4().hex[:12].upper()

            cursor.execute(
                """
                UPDATE payments
                SET payment_status = 'Paid',
                    transaction_id = %s,
                    paid_at = CURRENT_TIMESTAMP
                WHERE order_id = %s
                  AND customer_id = %s
                  AND payment_status = 'Pending'
                """,
                (transaction_id, order_id, customer_id),
            )
            connection.commit()

            return redirect(f"/customer/receipt/{order_id}?paid=1")

    finally:
        cursor.close()
        connection.close()

    return render_template("checkout.html", order=order)


@app.route("/customer/receipt/<int:order_id>")
def customer_receipt(order_id):

    if "customer_id" not in session:
        return redirect("/customer/login")

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        order = _get_customer_payment(cursor, order_id, session["customer_id"])
    finally:
        cursor.close()
        connection.close()

    if not order:
        return _payment_not_found()

    if order["payment_status"] != "Paid":
        return redirect(f"/customer/pay/{order_id}")

    return render_template(
        "receipt.html",
        order=order,
        just_paid=request.args.get("paid") == "1",
    )


if __name__ == "__main__":
    app.run(debug=True)
