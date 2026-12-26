from datetime import date, datetime
from io import BytesIO
from functools import wraps
from pathlib import Path

from flask import (
    Flask, render_template, request, redirect, url_for,
    session, flash, send_file, abort
)
from werkzeug.security import generate_password_hash, check_password_hash
import psycopg2
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
)


from config import SECRET_KEY
from database import get_connection

app = Flask(__name__)
app.secret_key = SECRET_KEY
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024


def db_error_message(exc):
    if isinstance(exc, psycopg2.OperationalError):
        return "Database connection failed. Check PostgreSQL, database name, username and password."
    return "Something went wrong while processing the request."


def query_one(sql, params=()):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchone()
    finally:
        conn.close()


def query_all(sql, params=()):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()
    finally:
        conn.close()


def execute(sql, params=(), fetchone=False):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            result = cur.fetchone() if fetchone else None
        conn.commit()
        return result
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in as Admin first.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in as Admin first.", "warning")
            return redirect(url_for("login"))
        if session.get("role") != "admin":
            flash("Admin access is required for this action.", "danger")
            return redirect(url_for("dashboard"))
        return view(*args, **kwargs)
    return wrapped


def parse_nonnegative(name, label, required=True):
    raw = request.form.get(name, "").strip()
    if raw == "":
        if required:
            raise ValueError(f"{label} is required.")
        return 0
    try:
        value = int(raw)
    except ValueError:
        raise ValueError(f"{label} must be a whole number.")
    if value < 0:
        raise ValueError(f"{label} cannot be negative.")
    return value


def parse_date_field(name="date"):
    raw = request.form.get(name, "").strip()
    if not raw:
        raise ValueError("Date is required.")
    try:
        return datetime.strptime(raw, "%Y-%m-%d").date()
    except ValueError:
        raise ValueError("Please enter a valid date.")


def production_available(row):
    # Quantity that survives all three production stages.
    auto_available = row["auto_planted"] - row["auto_waste"] - row["auto_missing"]
    if row["printed"] + row["print_waste"] + row["print_missing"] > auto_available:
        return None
    print_available = row["printed"]
    glue_used = row["glued"] + row["glue_waste"] + row["glue_missing"]
    if glue_used > print_available:
        return None
    return row["glued"]


def get_cumulative_balance(box_type_id, before_date=None, exclude_dispatch_id=None):
    params = [box_type_id]
    sql = """
        SELECT COALESCE(SUM(glued), 0) AS production
        FROM production
        WHERE box_type_id = %s
    """
    if before_date:
        sql += " AND production_date <= %s"
        params.append(before_date)

    production = query_one(sql, tuple(params))["production"]

    dparams = [box_type_id]
    dsql = """
        SELECT COALESCE(SUM(dispatched_quantity), 0) AS dispatched
        FROM dispatch
        WHERE box_type_id = %s
    """
    if before_date:
        dsql += " AND dispatch_date <= %s"
        dparams.append(before_date)
    if exclude_dispatch_id:
        dsql += " AND id <> %s"
        dparams.append(exclude_dispatch_id)

    dispatched = query_one(dsql, tuple(dparams))["dispatched"]
    return max(0, int(production) - int(dispatched))


def get_box_balances():
    boxes = query_all("SELECT id, name FROM box_types ORDER BY name")
    result = []
    for box in boxes:
        balance = get_cumulative_balance(box["id"])
        result.append({"id": box["id"], "name": box["name"], "available": balance})
    return result


@app.context_processor
def inject_globals():
    try:
        box_count = query_one("SELECT COUNT(*) AS c FROM box_types")["c"]
    except Exception:
        box_count = 0
    return {
        "current_user": session.get("username"),
        "current_role": session.get("role"),
        "box_count": box_count,
        "today": date.today().isoformat(),
    }


