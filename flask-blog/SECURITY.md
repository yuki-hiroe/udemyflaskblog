# セキュリティ対策まとめ

このドキュメントは、Flaskブログアプリ（`flask-blog`）に実装したセキュリティ対策を整理したものです。
対象ファイルは主に `myapp.py` と `templates/` 配下です。

---

## 目次

1. [認証（パスワード管理）](#1-認証パスワード管理)
2. [認可（アクセス制御）](#2-認可アクセス制御)
3. [CSRF対策](#3-csrf対策)
4. [破壊的操作のPOST化](#4-破壊的操作のpost化)
5. [ファイルアップロードの保護](#5-ファイルアップロードの保護)
6. [セッション／クッキーの保護](#6-セッションクッキーの保護)
7. [秘密情報の環境変数化](#7-秘密情報の環境変数化)
8. [デバッグモードの制御](#8-デバッグモードの制御)
9. [エラーハンドリング](#9-エラーハンドリング)
10. [入力値の検証](#10-入力値の検証)
11. [XSS対策](#11-xss対策)
12. [本番デプロイ時のチェックリスト](#12-本番デプロイ時のチェックリスト)

---

## 1. 認証（パスワード管理）

- パスワードは平文で保存せず、`werkzeug.security.generate_password_hash` で**ハッシュ化**して保存。
- 照合は `check_password_hash` を使用。
- ログイン失敗時のメッセージは「ユーザー名またはパスワードが正しくありません」に統一し、**ユーザー列挙**（どちらが間違っているか）を防止。

```python
# 登録時
hashed_password = generate_password_hash(password)
# 認証時
if user and check_password_hash(user.password, password):
    login_user(user, remember=True)
```

---

## 2. 認可（アクセス制御）

ログイン必須と、管理者限定の2段階で保護しています。

- `@login_required`（Flask-Login）: ログインしていなければログイン画面へリダイレクト。
- `@admin_required`（自作デコレータ）: ログイン済みかつ `role == "admin"` のみ許可。それ以外は **403**。

```python
def admin_required(f):
    @wraps(f)
    @login_required
    def decorated(*args, **kwargs):
        if current_user.role != "admin":
            abort(403)
        return f(*args, **kwargs)
    return decorated
```

| ルート | 保護レベル |
|---|---|
| `/`（hello） | 公開 |
| `/index`, `/<id>`（read_more） | ログイン必須 |
| `/create`, `/<id>/update`, `/<id>/delete`, `/admin` | 管理者のみ |

これにより、一般ユーザーが投稿の作成・編集・削除・管理画面にアクセスできない（**権限昇格・IDORの防止**）。

---

## 3. CSRF対策

- `Flask-WTF` の `CSRFProtect` を有効化し、全POSTリクエストでトークン検証を必須化。
- すべてのフォームに隠しフィールドを追加。

```python
csrf = CSRFProtect(app)
```

```html
<form method="post">
    <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
    ...
</form>
```

対象フォーム: ログイン / サインアップ / 記事作成 / 記事更新 / 記事削除。
トークンが無い・不正なPOSTは **400** で拒否される。

---

## 4. 破壊的操作のPOST化

- 記事削除を **GET → POST** に変更。
- GET削除は、リンククリックや `<img src>`、プリフェッチだけで実行され得るため危険だった。
- 削除ボタンはCSRFトークン付きのフォーム＋確認ダイアログに変更。

```html
<form action="/{{ post.id }}/delete" method="post"
      onsubmit="return confirm('この投稿を削除しますか？');">
    <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
    <button type="submit" class="btn btn-sm btn-danger">削除</button>
</form>
```

---

## 5. ファイルアップロードの保護

- `secure_filename()` でファイル名を無害化し、**パストラバーサル**（`../../` など）を防止。
- 拡張子を `.png / .jpg / .jpeg / .webp` に限定。
- `MAX_CONTENT_LENGTH = 5MB` でアップロードサイズを制限し、巨大ファイルによる **DoS** を防止（超過時は 413）。

```python
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024

file_name = secure_filename(file.filename)
file.save(os.path.join(app.static_folder, "img", file_name))
```

> 補足: さらに堅牢にするなら、拡張子だけでなく実ファイルの中身（MIME/マジックナンバー）の検証や、UUIDによるファイル名の再生成（上書き防止）も検討。

---

## 6. セッション／クッキーの保護

クッキーに安全属性を付与。

```python
app.config['SESSION_COOKIE_HTTPONLY'] = True   # JSからの読み取り防止（XSS緩和）
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'  # クロスサイト送信を抑制（CSRF緩和）
app.config['SESSION_COOKIE_SECURE'] = IS_PRODUCTION  # 本番(HTTPS)のみ有効
app.config['REMEMBER_COOKIE_HTTPONLY'] = True
app.config['REMEMBER_COOKIE_SAMESITE'] = 'Lax'
app.config['REMEMBER_COOKIE_SECURE'] = IS_PRODUCTION
```

- `Secure` はHTTPS前提のため、開発（HTTP）では無効、本番でのみ有効化。

---

## 7. 秘密情報の環境変数化

ソースコードへのハードコードを排除。

```python
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret-key-change-me')

DB_INFO = {
    'user': os.getenv('DB_USER', 'postgres'),
    'password': os.getenv('DB_PASSWORD', ''),
    'host': os.getenv('DB_HOST', 'localhost'),
    'port': os.getenv('DB_PORT', '5432'),
    'name': os.getenv('DB_NAME', 'postgres'),
}
```

- `SECRET_KEY` は未設定だとセッション/CSRFが動かないため、開発用の固定フォールバックを用意。
  （`os.urandom(24)` のように起動ごとに変わる値は、再起動で全セッションが無効化され、複数プロセスで不整合になるため不採用）
- **本番では必ず環境変数で上書き**すること。

---

## 8. デバッグモードの制御

- 本番でWerkzeugデバッガが有効だと、**情報漏えいやRCE**につながる。
- `FLASK_ENV=production` のときは自動でデバッグを無効化。

```python
IS_PRODUCTION = os.getenv('FLASK_ENV') == 'production'
...
if __name__ == "__main__":
    app.run(debug=not IS_PRODUCTION)
```

---

## 9. エラーハンドリング

存在しないページや権限エラーで500やスタックトレースを露出させず、統一デザインのエラーページを表示。

```python
@app.errorhandler(403)  # 権限なし
@app.errorhandler(404)  # ページ・投稿が存在しない
@app.errorhandler(413)  # アップロード上限超過
```

- 投稿の取得は `Post.query.get_or_404(post_id)` を使用し、存在しないIDは **404**（従来はNoneアクセスで500になっていた）。

---

## 10. 入力値の検証

サインアップ時の検証を追加。

- ユーザー名・パスワードの空チェック。
- ユーザー名: 3〜100文字。
- パスワード: 8〜100文字。
- ユーザー名の重複を事前チェック（`unique`制約違反による500を防止）。

---

## 11. XSS対策

- テンプレートエンジン Jinja2 の**自動エスケープ**が有効なため、`{{ }}` 経由の出力は自動的にエスケープされる。
- ユーザー入力を `| safe` で出力していないため、現状XSSのリスクは低い。
- 本文の改行表示は HTML ではなく CSS の `white-space: pre-wrap` で実現し、生HTMLの混入を避けている。

---

## 12. 本番デプロイ時のチェックリスト

```bash
# 必須の環境変数
export FLASK_ENV=production                 # debug無効・Secureクッキー有効
export SECRET_KEY="<推測不能な長いランダム文字列>"
export DB_USER=<user>
export DB_PASSWORD=<strong-password>
export DB_HOST=<host>
export DB_PORT=5432
export DB_NAME=<db>
```

- [ ] `FLASK_ENV=production` を設定した
- [ ] `SECRET_KEY` を安全な値に設定した
- [ ] DB認証情報を環境変数で設定し、DBに強固なパスワードを設定した
- [ ] HTTPSで配信している（`Secure` クッキーが機能する前提）
- [ ] 開発用サーバ（`app.run`）ではなく本番用WSGI（gunicorn等）で起動している
- [ ] 管理者アカウントは `flask --app myapp create-admin <user> <pass>` で作成した

---

## 対応状況サマリ

| 分類 | 対策 | 状態 |
|---|---|---|
| 認証 | パスワードハッシュ化 | 対応済み |
| 認可 | ログイン必須／管理者限定 | 対応済み |
| CSRF | Flask-WTFでトークン検証 | 対応済み |
| CSRF | 削除をPOST化 | 対応済み |
| アップロード | secure_filename／拡張子制限／サイズ上限 | 対応済み |
| セッション | HttpOnly / SameSite / Secure | 対応済み |
| 秘密情報 | SECRET_KEY・DB情報の環境変数化 | 対応済み |
| 運用 | 本番でdebug無効化 | 対応済み |
| 可用性 | 404/403/413エラーページ | 対応済み |
| 入力検証 | サインアップのバリデーション | 対応済み |
| XSS | Jinja2自動エスケープ | 対応済み |

### 今後の強化候補（任意）

- アップロード画像の中身（MIME）検証・ファイル名のUUID化。
- ログイン試行回数のレート制限（ブルートフォース対策）。
- パスワード強度ポリシーの強化。
- セキュリティ関連HTTPヘッダの付与（`Flask-Talisman` 等）。
