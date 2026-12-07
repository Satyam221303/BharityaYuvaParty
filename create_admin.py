
from getpass import getpass
from werkzeug.security import generate_password_hash
from database import get_db_connection

username = input("Enter admin username: ").strip()
password = getpass("Enter admin password: ")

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
        "INSERT INTO admins (username, password_hash) VALUES (%s, %s)",
        (username, password_hash)
    )

    connection.commit()
    print("Admin account created successfully!")

except Exception as error:
    if connection:
        connection.rollback()
    print("Error:", error)

finally:
    if cursor:
        cursor.close()
    if connection:
        connection.close()