@app.route("/")
def home():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return render_template("login.html", landing=True)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if not username or not password:
            flash("Username and password are required.", "danger")
            return render_template("login.html")

        try:
            user = query_one(
                "SELECT * FROM users WHERE username = %s", (username,)
            )
        except Exception as exc:
            flash(db_error_message(exc), "danger")
            return render_template("login.html")

        if not user or not check_password_hash(user["password_hash"], password):
            flash("Invalid username or password.", "danger")
            return render_template("login.html")

        session.clear()
        session["user_id"] = user["id"]
        session["username"] = user["username"]
        session["role"] = user["role"]
        flash("Login successful. Welcome to Arihant Packaging.", "success")
        return redirect(url_for("dashboard"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))


@app.route("/create-admin", methods=["GET", "POST"])
def create_admin():
    # Intentionally local/setup-only endpoint. Set ALLOW_ADMIN_SETUP=1 in environment
    # to enable it, then disable/remove it after creating the first account.
    import os
    if os.getenv("ALLOW_ADMIN_SETUP", "0") != "1":
        abort(404)

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        if not username or len(username) < 3:
            flash("Username must contain at least 3 characters.", "danger")
        elif len(password) < 8:
            flash("Password must contain at least 8 characters.", "danger")
        elif password != confirm:
            flash("Passwords do not match.", "danger")
        else:
            try:
                execute(
                    "INSERT INTO users (username, password_hash, role) VALUES (%s,%s,'admin')",
                    (username, generate_password_hash(password))
                )
                flash("Admin account created. Disable ALLOW_ADMIN_SETUP now.", "success")
                return redirect(url_for("login"))
            except psycopg2.errors.UniqueViolation:
                flash("That username already exists.", "danger")
            except Exception as exc:
                flash(db_error_message(exc), "danger")
    return render_template("create_admin.html")


@app.route("/dashboard")
@login_required
def dashboard():
    try:
        totals = query_one("""
            SELECT
                COALESCE(SUM(auto_planted),0) AS auto_planted,
                COALESCE(SUM(printed),0) AS printed,
                COALESCE(SUM(glued),0) AS glued,
                COALESCE(SUM(auto_waste + print_waste + glue_waste),0) AS waste,
                COALESCE(SUM(auto_missing + print_missing + glue_missing),0) AS missing
            FROM production
        """)
        dispatched = query_one(
            "SELECT COALESCE(SUM(dispatched_quantity),0) AS dispatched FROM dispatch"
        )["dispatched"]
        balances = get_box_balances()
        recent = query_all("""
            SELECT p.*, b.name AS box_name
            FROM production p
            JOIN box_types b ON b.id = p.box_type_id
            ORDER BY p.production_date DESC, p.id DESC
            LIMIT 8
        """)
        chart_rows = query_all("""
            SELECT production_date,
                   SUM(auto_planted) AS auto_planted,
                   SUM(printed) AS printed,
                   SUM(glued) AS glued
            FROM production
            GROUP BY production_date
            ORDER BY production_date DESC
            LIMIT 7
        """)
        chart_rows = list(reversed(chart_rows))
        efficiency = (
            (float(dispatched) / float(totals["auto_planted"]) * 100)
            if totals["auto_planted"] else 0
        )
        return render_template(
            "dashboard.html",
            totals=totals,
            dispatched=dispatched,
            balances=balances,
            recent=recent,
            chart_rows=chart_rows,
            efficiency=round(efficiency, 2),
        )
    except Exception as exc:
        flash(db_error_message(exc), "danger")
        return render_template("dashboard.html", totals={}, dispatched=0,
                               balances=[], recent=[], chart_rows=[], efficiency=0)

