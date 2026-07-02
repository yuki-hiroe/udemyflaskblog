from flask import Flask, render_template, request, redirect, url_for, abort
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import UserMixin, LoginManager, login_user, login_required, logout_user, current_user
from flask_wtf import CSRFProtect
from datetime import datetime
from functools import wraps
import pytz
import os
import click
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

# タイムゾーンの設定と、現在時刻を返すヘルパー（呼び出しごとに評価される）
JST = pytz.timezone('Asia/Tokyo')
def current_time():
    return datetime.now(JST)

app = Flask(__name__)

# 本番環境かどうか（環境変数 FLASK_ENV=production で本番扱い）
IS_PRODUCTION = os.getenv('FLASK_ENV') == 'production'

# セキュリティキーの設定。本番環境では必ず環境変数 SECRET_KEY を設定すること
# （未設定だとセッション/CSRFが動かないため、開発用の固定フォールバックを用意）
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret-key-change-me')

# アップロード画像のサイズ上限（5MB）。超過時は 413 が返る
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024

# セッション/Remember クッキーの安全属性
# Secure はHTTPS前提のため、本番でのみ有効化（開発のHTTPで無効にならないように）
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SESSION_COOKIE_SECURE'] = IS_PRODUCTION
app.config['REMEMBER_COOKIE_HTTPONLY'] = True
app.config['REMEMBER_COOKIE_SAMESITE'] = 'Lax'
app.config['REMEMBER_COOKIE_SECURE'] = IS_PRODUCTION

# CSRF対策を有効化（全POSTフォームで csrf_token が必須になる）
csrf = CSRFProtect(app)
# ログインビューの設定。ログインを管理システム
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'


# 管理者(role=admin)のみアクセスを許可するデコレータ
def admin_required(f):
    @wraps(f)
    @login_required
    def decorated(*args, **kwargs):
        if current_user.role != "admin":
            abort(403)
        return f(*args, **kwargs)
    return decorated

# データベースの設定（接続情報は環境変数から取得。未設定時は開発用のデフォルト）
db = SQLAlchemy()
DB_INFO = {
    'user': os.getenv('DB_USER', 'postgres'),
    'password': os.getenv('DB_PASSWORD', ''),
    'host': os.getenv('DB_HOST', 'localhost'),
    'port': os.getenv('DB_PORT', '5432'),
    'name': os.getenv('DB_NAME', 'postgres'),
}
SQLALCHEMY_DATABASE_URI = 'postgresql+psycopg://{user}:{password}@{host}:{port}/{name}'.format(**DB_INFO)
app.config['SQLALCHEMY_DATABASE_URI'] = SQLALCHEMY_DATABASE_URI
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db.init_app(app)
# マイグレーションの設定
migrate = Migrate(app, db)

# 現在のユーザーを識別するための関数
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# SQLAlchemyモデルの定義
class Post(db.Model):
    __tablename__ = 'posts'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    body = db.Column(db.String(1000), nullable=False, default='')
    author = db.Column(db.String(100), nullable=False)
    # 作成時刻・最終編集時刻（関数を渡すことで、行の作成／更新のたびに現在時刻が入る）
    created_at = db.Column(db.DateTime, nullable=False, default=current_time)
    updated_at = db.Column(db.DateTime, nullable=False, default=current_time, onupdate=current_time)
    # 画像のパスを保存するカラム、null許容にする
    img_path = db.Column(db.String(100), nullable=True)

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), nullable=False, unique=True)
    password = db.Column(db.String(512), nullable=False)
    role = db.Column(db.String(100), nullable=False, default='user')
    
class Error(Exception):
    pass

@app.errorhandler(Error)
def error_handler(error):
    return render_template("error.html", message=error.message)

@app.errorhandler(403)
def forbidden(_error):
    return render_template("error.html", message="このページにアクセスする権限がありません"), 403

@app.errorhandler(404)
def not_found(_error):
    return render_template("error.html", message="お探しのページや投稿は見つかりませんでした"), 404

@app.errorhandler(413)
def too_large(_error):
    return render_template("error.html", message="アップロードできるファイルサイズの上限（5MB）を超えています"), 413

@app.route("/")
def hello():
    return render_template("hello.html")

@app.route("/index")
@login_required # ログインが必要なページに対して、ログインが必要なことを示す
def index():
    posts = Post.query.all()
    return render_template("index.html", posts=posts)

# Read More
@app.route("/<int:post_id>", methods=["GET"])
@login_required # ログインが必要なページに対して、ログインが必要なことを示す
def read_more(post_id):
    post = Post.query.get_or_404(post_id)
    return render_template("read_more.html", post=post)

