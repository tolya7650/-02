import psycopg
from pathlib import Path

PROJECT_DIR = Path(__file__).parent

def initialise_database():
    pass

def fetch_catalog(search_query="", category="", sort_order="ASC"):
    try:
        conn = psycopg.connect("host=localhost port=5432 dbname=formadessert user=postgres password=123")
        cursor = conn.cursor()
        
        query = """
            SELECT product_id, name, 'Категория 1' as category, 'Подкатегория' as subcategory, 
                   'Производитель' as manufacturer, 'Состав' as composition, 
                   price as base_price, price as minimum_price, 10 as quantity, NULL as image_name
            FROM products 
            WHERE name ILIKE %s
        """
        params = [f"%{search_query}%"]
        
        if category and category != "Все категории":
            query += " AND 'Категория 1' = %s" 
            params.append(category)
            
        if sort_order == "ASC":
            query += " ORDER BY price ASC"
        else:
            query += " ORDER BY price DESC"
            
        query += " LIMIT 20;"
        
        cursor.execute(query, tuple(params))
        columns = [desc[0] for desc in cursor.description]
        products = [dict(zip(columns, row)) for row in cursor.fetchall()]
        conn.close()
        return products
    except Exception as e:
        print(f"Ошибка БД: {e}")
        return []

def fetch_product_by_id(product_id):
    try:
        conn = psycopg.connect("host=localhost port=5432 dbname=formadessert user=postgres password=123")
        cursor = conn.cursor()
        cursor.execute("ALTER TABLE products ADD COLUMN IF NOT EXISTS image_path VARCHAR(255);")
        conn.commit()
        cursor.execute("""
            SELECT product_id, name, price, 'Описание товара' as description, image_path, 10 as quantity 
            FROM products WHERE product_id = %s
        """, (product_id,))
        row = cursor.fetchone()
        conn.close()
        if row:
            return {'product_id': row[0], 'name': row[1], 'price': row[2], 'description': row[3], 'image_name': row[4], 'quantity': row[5]}
        return None
    except Exception as e:
        print(f"Ошибка БД: {e}")
        return None

def update_product_image(product_id, image_path):
    try:
        conn = psycopg.connect("host=localhost port=5432 dbname=formadessert user=postgres password=123")
        cursor = conn.cursor()
        cursor.execute("UPDATE products SET image_path = %s WHERE product_id = %s", (image_path, product_id))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Ошибка обновления БД: {e}")
        return False

def fetch_categories():
    return ["Все категории", "Категория 1", "Категория 2", "Категория 3"]

def authenticate(login):
    try:
        conn = psycopg.connect("host=localhost port=5432 dbname=formadessert user=postgres password=123")
        cursor = conn.cursor()
        cursor.execute("SELECT user_id, role_id, last_name, first_name, middle_name FROM users WHERE login = %s", (login,))
        row = cursor.fetchone()
        conn.close()
        if row:
            return {'user_id': row[0], 'role_id': row[1], 'last_name': row[2], 'first_name': row[3], 'middle_name': row[4]}
        return None
    except Exception as e:
        print(f"Ошибка БД: {e}")
        return None

def save_order(user_id, cart_items):
    try:
        conn = psycopg.connect("host=localhost port=5432 dbname=formadessert user=postgres password=123")
        cursor = conn.cursor()
        
        cursor.execute("ALTER TABLE orders ADD COLUMN IF NOT EXISTS status VARCHAR(50) DEFAULT 'Новый';")
        conn.commit()
        
        for item in cart_items:
            product_id = item['product_id']
            quantity = item['quantity']
            cursor.execute("SELECT COALESCE(SUM(quantity), 0) FROM stock_items WHERE product_id = %s", (product_id,))
            stock = cursor.fetchone()[0]
            if stock < quantity:
                conn.rollback()
                return False, f"Недостаточно товара (ID {product_id}) на складе"
        
        cursor.execute(
            "INSERT INTO orders (order_date, user_id, status) VALUES (CURRENT_DATE, %s, 'Новый') RETURNING order_id",
            (user_id,)
        )
        order_id = cursor.fetchone()[0]
        
        for item in cart_items:
            product_id = item['product_id']
            quantity = item['quantity']
            price = item['price']
            
            cursor.execute(
                "INSERT INTO order_items (order_id, product_id, quantity, price) VALUES (%s, %s, %s, %s)",
                (order_id, product_id, quantity, price)
            )
            cursor.execute(
                "UPDATE stock_items SET quantity = quantity - %s WHERE product_id = %s",
                (quantity, product_id)
            )
            if cursor.rowcount == 0:
                conn.rollback()
                return False, f"Нет остатков для товара (ID {product_id})"
            
        conn.commit()
        conn.close()
        return True, "Заказ оформлен"
    except Exception as e:
        print(f"Ошибка сохранения заказа: {e}")
        if 'conn' in locals():
            conn.rollback()
        return False, str(e)