@app.route("/production", methods=["GET", "POST"])
@admin_required
def production():
    boxes = query_all("SELECT * FROM box_types ORDER BY name")

    edit_id = request.args.get("edit", type=int)

    edit_row = (
        query_one(
            "SELECT * FROM production WHERE id = %s",
            (edit_id,)
        )
        if edit_id
        else None
    )

    if request.method == "POST":
        try:
            prod_date = parse_date_field()

            box_id = int(request.form.get("box_type_id", "0"))

            if not query_one(
                "SELECT id FROM box_types WHERE id=%s",
                (box_id,)
            ):
                raise ValueError("Please select a valid box type.")

            values = {
                "auto_planted": parse_nonnegative(
                    "auto_planted", "Auto Planted"
                ),
                "auto_waste": parse_nonnegative(
                    "auto_waste", "Auto Plant Waste"
                ),
                "auto_missing": parse_nonnegative(
                    "auto_missing", "Auto Plant Missing"
                ),
                "printed": parse_nonnegative(
                    "printed", "Printed"
                ),
                "print_waste": parse_nonnegative(
                    "print_waste", "Printing Waste"
                ),
                "print_missing": parse_nonnegative(
                    "print_missing", "Printing Missing"
                ),
                "glued": parse_nonnegative(
                    "glued", "Glued"
                ),
                "glue_waste": parse_nonnegative(
                    "glue_waste", "Gluing Waste"
                ),
                "glue_missing": parse_nonnegative(
                    "glue_missing", "Gluing Missing"
                ),
            }

            # ---------------------------------
            # PRODUCTION STAGE VALIDATION
            # ---------------------------------

            # AUTO PLANT
            # Auto Planted - Auto Waste - Auto Missing
            # = Available for Printing

            auto_available = (
                values["auto_planted"]
                - values["auto_waste"]
                - values["auto_missing"]
            )

            if auto_available < 0:
                raise ValueError(
                    "Auto Plant waste and missing cannot exceed "
                    "Auto Planted quantity."
                )

            # ---------------------------------
            # PRINTING
            # ---------------------------------

            # Printed quantity cannot be greater
            # than Auto Plant available quantity.

            if values["printed"] > auto_available:
                raise ValueError(
                    f"Printed quantity cannot exceed Auto Plant "
                    f"available quantity ({auto_available})."
                )

            # Printed - Printing Waste - Printing Missing
            # = Available for Gluing

            printing_available = (
                values["printed"]
                - values["print_waste"]
                - values["print_missing"]
            )

            if printing_available < 0:
                raise ValueError(
                    "Printing waste and missing cannot exceed "
                    "Printed quantity."
                )

            # ---------------------------------
            # GLUING
            # ---------------------------------

            if values["glued"] > printing_available:
                raise ValueError(
                    f"Glued quantity cannot exceed Printing "
                    f"available quantity ({printing_available})."
                )

            # Glued - Gluing Waste - Gluing Missing
            # = Final Production Available for Dispatch

            gluing_available = (
                values["glued"]
                - values["glue_waste"]
                - values["glue_missing"]
            )

            if gluing_available < 0:
                raise ValueError(
                    "Gluing waste and missing cannot exceed "
                    "Glued quantity."
                )

            # ---------------------------------
            # UPDATE EXISTING RECORD
            # ---------------------------------

            if edit_id:
                execute(
                    """
                    UPDATE production SET
                        production_date=%s,
                        box_type_id=%s,
                        auto_planted=%s,
                        auto_waste=%s,
                        auto_missing=%s,
                        printed=%s,
                        print_waste=%s,
                        print_missing=%s,
                        glued=%s,
                        glue_waste=%s,
                        glue_missing=%s
                    WHERE id=%s
                    """,
                    (
                        prod_date,
                        box_id,
                        values["auto_planted"],
                        values["auto_waste"],
                        values["auto_missing"],
                        values["printed"],
                        values["print_waste"],
                        values["print_missing"],
                        values["glued"],
                        values["glue_waste"],
                        values["glue_missing"],
                        edit_id
                    )
                )

                flash(
                    "Production record updated successfully.",
                    "success"
                )

            # ---------------------------------
            # INSERT NEW RECORD
            # ---------------------------------

            else:
                execute(
                    """
                    INSERT INTO production (
                        production_date,
                        box_type_id,
                        auto_planted,
                        auto_waste,
                        auto_missing,
                        printed,
                        print_waste,
                        print_missing,
                        glued,
                        glue_waste,
                        glue_missing
                    )
                    VALUES (
                        %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s
                    )
                    """,
                    (
                        prod_date,
                        box_id,
                        values["auto_planted"],
                        values["auto_waste"],
                        values["auto_missing"],
                        values["printed"],
                        values["print_waste"],
                        values["print_missing"],
                        values["glued"],
                        values["glue_waste"],
                        values["glue_missing"]
                    )
                )

                flash(
                    "Production saved successfully.",
                    "success"
                )

            return redirect(url_for("production"))

        except (ValueError, TypeError) as exc:
            flash(str(exc), "danger")

        except Exception as exc:
            flash(db_error_message(exc), "danger")

    return render_template(
        "production.html",
        boxes=boxes,
        edit_row=edit_row
    )

