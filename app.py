import csv
import io
import os
import uuid
from functools import wraps
from datetime import date
from flask import (
    Flask, render_template, jsonify, request,
    redirect, url_for, flash, session,send_file
)
from werkzeug.security import check_password_hash
from werkzeug.utils import secure_filename

from config import Config
from database import get_db_connection


app = Flask(__name__)
app.config.from_object(Config)

# Secret key must be configured in .env
if not app.config.get("SECRET_KEY") or app.config["SECRET_KEY"] == "your_long_random_secret_key":
    raise RuntimeError("Please set a secure SECRET_KEY in your .env file.")

app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

UPLOAD_FOLDER = os.path.join(app.root_path, "static", "uploads", "members")
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}


def get_cursor():
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    return connection, cursor


def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


def admin_required(view_function):
    @wraps(view_function)
    def wrapper(*args, **kwargs):
        if "admin_id" not in session:
            flash("Please login to access the admin panel.", "error")
            return redirect(url_for("admin_login"))
        return view_function(*args, **kwargs)
    return wrapper


def save_member_photo(file):
    if not file or not file.filename:
        return None

    if not allowed_file(file.filename):
        raise ValueError("Only PNG, JPG, JPEG and WEBP photos are allowed.")

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    safe_name = secure_filename(file.filename)
    extension = safe_name.rsplit(".", 1)[1].lower()
    new_name = f"{uuid.uuid4().hex}.{extension}"

    file.save(os.path.join(app.config["UPLOAD_FOLDER"], new_name))
    return f"uploads/members/{new_name}"


def delete_member_photo(photo_path):
    if not photo_path:
        return

    full_path = os.path.join(app.root_path, "static", photo_path)

    # Only delete files inside the member upload folder.
    upload_root = os.path.realpath(app.config["UPLOAD_FOLDER"])
    full_path = os.path.realpath(full_path)

    if full_path.startswith(upload_root + os.sep) and os.path.isfile(full_path):
        os.remove(full_path)


# ---------------- PUBLIC WEBSITE ----------------

@app.route("/")
def home():
    return render_template("index.html")


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/members")
def members():
    connection = None
    cursor = None

    try:
        connection, cursor = get_cursor()
        cursor.execute("""
            SELECT member_id, full_name, state, district, photo
            FROM members
            WHERE public_profile = TRUE
            ORDER BY joined_at DESC
        """)
        public_members = cursor.fetchall()

        return render_template("members.html", members=public_members)

    except Exception:
        app.logger.exception("Could not load public members")
        flash("Members information is temporarily unavailable.", "error")
        return render_template("members.html", members=[])

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()



