# Phase 2 自動検証結果

Linux、非root、Python 3.12。READMEの検証5コマンド成功。19テスト（既存画面1件を含む）が成功し、マイグレーション差分なし。[要求仕様](requirements.md)の38項目を以下に対応づけた。根拠は [calculation/tests](../calculation/tests/) のテストメソッド名。

| ID | 判定 | テストと確認内容 |
|---|---|---|
| AC-01 | 合格 | test_copies、test_cases で main.py と複数入力の配置・名前を確認 |
| AC-02 | 合格 | test_copies の子プロセス開始時に空の output を確認 |
| AC-03 | 合格 | test_cases で result.csv と summary.json の名前・内容を比較 |
| AC-04 | 合格 | test_copies で全バイト値を含む複数チャンクの内容とサイズが一致 |
| AC-05 | 合格 | test_empty で空の通常ファイル1件を取得 |
| AC-06 | 合格 | test_copies で作業直下の temp を除外 |
| AC-07 | 合格 | test_empty、test_parallel で終了コード3、7と異常終了を確認 |
| AC-08 | 合格 | test_empty、test_cases で終了コード0、出力なし |
| AC-09 | 合格 | test_empty で異常終了のみ |
| AC-10 | 合格 | test_cases で例外後に partial.txt を取得 |
| AC-11 | 合格 | test_mixed で sub と配下を除外 |
| AC-12 | 合格 | test_mixed で入力へのリンクを除外。種別検査と open の両方でリンク追跡を無効化 |
| AC-13 | 合格 | test_mixed で適合分のみ取得 |
| AC-14 | 合格 | test_mixed で全件違反時は規約違反のみ、結果なし |
| AC-15 | 合格 | test_mixed で異常終了と規約違反を併記し結果を保持 |
| AC-16a | 合格 | test_read_failure で b の読取失敗後も a、c を取得 |
| AC-16b | 合格 | test_read_failure で64 KiB読取後の障害時に b を除外し名前と原因を保持 |
| AC-16c | 合格 | test_global_failure で保持先の確保・書込、一覧取得の障害時に結果なし。既存の診断を保持 |
| AC-17 | 合格 | test_mixed、test_cases で失敗と不完全の可能性を判別 |
| AC-18 | 合格 | test_copies で日本語、途中の空白、拡張子なし、隠しファイルの名前を保持 |
| AC-19 | 合格 | test_copies で A と a を別々に取得 |
| AC-20 | 合格 | test_forbidden で禁止形式を直接検証し、test_mixed で末尾ピリオドを除外 |
| AC-21 | 合格 | test_copies、test_forbidden で255バイトを取得し256バイトを拒否 |
| AC-22 | 合格 | test_copies で作業パスと警告を別々に取得 |
| AC-23 | 合格 | test_parallel、test_cases で異常終了時も両ログを取得 |
| AC-24 | 合格 | test_copies で警告を出して成功 |
| AC-25 | 合格 | test_boundary で262143、262144バイトを全量保持 |
| AC-26 | 合格 | test_boundary、test_parallel で上限超過時に先頭・末尾各128 KiBと省略フラグを確認 |
| AC-27 | 合格 | test_one_log で stdout のみ省略し stderr は全量保持 |
| AC-28 | 合格 | test_parallel で各4 MiBを排出し指定コード7で終了。test_one_log で超過時の正常終了も確認 |
| AC-29 | 合格 | test_copies で入力コピー変更後も原本一致 |
| AC-30 | 合格 | test_repeat で異なる入力名、結果名、ログの混入なし |
| AC-31 | 合格 | test_prepare_start で準備途中の不正入力を検出し作業領域を破棄 |
| AC-32 | 合格 | test_prepare_start で起動失敗のみ、終了コードなし |
| AC-33 | 合格 | test_copies で結果参照時には作業領域が消失、with 終了時に保持領域も消失 |
| AC-34 | 合格 | test_mixed、test_read_failure、test_global_failure で失敗時も作業パス消失 |
| AC-35 | 合格 | test_cleanup で破棄失敗時も結果とログを保持 |
| AC-36 | 合格 | test_cleanup で異常終了、規約違反、破棄失敗を同時に確認 |

起動・読み取り・保持先・破棄の障害はモックで再現した。実ディスク枯渇や強制停止は試していない。追加で出力先の置き換え、FIFO、UTF-8分断・不正バイト、架空の認証情報の非継承、呼び出し側例外と保持領域の後処理失敗を検証した。WebのURL設定は初期画面のみ。

本人確認用スクリプトは一時コピーで2回実行し、どちらも5件合格、保存先が別であることを確認した。本人もスクリプトを実行し、問題がないことを確認して受け入れを完了した。[再現手順](../README.md)を参照。
