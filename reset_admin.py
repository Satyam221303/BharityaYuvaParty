
from getpass import getpass
from werkzeug.security import generate_password_hash
from database import get_db_connection

username = input("Enter existing admin username: ").strip()
password = getpass("Enter new admin password: ")

if not username or not password:
    print("Username and password are required.")
    raise SystemExit(1)

connection = None
cursor = None

try:
    connection = get_db_connection()
    cursor = connection.cursor()

    password_hash = generate_password_hash(password)

    cursor.execute(
        "UPDATE admins SET password_hash = %s WHERE username = %s",
        (password_hash, username)
    )

    connection.commit()

    if cursor.rowcount:
        print("Admin password updated successfully!")
    else:
        print("Admin username not found.")

except Exception as error:
    if connection:
        connection.rollback()
    print("Error:", error)

finally:
    if cursor:
        cursor.close()
    if connection:
        connection.close()