# URLに数字を指定すると、その数字に対応する投稿を表示する
# Create Post
@app.route("/create", methods=["GET", "POST"])
@admin_required # 管理者のみ投稿を作成できる
def create():
    if request.method == "POST":
        title = request.form.get("title")
        body = request.form.get("body")
        file = request.files.get("img")
        if file and file.filename.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
            file_name = secure_filename(file.filename)
            file.save(os.path.join(app.static_folder, "img", file_name))
        else:
            return render_template("error.html", message="画像ファイルをアップロードしてください")
        author = request.form.get("author")
        # データベースに登録
        post = Post(title=title, body=body, author=author, img_path=file_name)
        db.session.add(post)
        db.session.commit()
        return redirect(url_for("admin"))
    elif request.method == "GET":
        return render_template("create.html", method="GET")
    else:
        raise Error("Invalid request method")

# Update Post
@app.route("/<int:post_id>/update", methods=["GET", "POST"])
@admin_required # 管理者のみ投稿を編集できる
def update(post_id):
    if request.method == "POST":
        post = Post.query.get_or_404(post_id)
        post.title = request.form.get("title")
        post.body = request.form.get("body")
        post.author = request.form.get("author")
        file = request.files.get("img")
        # 新しい画像が選択された場合のみ保存し、ファイル名を更新する
        if file and file.filename:
            if file.filename.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                file_name = secure_filename(file.filename)
                file.save(os.path.join(app.static_folder, "img", file_name))
                post.img_path = file_name
            else:
                return render_template("error.html", message="画像ファイルをアップロードしてください")
        db.session.commit()
        return redirect(url_for("admin"))
    elif request.method == "GET":
        post = Post.query.get_or_404(post_id)
        return render_template("update.html", post=post)
    else:
        return render_template("error.html")

# Delete Post
@app.route("/<int:post_id>/delete", methods=["POST"])
@admin_required # 管理者のみ投稿を削除できる
def delete(post_id):
    post = Post.query.get_or_404(post_id)
    db.session.delete(post)
    db.session.commit()
    return redirect(url_for("admin"))

# Admin
@app.route("/admin")
@admin_required # 管理者のみアクセスできる
def admin():
    # データベースから投稿を取得
    posts = Post.query.all()
    return render_template("admin.html", posts=posts)

# サインアップ画面の表示
@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        if not username or not password:
            return render_template("error.html", message="ユーザー名またはパスワードが正しくありません")
        if User.query.filter_by(username=username).first():
            return render_template("error.html", message="すでに存在するユーザー名です")
        if len(password) < 8 or len(password) > 100:
            return render_template("error.html", message="パスワードは8文字以上100文字以内である必要があります")
        if len(username) < 3 or len(username) > 100:
            return render_template("error.html", message="ユーザー名は3文字以上100文字以内である必要があります")
        # パスワードをハッシュ化
        hashed_password = generate_password_hash(password)
        user = User(username=username, password=hashed_password)
        db.session.add(user)
        db.session.commit()
        return redirect(url_for("login"))
    elif request.method == "GET":
        return render_template("signup.html")
    else:
        raise Error("Invalid request method")

# ログイン画面の表示
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        # ユーザー名とパスワードを受け取り、ユーザー名をもとにデータベースからユーザー情報を取得
        username = request.form.get("username")
        password = request.form.get("password")
        user = User.query.filter_by(username=username).first() # ユーザー名をもとにデータベースからユーザー情報を取得
        # ユーザー情報が存在し、パスワードが正しい場合はログイン
        if user and check_password_hash(user.password, password):
            login_user(user, remember=True)
            if user.role == "admin":
                return redirect(url_for("admin"))
            return redirect(url_for("index"))
        return render_template("login.html", message="ユーザー名またはパスワードが正しくありません")
    elif request.method == "GET":
        return render_template("login.html")
    else:
        raise Error("Invalid request method")

# ログアウト
@app.route("/logout")
@login_required # ログインが必要なページに対して、ログインが必要なことを示す
def logout():
    logout_user()
    return redirect(url_for("login"))


# 管理者アカウントを作成するシードコマンド
# 使い方: flask --app myapp create-admin <ユーザー名> <パスワード>
@app.cli.command("create-admin")
@click.argument("username")
@click.argument("password")
def create_admin(username, password):
    """管理者(role=admin)ユーザーを作成する"""
    existing = User.query.filter_by(username=username).first()
    if existing:
        click.echo(f"ユーザー '{username}' は既に存在します。")
        return
    admin = User(
        username=username,
        password=generate_password_hash(password),
        role="admin",
    )
    db.session.add(admin)
    db.session.commit()
    click.echo(f"管理者アカウント '{username}' を作成しました。")


if __name__ == "__main__":
    # 本番(FLASK_ENV=production)ではデバッガを無効化する
    app.run(debug=not IS_PRODUCTION)
    

# データベースのカラムの形式を変更を反映させるためには、以下のコマンドを実行（マイグレーション）
# flask --app myapp db migrate
# flask --app myapp db upgrade

# 画像アップロードの機能を追加するためには
# 1. 画像情報の取得
# 2. 画像ファイル名の取得
# 3. データベースにファイル名を保存
# 4. 画像を保存する
