# ひろの開発ブログ（Flask Blog）

Flask で作成したシンプルなブログアプリです。記事の投稿・編集・削除（管理者のみ）、ユーザー登録・ログイン、画像アップロードに対応しています。UI は Bootstrap 5 ベースで、全ページ統一感のあるモダンなデザインにしています。

---

## 主な機能

- 記事の一覧表示・詳細表示
- 記事の作成・編集・削除（**管理者のみ**）
- ユーザー登録（サインアップ）／ログイン／ログアウト
- ロール（`admin` / `user`）によるアクセス制御
- 記事への画像アップロード（png / jpg / jpeg / webp）
- 作成日時・最終編集時刻の自動記録
- 管理者作成用の CLI コマンド
- セキュリティ対策（CSRF・認可・アップロード制限など。詳細は [SECURITY.md](./SECURITY.md)）

---

## 技術スタック

| 分類 | 使用技術 |
|---|---|
| 言語 | Python 3.12 |
| フレームワーク | Flask 3.1 |
| DB | PostgreSQL |
| ORM / マイグレーション | SQLAlchemy / Flask-Migrate (Alembic) |
| 認証 | Flask-Login |
| CSRF対策 | Flask-WTF |
| DBドライバ | psycopg 3 |
| フロント | Bootstrap 5 |

---

## ディレクトリ構成

```
flask-blog/
├── myapp.py              # アプリ本体（モデル・ルーティング・CLIコマンド）
├── requirements.txt      # 依存パッケージ
├── README.md             # このファイル
├── SECURITY.md           # セキュリティ対策まとめ
├── migrations/           # Flask-Migrate（Alembic）のマイグレーション
├── static/
│   ├── css/style.css     # ランディングページ用のスタイル
│   └── img/              # アップロード画像の保存先
└── templates/            # Jinja2 テンプレート
    ├── base.html         # 共通レイアウト
    ├── hello.html        # ランディングページ
    ├── index.html        # 記事一覧
    ├── read_more.html    # 記事詳細
    ├── create.html       # 記事作成
    ├── update.html       # 記事編集
    ├── admin.html        # 管理画面
    ├── login.html        # ログイン
    ├── signup.html       # サインアップ
    └── error.html        # エラーページ
```

---

## セットアップ

### 1. 前提

- Python 3.12
- PostgreSQL が起動していること

### 2. 仮想環境と依存パッケージ

```bash
# 仮想環境の作成・有効化
python3 -m venv venv
source venv/bin/activate        # Windows は venv\Scripts\activate

# 依存パッケージのインストール
pip install -r requirements.txt
```

### 3. 環境変数

開発時は未設定でも動作しますが（開発用デフォルトを使用）、本番では必ず設定してください。

```bash
export SECRET_KEY="推測不能な長いランダム文字列"
export DB_USER=postgres
export DB_PASSWORD=your_password
export DB_HOST=localhost
export DB_PORT=5432
export DB_NAME=postgres
# 本番運用時のみ（debug無効・Secureクッキー有効になる）
export FLASK_ENV=production
```

### 4. データベースのマイグレーション

```bash
flask --app myapp db upgrade
```

> 新しくDBを初期化する場合は `flask --app myapp db migrate -m "init"` → `db upgrade` の順で実行します。

---

## 起動方法

```bash
flask --app myapp run
```

ブラウザで <http://127.0.0.1:5000/> にアクセスします。

> 補足: `python myapp.py` でも起動できます（`FLASK_ENV=production` でなければデバッグモードで起動）。

---

## 管理者アカウントの作成

記事の作成・編集・削除や管理画面は**管理者のみ**が利用できます。管理者は以下の CLI コマンドで作成します。

```bash
flask --app myapp create-admin <ユーザー名> <パスワード>
```

例:

```bash
flask --app myapp create-admin admin StrongPass123
```

- パスワードはハッシュ化して保存されます。
- 同名ユーザーが既に存在する場合は作成をスキップします。

---

## ルーティング一覧

| メソッド | パス | 説明 | アクセス制御 |
|---|---|---|---|
| GET | `/` | ランディングページ | 公開 |
| GET | `/index` | 記事一覧 | ログイン必須 |
| GET | `/<post_id>` | 記事詳細 | ログイン必須 |
| GET/POST | `/create` | 記事作成 | 管理者のみ |
| GET/POST | `/<post_id>/update` | 記事編集 | 管理者のみ |
| POST | `/<post_id>/delete` | 記事削除 | 管理者のみ |
| GET | `/admin` | 管理画面 | 管理者のみ |
| GET/POST | `/signup` | ユーザー登録 | 公開 |
| GET/POST | `/login` | ログイン | 公開 |
| GET | `/logout` | ログアウト | ログイン必須 |

---

## データモデル

### Post（記事）

| カラム | 型 | 説明 |
|---|---|---|
| id | Integer | 主キー |
| title | String(100) | タイトル |
| body | String(1000) | 本文 |
| author | String(100) | 作者名 |
| created_at | DateTime | 作成日時（JST） |
| updated_at | DateTime | 最終編集日時（更新時に自動更新） |
| img_path | String(100) | 画像ファイル名（任意） |

### User（ユーザー）

| カラム | 型 | 説明 |
|---|---|---|
| id | Integer | 主キー |
| username | String(100) | ユーザー名（一意） |
| password | String(512) | ハッシュ化パスワード |
| role | String(100) | 権限（`user` / `admin`） |

---

## セキュリティ

CSRF対策、認可、ファイルアップロード制限、セッションクッキーの保護などを実装しています。
詳細は [SECURITY.md](./SECURITY.md) を参照してください。

---

## ライセンス

学習用プロジェクトです。