@app.route("/production-history")
@login_required
def production_history():
    q = request.args.get("q", "").strip()
    from_date = request.args.get("from_date", "").strip()
    to_date = request.args.get("to_date", "").strip()
    box_id = request.args.get("box_type_id", type=int)

    sql = """
        SELECT p.*, b.name AS box_name
        FROM production p
        JOIN box_types b ON b.id = p.box_type_id
        WHERE 1=1
    """
    params = []
    if q:
        sql += " AND b.name ILIKE %s"
        params.append(f"%{q}%")
    if from_date:
        sql += " AND p.production_date >= %s"
        params.append(from_date)
    if to_date:
        sql += " AND p.production_date <= %s"
        params.append(to_date)
    if box_id:
        sql += " AND p.box_type_id = %s"
        params.append(box_id)
    sql += " ORDER BY p.production_date DESC, p.id DESC"

    rows = query_all(sql, tuple(params))
    boxes = query_all("SELECT * FROM box_types ORDER BY name")
    return render_template("production_history.html", rows=rows, boxes=boxes)


@app.route("/production/delete/<int:record_id>", methods=["POST"])
@admin_required
def delete_production(record_id):
    try:
        execute("DELETE FROM production WHERE id=%s", (record_id,))
        flash("Production record deleted.", "success")
    except psycopg2.errors.ForeignKeyViolation:
        flash("This production record is referenced by another record and cannot be deleted.", "danger")
    except Exception as exc:
        flash(db_error_message(exc), "danger")
    return redirect(url_for("production_history"))

