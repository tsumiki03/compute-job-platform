# 計算ジョブ実行Webアプリケーション

Pythonプログラムと入力ファイルをブラウザから登録し、非同期で計算して結果を取得するための個人用アプリケーションです。

**Phase 1（開発基盤）は実装済み**です。起動確認画面と自動テストを利用できます。ファイルの受付とジョブ管理は未実装です。

**Phase 2（計算実行）は実装済み、本人の受け入れ待ち**です。[実装計画](docs/implementation-plan.md)に沿って同期実行を追加しました。Webからは実行できません。Phase 3以降は別途着手を決めます。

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

全コマンドの終了コードが0で、差分マイグレーションがなく、テストがOKになることを確認します。初期画面と計算実行を検証します。計算テストは専用コードと一時領域を使用します。

## プロジェクト文書

- [構想と開発目的](docs/vision.md)
- [承認済み要求・段階別の完了条件](docs/requirements.md)
- [アーキテクチャと技術選定](docs/architecture.md)
- [計算プログラムの入出力規約](docs/job-interface.md)
- [Codex向け開発ルール](AGENTS.md)

## Phase 2 の本人確認

Linuxの非root環境で、事前に [専用コードと入力](examples/phase2/) を確認してください。子プロセスは本人と同じ権限で動きます。OSによる隔離、リソース制限、タイムアウトはありません。未確認のコードは実行しないでください。

```sh
uv run python -m examples.phase2.run_acceptance
```

倍率2・3の計算、出力なし、途中結果を残す例外、サブディレクトリの違反を順番に確認します。後半3件は計算失敗が期待値です。全件一致なら `PASS 5/5  FAIL 0`、終了コード0になります。[期待値](docs/implementation-plan.md)と表示された確認先を照合してください。`var/acceptance/` の下に毎回新しいディレクトリを作り、ケースごとに取得結果を残します。

Pythonからは `from calculation import run_calculation` で読み込み、`with run_calculation(program, inputs) as result:` を使います。program はバイナリストリーム、inputs は検証済みの名前からバイナリストリームへの辞書です。呼び出し元がストリームを閉じます。結果の `result.outputs` に含まれる各 `path` は with 内でのみ読み取れます。`result.possibly_incomplete` が真なら途中結果の可能性があります。[設計](docs/architecture.md)と[入出力規約](docs/job-interface.md)も参照してください。

[Phase 2 の受け入れ基準別の自動検証結果](docs/phase2-verification.md)
