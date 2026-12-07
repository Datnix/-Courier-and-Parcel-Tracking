import bcrypt

from psycopg.rows import dict_row

from database.connection import get_connection


class AuthenticationService:
    @staticmethod
    def hash_password(password):

        encoded_password = password.encode("utf-8")

        if len(password) < 12:
            raise ValueError("Password must contain at least 12 characters!")

        if len(encoded_password) > 72:
            raise ValueError("Password is too long!")

        return bcrypt.hashpw(encoded_password, bcrypt.gensalt()).decode("utf-8")

    @staticmethod
    def verify_password(password, password_hash):

        try:
            encoded_password = password.encode("utf-8")

            if len(encoded_password) > 72:
                return False

            return bcrypt.checkpw(encoded_password, password_hash.encode("utf-8"))

        except ValueError:
            return False

    @staticmethod
    def create_user(
        username,
        password,
        full_name,
        role="customer",
        customer_id=None,
        courier_id=None,
    ):

        username = username.strip().lower()
        role = role.strip().lower()

        if not username or not full_name.strip():
            raise ValueError("Username and full name are required!")

        if role not in ("dispatcher", "courier", "customer"):
            raise ValueError("Invalid user role!")

        password_hash = AuthenticationService.hash_password(password)

        with get_connection() as conn:
            with conn.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    """
                    INSERT INTO users (
                        username,
                        password_hash,
                        full_name,
                        role,
                        customer_id,
                        courier_id
                    )
                    VALUES (%s, %s, %s, %s, %s, %s)
                    RETURNING
                        user_id,
                        username,
                        full_name,
                        role,
                        customer_id,
                        courier_id;
                    """,
                    (
                        username,
                        password_hash,
                        full_name.strip(),
                        role,
                        customer_id,
                        courier_id,
                    ),
                )

                return cursor.fetchone()

    @staticmethod
    def login(username, password):

        with get_connection() as conn:
            with conn.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    """
                    SELECT *
                    FROM users
                    WHERE username = %s
                      AND is_active = TRUE;
                    """,
                    (username.strip().lower(),),
                )

                user = cursor.fetchone()

                if user is None:
                    return None

                valid = AuthenticationService.verify_password(
                    password, user["password_hash"]
                )

                if not valid:
                    return None

                user.pop("password_hash", None)

                return user

    @staticmethod
    def has_permission(user, allowed_roles):

        return (
            user is not None
            and user.get("is_active", False)
            and user.get("role") in allowed_roles
        )