def delete_product(product_id):
    try:
        conn = psycopg.connect("host=localhost port=5432 dbname=formadessert user=postgres password=123")
        cursor = conn.cursor()
        cursor.execute("DELETE FROM products WHERE product_id = %s", (product_id,))
        conn.commit()
        conn.close()
        return True, "Товар удалён"
    except psycopg.errors.ForeignKeyViolation:
        if 'conn' in locals():
            conn.rollback()
        return False, "Товар нельзя удалить: он есть в заказах"
    except Exception as e:
        if 'conn' in locals():
            conn.rollback()
        return False, str(e)

def fetch_all_orders():
    try:
        conn = psycopg.connect("host=localhost port=5432 dbname=formadessert user=postgres password=123")
        cursor = conn.cursor()
        cursor.execute("""
            SELECT o.order_id, o.order_date,
                   CONCAT_WS(' ', u.last_name, u.first_name, u.middle_name) AS full_name,
                   COALESCE(SUM(oi.quantity * oi.price), 0) AS total,
                   o.status
            FROM orders o
            LEFT JOIN users u ON o.user_id = u.user_id
            LEFT JOIN order_items oi ON o.order_id = oi.order_id
            GROUP BY o.order_id, o.order_date, u.last_name, u.first_name, u.middle_name, o.status
            ORDER BY o.order_date DESC
        """)
        columns = [desc[0] for desc in cursor.description]
        orders = [dict(zip(columns, row)) for row in cursor.fetchall()]
        conn.close()
        return orders
    except Exception as e:
        print(f"Ошибка получения заказов: {e}")
        return []

def update_order_status(order_id, new_status):
    try:
        conn = psycopg.connect("host=localhost port=5432 dbname=formadessert user=postgres password=123")
        cursor = conn.cursor()
        cursor.execute("UPDATE orders SET status = %s WHERE order_id = %s", (new_status, order_id))
        conn.commit()
        conn.close()
        return True, "Статус обновлён"
    except Exception as e:
        if 'conn' in locals():
            conn.rollback()
        return False, str(e)

def delete_order(order_id):
    try:
        conn = psycopg.connect("host=localhost port=5432 dbname=formadessert user=postgres password=123")
        cursor = conn.cursor()
        
        cursor.execute("SELECT product_id, quantity FROM order_items WHERE order_id = %s", (order_id,))
        items = cursor.fetchall()
        for product_id, quantity in items:
            cursor.execute(
                "UPDATE stock_items SET quantity = quantity + %s WHERE product_id = %s",
                (quantity, product_id)
            )
            
        cursor.execute("DELETE FROM order_items WHERE order_id = %s", (order_id,))
        cursor.execute("DELETE FROM orders WHERE order_id = %s", (order_id,))
        
        conn.commit()
        conn.close()
        return True, "Заказ удалён, товары возвращены на склад"
    except Exception as e:
        if 'conn' in locals():
            conn.rollback()
        return False, str(e)

# --- НОВОЕ ДЛЯ ПАРЫ 37 ---
def fetch_order_details(order_id):
    try:
        conn = psycopg.connect("host=localhost port=5432 dbname=formadessert user=postgres password=123")
        cursor = conn.cursor()
        cursor.execute("""
            SELECT COALESCE(p.name, 'Товар удален') AS name,
                   oi.quantity, oi.price, (oi.quantity * oi.price) AS total
            FROM order_items oi
            LEFT JOIN products p ON oi.product_id = p.product_id
            WHERE oi.order_id = %s
        """, (order_id,))
        rows = cursor.fetchall()
        conn.close()
        return rows
    except Exception as e:
        print(f"Ошибка получения состава: {e}")
        return []

def fetch_order_total(order_id):
    try:
        conn = psycopg.connect("host=localhost port=5432 dbname=formadessert user=postgres password=123")
        cursor = conn.cursor()
        cursor.execute("""
            SELECT COALESCE(SUM(quantity * price), 0) AS total
            FROM order_items
            WHERE order_id = %s
        """, (order_id,))
        total = cursor.fetchone()[0]
        conn.close()
        return total
    except Exception as e:
        print(f"Ошибка получения суммы: {e}")
        return 0