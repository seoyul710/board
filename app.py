import html
import sqlite3

from flask import Flask, redirect, render_template, request, session, url_for


app = Flask(__name__)
app.secret_key = "ronaldosiuu"

def get_db():
    conn = sqlite3.connect("board.db")
    return conn


def init_db():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            author_id INTEGER NOT NULL
        )
        """
    )

    conn.commit()
    conn.close()


def page(title, body):
    if "user_id" in session:
        login_menu = (
            "<p>로그인: "
            + html.escape(session["username"])
            + " | <a href='/logout'>로그아웃</a></p>"
        )
    else:
        login_menu = "<p><a href='/login'>로그인</a> | <a href='/register'>회원가입</a></p>"

    return (
        "<!doctype html><html lang='ko'><head><meta charset='utf-8'>"
        + "<title>"
        + html.escape(title)
        + "</title></head><body>"
        + "<h1><a href='/'>게시판</a></h1>"
        + login_menu
        + "<hr>"
        + body
        + "</body></html>"
    )


@app.route("/")
def index():
    keyword = request.args.get("q", "").strip()
    conn = get_db()
    cursor = conn.cursor()

    if keyword:
        cursor.execute(
            """
            SELECT posts.id, posts.title, users.username
            FROM posts
            JOIN users ON posts.author_id = users.id
            WHERE posts.title LIKE ? OR posts.content LIKE ?
            ORDER BY posts.id DESC
            """,
            ("%" + keyword + "%", "%" + keyword + "%"),
        )
    else:
        cursor.execute(
            """
            SELECT posts.id, posts.title, users.username
            FROM posts
            JOIN users ON posts.author_id = users.id
            ORDER BY posts.id DESC
            """
        )

    posts = cursor.fetchall()
    conn.close()

    body = """
    <h2>글 목록</h2>
    <form method="get" action="/">
        <input type="text" name="q" placeholder="제목 또는 내용 검색">
        <button type="submit">검색</button>
    </form>
    <p><a href="/posts/new">글쓰기</a></p>
    <table border="1">
        <tr><th>번호</th><th>제목</th><th>작성자</th></tr>
    """

    for post in posts:
        body += (
            "<tr><td>"
            + str(post[0])
            + "</td><td><a href='/posts/"
            + str(post[0])
            + "'>"
            + html.escape(post[1])
            + "</a></td><td>"
            + html.escape(post[2])
            + "</td></tr>"
        )

    body += "</table>"
    if keyword:
        body += "<p>검색어: " + html.escape(keyword) + "</p>"
    if not posts:
        body += "<p>글이 없습니다.</p>"

    return page("글 목록", body)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("register.html")

    username = request.form["username"].strip()
    password = request.form["password"]

    if not username or not password:
        return "아이디와 비밀번호를 모두 입력하세요."

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
    user = cursor.fetchone()

    if user:
        conn.close()
        return "이미 사용 중인 아이디입니다."

    cursor.execute(
        "INSERT INTO users (username, password) VALUES (?, ?)",
        (username, password),
    )
    conn.commit()
    conn.close()
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("login.html")

    username = request.form["username"].strip()
    password = request.form["password"]

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM users WHERE username = ? AND password = ?",
        (username, password),
    )
    user = cursor.fetchone()
    conn.close()

    if user:
        session["user_id"] = user[0]
        session["username"] = user[1]
        return redirect(url_for("index"))

    return "아이디 또는 비밀번호가 틀렸습니다."


@app.route("/logout")
def logout():
    session.pop("user_id", None)
    session.pop("username", None)
    return redirect(url_for("index"))


@app.route("/posts/new", methods=["GET", "POST"])
def create_post():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if request.method == "GET":
        return render_template("write.html")

    title = request.form["title"].strip()
    content = request.form["content"].strip()

    if not title or not content:
        return "제목과 내용을 모두 입력하세요."

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO posts (title, content, author_id) VALUES (?, ?, ?)",
        (title, content, session["user_id"]),
    )
    conn.commit()
    conn.close()
    return redirect(url_for("index"))


@app.route("/posts/<int:post_id>")
def post_detail(post_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT posts.id, posts.title, posts.content, posts.author_id, users.username
        FROM posts
        JOIN users ON posts.author_id = users.id
        WHERE posts.id = ?
        """,
        (post_id,),
    )
    post = cursor.fetchone()
    conn.close()

    if post is None:
        return "글을 찾을 수 없습니다.", 404

    body = (
        "<h2>"
        + html.escape(post[1])
        + "</h2><p>작성자: "
        + html.escape(post[4])
        + "</p><p>"
        + html.escape(post[2]).replace("\n", "<br>")
        + "</p><p><a href='/'>목록</a></p>"
    )

    if session.get("user_id") == post[3]:
        body += (
            "<p><a href='/posts/"
            + str(post_id)
            + "/edit'>수정</a></p>"
            + "<form method='post' action='/posts/"
            + str(post_id)
            + "/delete'><button type='submit'>삭제</button></form>"
        )

    return page("글 조회", body)


@app.route("/posts/<int:post_id>/edit", methods=["GET", "POST"])
def edit_post(post_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM posts WHERE id = ?", (post_id,))
    post = cursor.fetchone()

    if post is None:
        conn.close()
        return "글을 찾을 수 없습니다.", 404

    if post[3] != session["user_id"]:
        conn.close()
        return "자신이 작성한 글만 수정할 수 있습니다.", 403

    if request.method == "GET":
        conn.close()
        body = (
            "<h2>글 수정</h2><form method='post'>"
            + "<p>제목: <input type='text' name='title' value='"
            + html.escape(post[1], quote=True)
            + "' required></p><p>내용:</p><textarea name='content' rows='10' cols='50' required>"
            + html.escape(post[2])
            + "</textarea><p><button type='submit'>수정</button></p></form>"
        )
        return page("글 수정", body)

    title = request.form["title"].strip()
    content = request.form["content"].strip()

    if not title or not content:
        conn.close()
        return "제목과 내용을 모두 입력하세요."

    cursor.execute(
        "UPDATE posts SET title = ?, content = ? WHERE id = ?",
        (title, content, post_id),
    )
    conn.commit()
    conn.close()
    return redirect(url_for("post_detail", post_id=post_id))


@app.route("/posts/<int:post_id>/delete", methods=["POST"])
def delete_post(post_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "DELETE FROM posts WHERE id = ? AND author_id = ?",
        (post_id, session["user_id"]),
    )
    conn.commit()
    conn.close()
    return redirect(url_for("index"))


def main():
    init_db()
    app.run(debug=True)


if __name__ == "__main__":
    main()