@app.route("/join", methods=["GET", "POST"])
def join():
    if request.method == "POST":

        name = request.form.get("full_name", "").strip()
        father_name = request.form.get("father_name", "").strip()
        mobile = request.form.get("mobile", "").strip()
        email = request.form.get("email", "").strip()
        state = request.form.get("state", "").strip()
        district = request.form.get("district", "").strip()
        address = request.form.get("address", "").strip()

        # Checkbox values from HTML
        consent = request.form.get("consent") in ("yes", "on")
        public_profile = (
            consent and
            request.form.get("public_profile") in ("yes", "on")
        )

        if not all([name, mobile, state, district]):
            flash("Please fill in all required fields.", "error")
            return redirect(url_for("join"))

        if not consent:
            flash("You must provide consent before submitting the form.", "error")
            return redirect(url_for("join"))

        if not mobile.isdigit() or len(mobile) != 10:
            flash("Please enter a valid 10-digit mobile number.", "error")
            return redirect(url_for("join"))

        connection = None
        cursor = None

        try:
            # Save uploaded photo using existing helper
            photo = save_member_photo(request.files.get("photo"))

            connection, cursor = get_cursor()

            # Generate unique Member ID
            member_id = "BYP" + uuid.uuid4().hex[:10].upper()

            cursor.execute("""
                INSERT INTO members
                (
                    member_id, full_name, father_name, mobile, email,
                    state, district, address, photo, consent, public_profile
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                member_id, name, father_name, mobile, email,
                state, district, address, photo, consent, public_profile
            ))

            connection.commit()

            flash(
                f"Application submitted successfully! Your Member ID is {member_id}.",
                "success"
            )

            return redirect(url_for("join"))

        except Exception:
            if connection:
                connection.rollback()

            app.logger.exception("Join form submission failed")

            flash(
                "Could not submit your application. Please try again.",
                "error"
            )

            return redirect(url_for("join"))

        finally:
            if cursor:
                cursor.close()
            if connection:
                connection.close()

    return render_template("join.html")



@app.route("/contact", methods=["GET", "POST"])
def contact():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        mobile = request.form.get("mobile", "").strip()
        subject = request.form.get("subject", "").strip()
        message = request.form.get("message", "").strip()

        # Validate required fields
        if not all([name, email, subject, message]):
            flash("Please fill in all required fields.", "error")
            return redirect(url_for("contact"))

        if len(name) > 120 or len(email) > 150 or len(subject) > 200:
            flash("Some input fields are too long.", "error")
            return redirect(url_for("contact"))

        if mobile and (not mobile.isdigit() or len(mobile) != 10):
            flash("Please enter a valid 10-digit mobile number.", "error")
            return redirect(url_for("contact"))

        connection = None
        cursor = None

        try:
            connection, cursor = get_cursor()

            cursor.execute("""
                INSERT INTO contact_messages
                (name, email, mobile, subject, message)
                VALUES (%s, %s, %s, %s, %s)
            """, (name, email, mobile, subject, message))

            connection.commit()

            flash("Your message has been sent successfully!", "success")
            return redirect(url_for("contact"))

        except Exception:
            if connection:
                connection.rollback()

            app.logger.exception("Contact form submission failed")
            flash("Unable to send your message. Please try again.", "error")
            return redirect(url_for("contact"))

        finally:
            if cursor:
                cursor.close()
            if connection:
                connection.close()

    return render_template("contact.html")

# ---------------- ADMIN AUTHENTICATION ----------------

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if "admin_id" in session:
        return redirect(url_for("admin_dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        connection = None
        cursor = None

        try:
            connection, cursor = get_cursor()
            cursor.execute(
                "SELECT id, username, password_hash FROM admins WHERE username = %s",
                (username,)
            )
            admin = cursor.fetchone()

            if admin and check_password_hash(admin["password_hash"], password):
                session.clear()
                session["admin_id"] = admin["id"]
                session["admin_username"] = admin["username"]
                session.permanent = True

                flash("Login successful.", "success")
                return redirect(url_for("admin_dashboard"))

            flash("Invalid username or password.", "error")

        except Exception:
            app.logger.exception("Admin login failed")
            flash("Login could not be completed. Please try again.", "error")

        finally:
            if cursor:
                cursor.close()
            if connection:
                connection.close()

    return render_template("admin/login.html")


@app.route("/admin/logout")
@admin_required
def admin_logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("admin_login"))


# ---------------- ADMIN DASHBOARD ----------------

@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    connection = None
    cursor = None

    try:
        connection, cursor = get_cursor()

        cursor.execute("SELECT COUNT(*) AS total_members FROM members")
        total_members = cursor.fetchone()["total_members"]

        cursor.execute("""
            SELECT COUNT(*) AS public_members
            FROM members WHERE public_profile = TRUE
        """)
        public_members = cursor.fetchone()["public_members"]

        cursor.execute("""
            SELECT COUNT(*) AS total_states
            FROM (SELECT DISTINCT state FROM members WHERE state IS NOT NULL AND state <> '') AS states
        """)
        total_states = cursor.fetchone()["total_states"]


        cursor.execute("""
            SELECT COUNT(*) AS new_messages
            FROM contact_messages
            WHERE status = 'New'
        """)

        new_messages = cursor.fetchone()["new_messages"]

        cursor.execute("""
            SELECT id, member_id, full_name, mobile, state, district, joined_at
            FROM members
            ORDER BY joined_at DESC
            LIMIT 10
        """)
        recent_members = cursor.fetchall()

        return render_template(
            "admin/dashboard.html",
            new_messages=new_messages,
            total_members=total_members,
            public_members=public_members,
            total_states=total_states,
            recent_members=recent_members
        )

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()




@app.route("/admin/messages")
def admin_messages():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    connection = None
    cursor = None

    try:
        connection, cursor = get_cursor()

        cursor.execute("""
            SELECT *
            FROM contact_messages
            ORDER BY created_at DESC
        """)

        messages = cursor.fetchall()

        return render_template(
            "admin/messages.html",
            messages=messages
        )

    except Exception:
        app.logger.exception("Unable to load contact messages")
        flash("Unable to load messages.", "error")
        return redirect(url_for("admin_dashboard"))

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()



@app.route("/admin/messages/<int:message_id>")
def view_message(message_id):

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    connection = None
    cursor = None

    try:
        connection, cursor = get_cursor()

        cursor.execute(
            "SELECT * FROM contact_messages WHERE id = %s",
            (message_id,)
        )

        message = cursor.fetchone()

        if not message:
            flash("Message not found.", "error")
            return redirect(url_for("admin_messages"))

        if message["status"] == "New":
            cursor.execute(
                "UPDATE contact_messages SET status = 'Read' WHERE id = %s",
                (message_id,)
            )
            connection.commit()
            message["status"] = "Read"

        return render_template(
            "admin/message_detail.html",
            message=message
        )

    except Exception:
        if connection:
            connection.rollback()

        app.logger.exception("Unable to open contact message")
        flash("Unable to open message.", "error")
        return redirect(url_for("admin_messages"))

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


@app.route("/admin/messages/<int:message_id>/replied", methods=["POST"])
def mark_message_replied(message_id):

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    connection = None
    cursor = None

    try:
        connection, cursor = get_cursor()

        cursor.execute(
            "UPDATE contact_messages SET status = 'Replied' WHERE id = %s",
            (message_id,)
        )

        connection.commit()

        if cursor.rowcount:
            flash("Message marked as Replied.", "success")
        else:
            flash("Message not found.", "error")

    except Exception:
        if connection:
            connection.rollback()

        app.logger.exception("Unable to update message status")
        flash("Unable to update message.", "error")

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()

    return redirect(url_for("admin_messages"))



@app.route("/admin/messages/<int:message_id>/delete", methods=["POST"])
def delete_message(message_id):

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    connection = None
    cursor = None

    try:
        connection, cursor = get_cursor()

        cursor.execute(
            "DELETE FROM contact_messages WHERE id = %s",
            (message_id,)
        )

        connection.commit()

        if cursor.rowcount:
            flash("Message deleted successfully.", "success")
        else:
            flash("Message not found.", "error")

    except Exception:
        if connection:
            connection.rollback()

        app.logger.exception("Unable to delete contact message")
        flash("Unable to delete message.", "error")

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()

    return redirect(url_for("admin_messages"))

# ---------------- ADMIN MEMBER MANAGEMENT ----------------

@app.route("/admin/members")
@admin_required
def admin_members():
    search = request.args.get("q", "").strip()

    connection = None
    cursor = None

    try:
        connection, cursor = get_cursor()

        if search:
            pattern = f"%{search}%"
            cursor.execute("""
                SELECT id, member_id, full_name, mobile, email,
                       state, district, consent, public_profile, joined_at
                FROM members
                WHERE member_id LIKE %s
                   OR full_name LIKE %s
                   OR mobile LIKE %s
                   OR district LIKE %s
                ORDER BY joined_at DESC
            """, (pattern, pattern, pattern, pattern))
        else:
            cursor.execute("""
                SELECT id, member_id, full_name, mobile, email,
                       state, district, consent, public_profile, joined_at
                FROM members
                ORDER BY joined_at DESC
            """)

        all_members = cursor.fetchall()

        return render_template(
            "admin/members.html",
            members=all_members,
            search=search
        )

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


@app.route("/admin/members/add", methods=["GET", "POST"])
@admin_required
def admin_add_member():
    if request.method == "POST":
        member_id = "BYP" + uuid.uuid4().hex[:10].upper()
        name = request.form.get("full_name", "").strip()
        father_name = request.form.get("father_name", "").strip()
        mobile = request.form.get("mobile", "").strip()
        email = request.form.get("email", "").strip()
        state = request.form.get("state", "").strip()
        district = request.form.get("district", "").strip()
        address = request.form.get("address", "").strip()

        consent = request.form.get("consent") == "on"
        public_profile = (
            consent and request.form.get("public_profile") == "on"
        )

        if not all([member_id, name, mobile, state, district]):
            flash("Please fill in all required fields.", "error")
            return redirect(url_for("admin_add_member"))

        if not consent:
            flash("Member consent is required.", "error")
            return redirect(url_for("admin_add_member"))

        connection = None
        cursor = None
        photo_path = None

        try:
            photo_path = save_member_photo(request.files.get("photo"))
            connection, cursor = get_cursor()

            cursor.execute("""
                INSERT INTO members
                (member_id, full_name, father_name, mobile, email,
                 state, district, address, photo, consent, public_profile)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                member_id, name, father_name, mobile, email,
                state, district, address, photo_path,
                consent, public_profile
            ))

            connection.commit()
            flash("Member added successfully.", "success")
            return redirect(url_for("admin_members"))

        except ValueError as error:
            flash(str(error), "error")
        except Exception:
            if connection:
                connection.rollback()
            app.logger.exception("Adding member failed")
            flash("Could not add member. Check whether the Member ID already exists.", "error")
        finally:
            if cursor:
                cursor.close()
            if connection:
                connection.close()

        if photo_path:
            delete_member_photo(photo_path)

    return render_template("admin/add_member.html")