@app.route("/dispatch", methods=["GET", "POST"])
@admin_required
def dispatch():
    boxes = query_all("SELECT * FROM box_types ORDER BY name")

    # -------------------------------------------------
    # Prepare live balance information for every box
    # -------------------------------------------------
    dispatch_balances = {}

    for box in boxes:
        box_id = int(box["id"])

        # Previous closing balance
        last_dispatch = query_one("""
            SELECT closing_balance
            FROM dispatch
            WHERE box_type_id=%s
            ORDER BY dispatch_date DESC, id DESC
            LIMIT 1
        """, (box_id,))

        previous_available = (
            int(last_dispatch["closing_balance"])
            if last_dispatch
            else 0
        )

        # Final production available after Gluing
        final_production = int(query_one("""
            SELECT COALESCE(
                SUM(glued - glue_waste - glue_missing),
                0
            ) AS n
            FROM production
            WHERE box_type_id=%s
        """, (box_id,))["n"])

        # Production already added to previous dispatch records
        accounted_production = int(query_one("""
            SELECT COALESCE(SUM(new_production), 0) AS n
            FROM dispatch
            WHERE box_type_id=%s
        """, (box_id,))["n"])

        # New production that has not yet been added to dispatch balance
        new_production = max(
            0,
            final_production - accounted_production
        )

        # Total currently available for dispatch
        total_available = (
            previous_available + new_production
        )

        dispatch_balances[box_id] = {
            "previous": previous_available,
            "new_production": new_production,
            "total": total_available
        }


    # -------------------------------------------------
    # POST - Save Dispatch
    # -------------------------------------------------
    if request.method == "POST":
        try:
            dispatch_date = parse_date_field("date")

            box_id = int(
                request.form.get("box_type_id", "0")
            )

            qty = parse_nonnegative(
                "dispatched_quantity",
                "Dispatch Quantity"
            )

            if not query_one(
                "SELECT id FROM box_types WHERE id=%s",
                (box_id,)
            ):
                raise ValueError(
                    "Please select a valid box type."
                )

            # Get previous closing balance
            last_dispatch = query_one("""
                SELECT closing_balance
                FROM dispatch
                WHERE box_type_id=%s
                ORDER BY dispatch_date DESC, id DESC
                LIMIT 1
            """, (box_id,))

            opening = (
                int(last_dispatch["closing_balance"])
                if last_dispatch
                else 0
            )

            # Calculate total final production after Gluing
            final_production = int(query_one("""
                SELECT COALESCE(
                    SUM(glued - glue_waste - glue_missing),
                    0
                ) AS n
                FROM production
                WHERE box_type_id=%s
            """, (box_id,))["n"])

            # Production already accounted for
            accounted_production = int(query_one("""
                SELECT COALESCE(SUM(new_production), 0) AS n
                FROM dispatch
                WHERE box_type_id=%s
            """, (box_id,))["n"])

            # Only new production gets added
            new_production = max(
                0,
                final_production - accounted_production
            )

            # Total available
            total_available = (
                opening + new_production
            )

            # Cannot dispatch more than available
            if qty > total_available:
                raise ValueError(
                    f"Insufficient quantity available for dispatch. "
                    f"Maximum available is {total_available}."
                )

            closing = total_available - qty

            execute("""
                INSERT INTO dispatch (
                    dispatch_date,
                    box_type_id,
                    opening_balance,
                    new_production,
                    available_quantity,
                    dispatched_quantity,
                    closing_balance
                )
                VALUES (%s,%s,%s,%s,%s,%s,%s)
            """, (
                dispatch_date,
                box_id,
                opening,
                new_production,
                total_available,
                qty,
                closing
            ))

            flash(
                "Dispatch saved successfully.",
                "success"
            )

            return redirect(
                url_for("dispatch_history")
            )

        except (ValueError, TypeError) as exc:
            flash(str(exc), "danger")

        except Exception as exc:
            flash(
                db_error_message(exc),
                "danger"
            )


    return render_template(
        "dispatch.html",
        boxes=boxes,
        dispatch_balances=dispatch_balances
    )

@app.route("/dispatch-history")
@login_required
def dispatch_history():
    rows = query_all("""
        SELECT d.*, b.name AS box_name
        FROM dispatch d
        JOIN box_types b ON b.id = d.box_type_id
        ORDER BY d.dispatch_date DESC, d.id DESC
    """)
    return render_template("dispatch_history.html", rows=rows)


@app.route("/dispatch/delete/<int:record_id>", methods=["POST"])
@admin_required
def delete_dispatch(record_id):
    try:
        execute("DELETE FROM dispatch WHERE id=%s", (record_id,))
        flash("Dispatch record deleted.", "success")
    except Exception as exc:
        flash(db_error_message(exc), "danger")
    return redirect(url_for("dispatch_history"))


@app.route("/box-types", methods=["GET", "POST"])
@admin_required
def box_types():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if not name:
            flash("Box type name is required.", "danger")
        elif len(name) > 120:
            flash("Box type name is too long.", "danger")
        else:
            try:
                execute("INSERT INTO box_types (name) VALUES (%s)", (name,))
                flash("Box type added successfully.", "success")
            except psycopg2.errors.UniqueViolation:
                flash("That box type already exists.", "danger")
            except Exception as exc:
                flash(db_error_message(exc), "danger")
        return redirect(url_for("box_types"))

    boxes = query_all("SELECT * FROM box_types ORDER BY name")
    return render_template("box_types.html", boxes=boxes)


