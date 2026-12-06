from flask import Flask, render_template, request, redirect, url_for
from flask import jsonify
import os
import sqlite3

app = Flask(__name__)
DATABASE = "bookstore.db"


def get_cart_count():
    conn = get_db_connection()
    row = conn.execute(
        "SELECT COALESCE(SUM(quantity), 0) AS count FROM cart"
    ).fetchone()
    conn.close()
    return row["count"]

@app.context_processor
def inject_cart_count():
    return {"cart_count": get_cart_count()}

def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row  
                                    # The row factory lets us access values by column name instead (row["title"] or {{ row.title }})
    return conn


@app.route("/", methods=["GET"])
def home():
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT *
        FROM category
        ORDER BY categoryName
    """)
    categories = cursor.fetchall()

    conn.close()

    return render_template("index.html", categories=categories)


@app.route("/category", methods=["GET"])
def category():
    category_id = request.args.get("categoryId", type=int)

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT *
        FROM category
        ORDER BY categoryName
    """)
    categories = cursor.fetchall()

    cursor.execute("""
        SELECT *
        FROM category
        WHERE categoryId = ?
    """, (category_id,))
    selected_category = cursor.fetchone()

    cursor.execute("""
        SELECT *
        FROM book
        WHERE categoryId = ?
        ORDER BY title
    """, (category_id,))
    books = cursor.fetchall()

    conn.close()

    return render_template(
        "category.html",
        categories=categories,
        selectedCategory=selected_category,
        books=books,
        searchTerm=None,
        nothingFound=False
    )


@app.route("/search", methods=["POST"])
def search():
    term = request.form.get("search", "").strip()

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT *
        FROM category
        ORDER BY categoryName
    """)
    categories = cursor.fetchall()

    cursor.execute("""
        SELECT *
        FROM book
        WHERE lower(title) LIKE lower(?)
        ORDER BY title
    """, (f"%{term}%",))
    books = cursor.fetchall()

    conn.close()

    return render_template(
        "category.html",
        categories=categories,
        selectedCategory=None,
        books=books,
        searchTerm=term,
        nothingFound=(len(books) == 0)
    )

@app.route("/book", methods=["GET"])
def book_detail():
    book_id = request.args.get("bookId", type=int)

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT * FROM category ORDER BY categoryName
    """)
    categories = cursor.fetchall()

    cursor.execute("""
        SELECT book.*, category.categoryName
        FROM book
        JOIN category ON book.categoryId = category.categoryId
        WHERE book.bookId = ?
    """, (book_id,))
    book = cursor.fetchone()

    conn.close()

    return render_template(
        "book_detail.html",
        book=book,
        categories=categories
    )

@app.route("/add-book", methods=["GET", "POST"])
def add_book():
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT * FROM category ORDER BY categoryName
    """)
    categories = cursor.fetchall()

    if request.method == "POST":
        title = request.form.get("title")
        author = request.form.get("author")
        isbn = request.form.get("isbn")
        price = request.form.get("price", type=float)
        image = request.form.get("image")
        category_id = request.form.get("categoryId", type=int)

        cursor.execute("""
            INSERT INTO book (categoryId, title, author, isbn, price, image, readNow)
            VALUES (?, ?, ?, ?, ?, ?, 0)
        """, (category_id, title, author, isbn, price, image))

        conn.commit()
        conn.close()

        return redirect(url_for("home"))

    conn.close()
    return render_template("add_book.html", categories=categories)

@app.route("/cart", methods=["GET"])
def cart():
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM category ORDER BY categoryName")
    categories = cursor.fetchall()

    cursor.execute("""
        SELECT cart.itemId,
               cart.quantity,
               book.bookId,
               book.title,
               book.author,
               book.price,
               book.image,
               cart.quantity * book.price AS lineTotal
        FROM cart
        JOIN book ON cart.bookId = book.bookId
        ORDER BY book.title
    """)
    cart_items = cursor.fetchall()

    conn.close()

    total = sum(item["lineTotal"] for item in cart_items)

    return render_template(
        "cart.html",
        categories=categories,
        cart_items=cart_items,
        total=total
    )

@app.route("/update-quantity", methods=["POST"])
def update_quantity():
    item_id = request.form.get("itemId", type=int)
    change = request.form.get("change", type=int)   # +1 or -1

    conn = get_db_connection()
    cursor = conn.cursor()

    # MAX(1, ...) stops the quantity from ever dropping below 1
    cursor.execute(
        "UPDATE cart SET quantity = MAX(1, quantity + ?) WHERE itemId = ?",
        (change, item_id)
    )

    conn.commit()
    conn.close()

    return redirect(url_for("cart"))


@app.route("/remove-from-cart", methods=["POST"])
def remove_from_cart():
    item_id = request.form.get("itemId", type=int)

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("DELETE FROM cart WHERE itemId = ?", (item_id,))

    conn.commit()
    conn.close()

    return redirect(url_for("cart"))


@app.route("/add-to-cart", methods=["POST"])
def add_to_cart():
    book_id = request.form.get("bookId", type=int)
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT itemId FROM cart WHERE bookId = ?", (book_id,))
    existing = cursor.fetchone()

    if existing:
        cursor.execute(
            "UPDATE cart SET quantity = quantity + 1 WHERE bookId = ?",
            (book_id,)
        )
    else:
        cursor.execute(
            "INSERT INTO cart (bookId, quantity) VALUES (?, 1)",
            (book_id,)
        )

    conn.commit()
    conn.close()

    if request.headers.get("X-Requested-With") == "fetch":
        return jsonify(count=get_cart_count())   

    return redirect(url_for("cart"))             

@app.context_processor
def inject_cart_count():
    conn = get_db_connection()
    row = conn.execute(
        "SELECT COALESCE(SUM(quantity), 0) AS count FROM cart"
    ).fetchone()
    conn.close()
    return {"cart_count": row["count"]}

@app.errorhandler(Exception)
def handle_error(e):
    return render_template("error.html", error=e), 500

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port, debug=True)
