import gradio as gr

from getpass import getpass
from psycopg.rows import dict_row

from database.connection import get_connection
from services.authentication_service import AuthenticationService


def authenticate(username, password):

    user = AuthenticationService.login(username, password)
    return user is not None


def require_user(request: gr.Request, allowed_roles=None):

    if request is None or not request.username:
        raise gr.Error("Please log in first!")

    username = request.username.strip().lower()

    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                """
                SELECT
                    user_id,
                    username,
                    full_name,
                    role,
                    customer_id,
                    courier_id,
                    is_active

                FROM users

                WHERE username = %s
                  AND is_active = TRUE;
                """,
                (username,),
            )

            user = cursor.fetchone()

    if user is None:
        raise gr.Error("Account unavailable!")

    if allowed_roles is not None:
        if user["role"] not in allowed_roles:
            raise gr.Error("Access denied!")

    return user


def welcome_user(request: gr.Request):

    user = require_user(request)

    return f"Welcome, {user['full_name']} | Role: {user['role'].title()}"


def positive_id(value):

    try:
        number = int(value)

    except (TypeError, ValueError, OverflowError):
        raise gr.Error("Invalid ID!") from None

    if number <= 0 or number != value:
        raise gr.Error("ID must be a positive integer!")

    return number


# Create users from Terminal
def create_account():

    username = input("Username: ").strip()

    full_name = input("Full name: ").strip()

    password = getpass("Password: ")

    role = input("Role (dispatcher/courier/customer): ").strip().lower()

    customer_id = None
    courier_id = None

    if role == "customer":
        customer_id = int(input("Customer ID: "))

    elif role == "courier":
        courier_id = int(input("Courier ID: "))

    user = AuthenticationService.create_user(
        username=username,
        password=password,
        full_name=full_name,
        role=role,
        customer_id=customer_id,
        courier_id=courier_id,
    )

    print("Account created successfully!")

    print("Username:", user["username"])
    print("Role:", user["role"])


if __name__ == "__main__":
    create_account()