@app.route("/admin/members/edit/<int:member_id>", methods=["GET", "POST"])
@admin_required
def admin_edit_member(member_id):
    connection = None
    cursor = None

    try:
        connection, cursor = get_cursor()
        cursor.execute("SELECT * FROM members WHERE id = %s", (member_id,))
        member = cursor.fetchone()

        if not member:
            flash("Member not found.", "error")
            return redirect(url_for("admin_members"))

        if request.method == "POST":
            name = request.form.get("full_name", "").strip()
            father_name = request.form.get("father_name", "").strip()
            mobile = request.form.get("mobile", "").strip()
            email = request.form.get("email", "").strip()
            state = request.form.get("state", "").strip()
            district = request.form.get("district", "").strip()
            address = request.form.get("address", "").strip()

            consent = request.form.get("consent") == "on"
            public_profile = (
                consent and request.form.get("public_profile") == "on"
            )

            if not all([name, mobile, state, district]) or not consent:
                flash("Name, mobile, state, district and consent are required.", "error")
                return redirect(url_for("admin_edit_member", member_id=member_id))

            new_photo = None
            try:
                new_photo = save_member_photo(request.files.get("photo"))
            except ValueError as error:
                flash(str(error), "error")
                return redirect(url_for("admin_edit_member", member_id=member_id))

            old_photo = member["photo"]
            photo_to_save = new_photo if new_photo else old_photo

            cursor.execute("""
                UPDATE members
                SET full_name=%s, father_name=%s, mobile=%s, email=%s,
                    state=%s, district=%s, address=%s, photo=%s,
                    consent=%s, public_profile=%s
                WHERE id=%s
            """, (
                name, father_name, mobile, email, state, district,
                address, photo_to_save, consent, public_profile, member_id
            ))

            connection.commit()

            if new_photo:
                delete_member_photo(old_photo)

            flash("Member updated successfully.", "success")
            return redirect(url_for("admin_members"))

        return render_template("admin/edit_member.html", member=member)

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


