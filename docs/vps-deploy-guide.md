# myCookApp VPS運用マニュアル

このドキュメントは、myCookApp (Streamlitアプリ) をWindows VPS上で動かし、外出先(スマホ等)からアクセスできるようにするための作業記録・手順書です。ユーザーとAI(Claude)の両方が、今後この関連作業をする際の参照用として使ってください。

## 前提・環境

- GitHubリポジトリ: `https://github.com/micoyag/myCookApp.git` (Public)
  - Publicなので、VPS側でのpull(clone)にPAT/SSH鍵などの認証は不要
- ローカル開発機: macOS
- VPS: Windows
- アプリ: Streamlit製 (`src/cook.py`)、Gemini APIを使用
- 依存管理: `pyproject.toml`が正の依存定義（`google-genai`, `python-dotenv`, `streamlit`, `watchdog`のみ）。`requirements.txt`はそれをuvで展開したフルリストで、`numpy`/`pandas`/`pyarrow`/`altair`/`pydeck`等はStreamlit自体が内部で必須とする依存であり、直接使っているわけではない。**requirements.txtから消しても意味がない**（Streamlitが結局要求するため）。

## GitHub認証まわり（ローカルMac → GitHub push）

- macOSではGitHub認証情報はキーチェーン（`osxkeychain` credential helper）で管理されている
- PATを更新した場合、古い情報が残っていると `Invalid username or token` エラーでpush失敗する
- 対処法（どちらか）:
  1. 「キーチェーンアクセス.app」で`github.com`の項目を開き、パスワード欄を新しいPATに書き換える
  2. ターミナルで一旦削除してから再push時に入力し直す:
     ```
     printf 'protocol=https\nhost=github.com\n' | git credential-osxkeychain erase
     git push origin main
     ```
- Bashツール（Claude Code経由）は対話的なユーザー名/パスワード入力に対応していない（`Device not configured`エラーになる）。**push自体はユーザーが自分のTerminal.appで直接実行し、対話プロンプトにPATを入力する**こと。PATをチャットに貼り付けない。

## Windows VPSへの初回セットアップ手順

### 1. 前提ソフトの確認/インストール

```powershell
git --version
```
既に他のリポジトリをpullしているなら大抵Git導入済み。未導入なら https://git-scm.com/download/win

Python 3.14以上が必要（`pyproject.toml`の`requires-python`指定）。 https://python.org からインストール時「Add python.exe to PATH」を必ずチェック。

### 2. クローン

```powershell
mkdir C:\apps
cd C:\apps
git clone https://github.com/micoyag/myCookApp.git
cd myCookApp
```

### 3. 【重要】必ず仮想環境(.venv)を作ってから依存インストールする

過去に一度、venvを作らずグローバル環境に`pip install -r requirements.txt`してしまい、VPS上の他アプリが使っていた`numpy`/`google-genai`/`pydantic`/`cryptography`等の共有パッケージが意図せずダウングレードされる事故が発生した。pip installログの「Attempting uninstall: xxx / Found existing installation: xxx バージョン」は、他アプリの依存関係を壊しかねない危険サインなので必ず確認すること。

