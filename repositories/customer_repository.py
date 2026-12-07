from psycopg.rows import dict_row
from models.customer import Customer


class CustomerRepository:
    def __init__(self, conn):

        self.conn = conn

    # Create Customer
    def create(self, customer: Customer):

        query = """
            INSERT INTO customers
                (full_name, phone, email, address)
            VALUES (%s, %s, %s, %s)
            RETURNING *;
        """

        with self.conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                query,
                (customer.full_name, customer.phone, customer.email, customer.address),
            )

            return Customer(**cursor.fetchone())

    # Get All Customers
    def get_all(self):

        query = """
            SELECT *
            FROM customers
            ORDER BY customer_id;
        """

        with self.conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(query)

            return [Customer(**row) for row in cursor.fetchall()]

    # Get Customer By ID
    def get_by_id(self, customer_id: int):

        query = """
            SELECT *
            FROM customers
            WHERE customer_id = %s;
        """

        with self.conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(query, (customer_id,))

            row = cursor.fetchone()

            return Customer(**row) if row else None

    # Get Customer By Email
    def get_by_email(self, email: str):

        query = """
            SELECT *
            FROM customers
            WHERE email = %s;
        """

        with self.conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(query, (email,))

            row = cursor.fetchone()

            return Customer(**row) if row else None

    # Update Customer
    def update(self, customer: Customer):

        query = """
            UPDATE customers
            SET
                full_name = %s,
                phone = %s,
                email = %s,
                address = %s
            WHERE customer_id = %s;
        """

        with self.conn.cursor() as cursor:
            cursor.execute(
                query,
                (
                    customer.full_name,
                    customer.phone,
                    customer.email,
                    customer.address,
                    customer.customer_id,
                ),
            )

            return cursor.rowcount > 0

    # Delete Customer If Unused
    def delete(self, customer_id: int):

        query = """
            DELETE FROM customers
            WHERE customer_id = %s
            AND NOT EXISTS (
                SELECT 1
                FROM parcels
                WHERE customer_id = %s
            );
        """

        with self.conn.cursor() as cursor:
            cursor.execute(query, (customer_id, customer_id))

            return cursor.rowcount > 0