@app.route("/admin/members/delete/<int:member_id>", methods=["POST"])
@admin_required
def admin_delete_member(member_id):
    connection = None
    cursor = None

    try:
        connection, cursor = get_cursor()

        cursor.execute("SELECT photo FROM members WHERE id = %s", (member_id,))
        member = cursor.fetchone()

        if not member:
            flash("Member not found.", "error")
            return redirect(url_for("admin_members"))

        cursor.execute("DELETE FROM members WHERE id = %s", (member_id,))
        connection.commit()

        delete_member_photo(member["photo"])
        flash("Member deleted successfully.", "success")

    except Exception:
        if connection:
            connection.rollback()
        app.logger.exception("Deleting member failed")
        flash("Could not delete member.", "error")

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()

    return redirect(url_for("admin_members"))


# ---------------- CSV EXPORT ----------------

@app.route("/admin/members/export")
@admin_required
def export_members():
    connection = None
    cursor = None

    try:
        connection, cursor = get_cursor()

        cursor.execute("""
            SELECT member_id, full_name, father_name, mobile,
                   email, state, district, address,
                   consent, public_profile, joined_at
            FROM members
            ORDER BY joined_at DESC
        """)

        members_data = cursor.fetchall()

        output = io.StringIO()
        writer = csv.writer(output)

        writer.writerow([
            "Member ID",
            "Full Name",
            "Father Name",
            "Mobile",
            "Email",
            "State",
            "District",
            "Address",
            "Consent",
            "Public Profile",
            "Joined Date"
        ])

        for member in members_data:
            writer.writerow([
                member["member_id"],
                member["full_name"],
                member["father_name"] or "",
                member["mobile"],
                member["email"] or "",
                member["state"] or "",
                member["district"] or "",
                member["address"] or "",
                "Yes" if member["consent"] else "No",
                "Yes" if member["public_profile"] else "No",
                member["joined_at"]
            ])

        csv_data = io.BytesIO(
            output.getvalue().encode("utf-8-sig")
        )
        output.close()
        csv_data.seek(0)

        return send_file(
            csv_data,
            mimetype="text/csv",
            as_attachment=True,
            download_name="BYP_Members_Report.csv"
        )

    except Exception:
        app.logger.exception("CSV export failed")
        flash("Could not export members report.", "error")
        return redirect(url_for("admin_members"))

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()

    
# ---------------- STATE-WISE REPORT ----------------