正しい手順:
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```
プロンプト先頭に`(.venv)`と表示されることを確認してから:
```powershell
pip install -r requirements.txt
```
インストール先が `C:\...\myCookApp\.venv\Lib\site-packages` になっていることを確認する（グローバルの`AppData\...\Python313\Lib\site-packages`になっていたら失敗＝venvが有効化されていない）。

**もし誤ってグローバルにインストールしてしまった場合の復旧方法:**
pip installログに出てきた「Found existing installation: パッケージ名 バージョン」の一覧を控えておき、venvを使わずに元のバージョンをピン止めして入れ直す。
```powershell
pip install urllib3==2.7.0 pydantic-core==2.46.4 numpy==2.5.3 idna==3.17 certifi==2026.5.20 requests==2.34.2 pydantic==2.13.4 cryptography==48.0.0 google-auth==2.53.0 google-genai==2.7.0
```
（↑は実際に発生した事故の際の具体的なバージョン。事故が起きた時点のログから毎回都度読み取ること。）
その後、他のVPS上アプリが正常動作するか確認してから、改めてvenvを作り直す。

### 4. .envファイルの作成

`.env`はGitHub管理外（`.gitignore`済み）なので、VPS側で手動作成する必要がある。

```powershell
notepad .env
```
中身（ローカルの`.env`と同じ形式）:
```
GEMINI_API_KEY = "実際のAPIキー"
```

### 5. 初回起動時の注意（オンボーディングプロンプト）

`streamlit run src/cook.py`を初めて実行すると、メールアドレス登録を促す対話プロンプト（`Email:`）が出て起動が止まる。これは既知の挙動でエラーではない。

- その場しのぎ: 何も入力せず Enter
- Enterが効かない場合、PowerShellのQuickEditモードで誤って選択状態になっている可能性がある。ターミナル内でEscを押して選択解除→Ctrl+Cでプロセス終了
- **恒久対策（推奨、特にサービス化する場合は必須）**: 事前に空メールの設定ファイルを作成しておけばこのプロンプト自体が二度と出ない
  ```powershell
  mkdir $HOME\.streamlit -ErrorAction SilentlyContinue
  notepad $HOME\.streamlit\credentials.toml
  ```
  内容:
  ```
  [general]
  email = ""
  ```

### 6. 起動確認

```powershell
streamlit run src/cook.py
```
`Local URL: http://localhost:8501` のようなログが出れば成功。VPS上のブラウザで確認する。

## スマホ/外出先からのアクセス方法（簡易版・認証なし）

まだBasic認証等を設定していない状態での一時的な確認用手順。

1. Windowsファイアウォールでポート開放:
   ```powershell
   New-NetFirewallRule -DisplayName "Streamlit 8501" -Direction Inbound -Protocol TCP -LocalPort 8501 -Action Allow
   ```
2. VPS契約業者側の外部ファイアウォール/セキュリティグループでもTCP 8501のインバウンドを許可する必要がある（業者の管理画面側の設定。OSのファイアウォールだけでは不十分）
3. VPSの公開IPアドレスを確認:
   ```powershell
   (Invoke-WebRequest -Uri "http://ifconfig.me/ip").Content
   ```
4. スマホのブラウザで `http://VPSの公開IP:8501` にアクセス

**注意:** この状態では誰でもURLを知っていればアクセスでき、アプリ経由でこちらのGemini APIキーの利用枠が消費される（キーの値自体が漏れるわけではない）。URLを他人に共有しない。恒久的に使うなら下記のBasic認証を設定すること。

## TODO: Basic認証の導入（未実施）

Windows VPSなのでnginxではなくCaddyを使う方針で合意済み。まだ未実施。

1. Caddyダウンロード: https://caddyserver.com/download (windows/amd64)
2. `C:\caddy\caddy.exe`に配置
3. パスワードハッシュ生成:
   ```powershell
   C:\caddy\caddy.exe hash-password --plaintext "パスワード"
   ```
4. `C:\caddy\Caddyfile`作成:
   ```
   :80 {
       basic_auth {
           ユーザー名 ハッシュ文字列
       }
       reverse_proxy localhost:8501
   }
   ```
5. 起動: `C:\caddy\caddy.exe run --config C:\caddy\Caddyfile`
6. ファイアウォールでポート80を許可（8501は外部に直接開けない方針にする）
7. NSSMでCaddyとStreamlit両方をWindowsサービス化し、再起動後も自動起動するようにする

## 常時稼働について

RDPを閉じるとプロセスが落ちる可能性があるため、[NSSM](https://nssm.cc/)を使ってStreamlit（およびCaddy）をWindowsサービスとして登録するのがおすすめ（詳細手順は未実施・today's TODO）。