@app.route("/box-types/delete/<int:box_id>", methods=["POST"])
@admin_required
def delete_box_type(box_id):
    try:
        execute("DELETE FROM box_types WHERE id=%s", (box_id,))
        flash("Box type deleted.", "success")
    except psycopg2.errors.ForeignKeyViolation:
        flash("This box type has production or dispatch history and cannot be deleted.", "danger")
    except Exception as exc:
        flash(db_error_message(exc), "danger")
    return redirect(url_for("box_types"))


def report_filters():
    from_date = request.args.get("from_date", "").strip()
    to_date = request.args.get("to_date", "").strip()
    box_id = request.args.get("box_type_id", type=int)
    return from_date, to_date, box_id


def production_summary(from_date="", to_date="", box_id=None):
    sql = """
        SELECT
            COALESCE(SUM(auto_planted),0) AS auto_planted,
            COALESCE(SUM(printed),0) AS printed,
            COALESCE(SUM(glued),0) AS glued,
            COALESCE(SUM(auto_waste + print_waste + glue_waste),0) AS waste,
            COALESCE(SUM(auto_missing + print_missing + glue_missing),0) AS missing
        FROM production
        WHERE 1=1
    """
    params = []
    if from_date:
        sql += " AND production_date >= %s"; params.append(from_date)
    if to_date:
        sql += " AND production_date <= %s"; params.append(to_date)
    if box_id:
        sql += " AND box_type_id = %s"; params.append(box_id)
    return query_one(sql, tuple(params))


def dispatch_summary(from_date="", to_date="", box_id=None):
    sql = """
        SELECT
            COALESCE(SUM(dispatched_quantity),0) AS dispatched,
            COALESCE(SUM(opening_balance),0) AS opening_total,
            COALESCE(SUM(new_production),0) AS new_production,
            COALESCE(SUM(available_quantity),0) AS available_total,
            COALESCE(SUM(closing_balance),0) AS closing_total
        FROM dispatch
        WHERE 1=1
    """
    params = []
    if from_date:
        sql += " AND dispatch_date >= %s"; params.append(from_date)
    if to_date:
        sql += " AND dispatch_date <= %s"; params.append(to_date)
    if box_id:
        sql += " AND box_type_id = %s"; params.append(box_id)
    return query_one(sql, tuple(params))


@app.route("/reports")
@login_required
def reports():
    from_date, to_date, box_id = report_filters()
    boxes = query_all("SELECT * FROM box_types ORDER BY name")
    prod = production_summary(from_date, to_date, box_id)
    disp = dispatch_summary(from_date, to_date, box_id)
    balances = get_box_balances()
    return render_template(
        "reports.html", boxes=boxes, prod=prod, disp=disp,
        balances=balances, from_date=from_date, to_date=to_date,
        box_id=box_id
    )


@app.route("/waste-report")
@login_required
def waste_report():
    from_date, to_date, box_id = report_filters()
    sql = """
        SELECT
          COALESCE(SUM(auto_waste),0) AS auto_waste,
          COALESCE(SUM(print_waste),0) AS print_waste,
          COALESCE(SUM(glue_waste),0) AS glue_waste
        FROM production WHERE 1=1
    """
    params = []
    if from_date: sql += " AND production_date >= %s"; params.append(from_date)
    if to_date: sql += " AND production_date <= %s"; params.append(to_date)
    if box_id: sql += " AND box_type_id = %s"; params.append(box_id)
    row = query_one(sql, tuple(params))
    total = row["auto_waste"] + row["print_waste"] + row["glue_waste"]
    return render_template("waste_report.html", row=row, total=total,
                           from_date=from_date, to_date=to_date)


