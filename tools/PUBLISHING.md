# 分離配布の公開手順

公開担当がこの手順と版ごとの台帳を照合する。通常はmainの `publish-distribution.yml` を使い、PR CIで検査した同じZIPを昇格させる。公開時に作り直さない。タグpushの `release.yml` はビルド/検査だけで、Releaseへ添付しない。

## 1. 最終レビュー前に形を揃える

対象機能と見送り、full/main/runtime、日英説明書、[Runtimeの条項適用判断](RUNTIME_DISTRIBUTION_ASSESSMENT.md)、公開範囲JSONを揃える。既存全部入りへの承認や「SDKではない」との表示だけを、分離配布の条件確認へ流用しない。

積み重ねたPRは、先行PRを合流して後続のbaseをmainへ変更し、競合を解消する。**base/headが確定してから最終Approveを依頼する。** 後でbaseやcommitを変更すると、内容が同じでも再Approveが必要になることがある。候補README・説明書候補の閲覧方法・配布物・未完をレビュー依頼へ添える。OSS範囲の承認を機能全体の保証として扱わない。

内部PR/mainのrelease-scope CIで、公開処理の回帰とActions tokenによる権限APIの読取りを確認する。fork PRはそのAPI検査を除いて回帰を通す。担当者のIDと実権限はログでも確認する。`--check-access` は認証情報を出さず、公開操作もしない。

## 2. 同じ成果物で導入を検査する

成功した同一repoのrelease PR CIのrun IDと、最終head SHAを固定する。artifactの有効期限と、3ZIPのCRC/サイズ/SHA/ID/版/固定wheelを確認する。別runで再生成したZIPは、同名でも別の成果物として扱う。

同じZIPで本体+Runtimeの初回導入、全部入りの導入、旧版からの更新、本体再導入時の依存維持を検査する。Windowsでは短い専用の隔離プロファイルを使い、ユーザーの設定を試験台にしない。長い検査パスでの失敗は保存し、未使用の短いプロファイルで確認し直す。導入検査と布の品質検査は分ける。

manifest/JSONはUTF-8で読み書きし、子の配布元生成には `sys.executable` を使う。WindowsのUTF-8モード無効時にも日本語入りデータを通して検査する。

## 3. 最終承認・合流・タグ

maintainerが `asset_publication_approved=true` とし、公開後の `production_install_update_check` だけを残した最終候補についてCI/Approveを得て通常マージする。`ready` は本番導入確認までfalseを維持する。設定だけで公開は実行されない。

承認は各人の最新の有効状態を使い、対象SHAへのApproveと、そのユーザーIDに一致する**リポジトリのwrite/admin権限**をAPIで照合する。maintainはこのAPI上writeへ対応する。`author_association` は認証環境で見え方が変わるため許可条件に使わない。非権限者・古いSHA・失効承認、API障害・ID不一致には許可を与えない。[GitHubの権限API](https://docs.github.com/en/rest/collaborators/collaborators#get-repository-permissions-for-a-user)

既存権限の担当者が `v<本体版>` を現在mainへ用意し、初回Runtimeは `runtime-<runtime版>` も用意する。既存公開タグを移動せず、保護を変更/解除して通さない。runtimeタグも保護対象か事前に確認する。公開workflow自身はタグを作らない。

## 4. Actionsで事前検査し、同じ入力で公開する

mainのpublish-distributionを **mode=preflight** で実行し、固定した `tested_run_id` / `source_sha` を渡す。これが既定モード。Release作成/upload/edit、remote push、docs dispatchを行わず、成功時は `publication-preflight` artifactへ証拠を残す。取得・検査用のローカル作業領域は作成する。事前検査の待ち行列はrun IDごとに分け、本番公開・配信の待機枠を置き換えない。

事前検査と公開実行は同じ関門を通る。

1. 同じrepoの成功したrelease PR CIとsource、mainへ合流済みのPR、同headの有効な権限者の承認。
2. source treeと現在mainの完全一致、3ZIPとscopeの整合、必要なタグと本体タグのmain一致。
3. 既存catalogの保持台帳、版の後退とURL/SHA上書きの拒否、Runtime説明の準備。
4. 既存Release/assetの重複・サイズ/digestと、認証付き再取得によるbytes照合。

読取でdraftが見えないことは、draft不存在や書込み権限の証明ではない。preflightの成功を後日の許可証にせず、実行時にも全条件を再確認する。

成功後、**同じrun ID/source SHAでmode=publish** を実行する。各assetをdraftへ置き、3ZIPを再取得照合してからprereleaseで公開する。Runtimeには `.github/runtime_release_notes.md` を使う。公開後も匿名取得してCIの3形式とサイズ/SHAを比較する。

## 5. 目録・サイト・本番導入

検証済み参照から目録を生成し `distribution-catalog` ブランチへ記録して、mainのdocsを明示実行する。mainへ直接pushしない。GITHUB_TOKENのpushによる別workflowの自動起動には依存しない。[イベントの説明](https://docs.github.com/en/actions/concepts/security/github_token)

docsは固定catalogをサイトへ取り込み、他系統・静的ファイルを保持する。mainのdocsと公開処理は同じpages concurrency、PRは番号ごとの別groupを使う。配信直前にmain/catalog先端・保持台帳・匿名3形式のbytesを照合する。未作成catalog・取得失敗・古い世代は旧サイトを保持して停止する。初回のcatalog待ちは、asset/catalog準備後のdocs再実行が再開点。

本番HTTPSのページ/index/3ZIP、Blenderでの初回導入/本体再導入/旧版からの更新を検査し、URL/SHA/版と結果を残す。ローカル候補URLの結果を流用しない。完了後の状態表示同期は通常レビューで行い、公開済みタグ/ZIPは変えない。

## 6. 停止からの再開

- 失敗箇所と外部に何を作成/公開したかを確認する。承認照合で止まっても、再Approve依頼の前に同headの承認が残っているか調べる。
- 新規draft作成成功後は同じタグの読取だけを最大7回・待機合計61秒まで行う。見えなければupload前に明示エラーで止まる。API失敗や重複を「未作成」として救済しない。
- 同じrun/sourceを新しい作業領域で再実行して全関門を再確認する。既存assetは再取得し同SHAなら再利用する。異なるbytesの上書き、`--clobber`、force、タグ移動はしない。[上書き動作](https://cli.github.com/manual/gh_release_upload)
- 公開後の目録/サイトだけの失敗も同じ入力から再開する。同じ来歴の再試行ではcatalog_parentだけを変える不要なcommitを作らない。main/catalogが進んだ場合やartifact失効時は、古いジョブを無理に通さず対象と成果物を確認し直す。
- 認証や公開ツールの不具合に対して許可条件を緩めない。コード修正は通常レビューへ戻す。例外的に既存maintainer認証で**同じ承認済みツール**を使う場合は、経路・権限・ログ保存先を示して本人の許可を得る。秘密情報をコピー/出力せず、並行公開/配信がないことを確認し、全関門・固定入力を保って記録と結果を共有する。
