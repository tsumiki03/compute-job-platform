# 計算ジョブ実行Webアプリケーション

Pythonプログラムと入力ファイルをブラウザから登録し、非同期で計算して結果を取得するための個人用アプリケーションです。

**Phase 1（開発基盤）は実装済み**です。起動確認画面と自動テストを利用できます。ファイルの受付、ジョブ管理、計算実行は未実装です。

**Phase 2（計算実行）は仕様・受け入れ基準・設計・実装計画を承認済み**です。新規セッションでは [開発ルール](AGENTS.md) と [Phase 2実装計画](docs/implementation-plan.md) を読み、作業ブランチ `phase2/calculation-execution` で段階Bから開始してください。Phase 3以降は別途着手を決めます。

## ローカル環境の構築

LinuxでuvとPython 3.12系を使用します。uvがPythonや依存関係を取得する場合はネットワーク接続が必要です。Dockerや外部DBは不要です。リポジトリのルートで実行してください。

通常のuvキャッシュに書き込めない環境では、各ターミナルで先に `export UV_CACHE_DIR="$PWD/var/uv-cache"` を実行してください。

```sh
uv sync --locked
uv run python manage.py migrate
```

依存関係は `.venv/`、開発用SQLiteは `var/db.sqlite3` に作成されます。現段階のマイグレーションはDjango標準のcontenttypesのみです。将来のファイル保存先は `var/media/` です。これらはGit管理外です。

## 起動と確認

```sh
uv run python manage.py runserver 127.0.0.1:8000
```

[初期画面](http://127.0.0.1:8000/) に「計算ジョブ実行基盤」「開発用Webサーバーが起動しています。」と表示されれば成功です。別のターミナルからも確認できます。

```sh
curl -fsS http://127.0.0.1:8000/
```

停止は起動したターミナルで Ctrl+C を押します。デバッグ設定と開発用の既定キーを使用するため、本人のPCのループバックに限定し、外部に公開しないでください。キーは環境変数 `DJANGO_SECRET_KEY` で変更できます。

## 検証

```sh
uv run ruff check .
uv run ruff format --check .
uv run python manage.py check
uv run python manage.py makemigrations --check --dry-run
uv run python manage.py test
```

全コマンドの終了コードが0で、差分マイグレーションがなく、テストがOKになることを確認します。現在のテストはトップページのHTTP応答、テンプレートと表示文言を検証します。

## プロジェクト文書

- [構想と開発目的](docs/vision.md)
- [承認済み要求・段階別の完了条件](docs/requirements.md)
- [アーキテクチャと技術選定](docs/architecture.md)
- [計算プログラムの入出力規約](docs/job-interface.md)
- [Codex向け開発ルール](AGENTS.md)