@app.route("/missing-report")
@login_required
def missing_report():
    from_date, to_date, box_id = report_filters()
    sql = """
        SELECT
          COALESCE(SUM(auto_missing),0) AS auto_missing,
          COALESCE(SUM(print_missing),0) AS print_missing,
          COALESCE(SUM(glue_missing),0) AS glue_missing
        FROM production WHERE 1=1
    """
    params = []
    if from_date: sql += " AND production_date >= %s"; params.append(from_date)
    if to_date: sql += " AND production_date <= %s"; params.append(to_date)
    if box_id: sql += " AND box_type_id = %s"; params.append(box_id)
    row = query_one(sql, tuple(params))
    total = row["auto_missing"] + row["print_missing"] + row["glue_missing"]
    return render_template("missing_report.html", row=row, total=total,
                           from_date=from_date, to_date=to_date)




@app.route("/export/pdf")
@login_required
def export_pdf():
    from_date, to_date, box_id = report_filters()
    prod = production_summary(from_date, to_date, box_id)
    disp = dispatch_summary(from_date, to_date, box_id)
    balances = get_box_balances()

    output = BytesIO()
    doc = SimpleDocTemplate(
        output, pagesize=landscape(A4),
        rightMargin=12*mm, leftMargin=12*mm,
        topMargin=12*mm, bottomMargin=12*mm
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="Small", parent=styles["Normal"], fontSize=8))
    story = [
        Paragraph("ARIHANT PACKAGING", styles["Title"]),
        Paragraph("Production Report", styles["Heading2"]),
        Paragraph(
            f"Period: {from_date or 'All'} to {to_date or 'All'}",
            styles["Normal"]
        ),
        Spacer(1, 8)
    ]
    summary = [
        ["Production Summary", "Quantity"],
        ["Auto Plant", prod["auto_planted"]],
        ["Printing", prod["printed"]],
        ["Gluing", prod["glued"]],
        ["Waste", prod["waste"]],
        ["Missing", prod["missing"]],
        ["Dispatched", disp["dispatched"]],
    ]
    t = Table(summary, colWidths=[80*mm, 40*mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#0d3552")),
        ("TEXTCOLOR", (0,0), (-1,0), colors.white),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
        ("GRID", (0,0), (-1,-1), 0.4, colors.grey),
        ("ALIGN", (1,1), (-1,-1), "RIGHT"),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.whitesmoke, colors.lightgrey]),
        ("PADDING", (0,0), (-1,-1), 6),
    ]))
    story += [t, Spacer(1, 12), Paragraph("Current Box Availability", styles["Heading2"])]
    bt = [["Box Type", "Available"]]
    bt += [[b["name"], b["available"]] for b in balances]
    tb = Table(bt, colWidths=[100*mm, 40*mm])
    tb.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#159bd1")),
        ("TEXTCOLOR", (0,0), (-1,0), colors.white),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
        ("GRID", (0,0), (-1,-1), 0.4, colors.grey),
        ("ALIGN", (1,1), (-1,-1), "RIGHT"),
        ("PADDING", (0,0), (-1,-1), 6),
    ]))
    story += [tb, Spacer(1, 12), Paragraph("Dispatch Balance Summary", styles["Heading2"])]
    dt = [
        ["Opening", "New Production", "Available", "Dispatched", "Closing"],
        [disp["opening_total"], disp["new_production"], disp["available_total"],
         disp["dispatched"], disp["closing_total"]]
    ]
    td = Table(dt)
    td.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#0d3552")),
        ("TEXTCOLOR", (0,0), (-1,0), colors.white),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
        ("GRID", (0,0), (-1,-1), 0.4, colors.grey),
        ("ALIGN", (0,0), (-1,-1), "CENTER"),
        ("PADDING", (0,0), (-1,-1), 6),
    ]))
    story.append(td)
    doc.build(story)
    output.seek(0)
    return send_file(output, as_attachment=True,
                     download_name="arihant_packaging_report.pdf",
                     mimetype="application/pdf")


@app.errorhandler(404)
def not_found(error):
    return render_template("error.html", code=404,
                           message="The page you requested was not found."), 404


@app.errorhandler(500)
def server_error(error):
    return render_template("error.html", code=500,
                           message="An unexpected server error occurred."), 500


if __name__ == "__main__":
    app.run(debug=True)