@app.route("/admin/reports/state")
@admin_required
def state_report():
    connection = None
    cursor = None

    try:
        connection, cursor = get_cursor()

        cursor.execute("""
            SELECT
                state,
                COUNT(*) AS total_members
            FROM members
            WHERE state IS NOT NULL AND state != ''
            GROUP BY state
            ORDER BY total_members DESC
        """)

        state_reports = cursor.fetchall()

        return render_template(
            "admin/state_report.html",
            state_reports=state_reports
        )

    except Exception:
        app.logger.exception("State report failed")
        flash("Could not load state-wise report.", "error")
        return redirect(url_for("admin_dashboard"))

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


# ---------------- DISTRICT-WISE REPORT ----------------

@app.route("/admin/reports/district")
@admin_required
def district_report():
    connection = None
    cursor = None

    try:
        connection, cursor = get_cursor()

        cursor.execute("""
            SELECT
                state,
                district,
                COUNT(*) AS total_members
            FROM members
            WHERE district IS NOT NULL
              AND district != ''
            GROUP BY state, district
            ORDER BY state ASC, total_members DESC
        """)

        district_reports = cursor.fetchall()

        return render_template(
            "admin/district_report.html",
            district_reports=district_reports
        )

    except Exception:
        app.logger.exception("District report failed")
        flash("Could not load district-wise report.", "error")
        return redirect(url_for("admin_dashboard"))

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()



# ---------------- DATABASE HEALTH CHECK ----------------

@app.route("/api/health")
def health():
    connection = None

    try:
        connection = get_db_connection()
        connection.close()

        return jsonify({
            "status": "success",
            "database": "connected",
            "message": "BYP server is running!"
        })

    except Exception:
        app.logger.exception("Database health check failed")
        return jsonify({
            "status": "error",
            "database": "disconnected",
            "message": "Database connection failed. Check server settings."
        }), 500


if __name__ == "__main__":
    app.run(debug=True)
