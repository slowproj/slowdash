---
title: SlowDash を使ってみる
---

# SlowDash とは
スローコントロールのダッシュボードを Grafana で作らされた経験に基づいて開発が開始されました．おおまかには，

- Grafana みたいに，データベース上にあるデータ（主に時系列）をリアルタイムにビジュアライズする
- LabVIEW のパネルみたいに，画面上にいろいろ並べて，デバイスの状態を一覧表示したり，マウス等で操作したりする
- Python スクリプトを組み込んで機器制御やリアルタイム処理をする
- ROOT みたいなデータ型（ヒストグラムとか誤差つきグラフとか）を直接扱う
- Jupyter に接続して収集中のデータを対話的に解析する

ための Web-Python ベースのソフトウェアです．ブラウザ側の JavaScript と，サーバー側の Python で構成されています．

もともとはスローコントロール用でしたが，現在では物理実験に関わる全てのデータのビジュアライズと，DAQ を含むシステムコントロールの UI を目指して開発をしています．現時点で，Grafana で行うようなビジュアライゼーションの部分はほぼ実装済みで，解析およびコントロールの部分が開発中です．

デバイスおよびデータベースアクセス以外は外部ライブラリを使っておらず，ソフトウェアの寿命が外のライブラリの変更等に影響されることはないようになっています．特に，流行り廃れが激しい JavaScript の部分はフレームワークなどは使わず，完全に自己完結です（使っていたけど排除しました）．データベース側および解析モジュールは，全て独立なプラグインとなっており，いつでも切り捨てられます．依存性がないので，インストールがとても楽で，使用後も痕跡を残さずきれいに削除できます．それでもインストールをしたくない人のために，すぐに使える Docker コンテナも提供されています．

<img src="fig/Gallery-ATDS-Dashboard.png" style="width:40%;box-shadow:0px 0px 15px -5px rgba(0,0,0,0.7);">
<img src="fig/Gallery-RGA.png" style="width:40%;box-shadow:0px 0px 15px -5px rgba(0,0,0,0.7);">

### 機能と特長（予定を含む）

Grafana と似たビジュアライゼーション（ほぼ実装済み）

- 実時間で更新していくプロットと，過去のデータの表示
- 物理実験で使われているデータベースはだいたい使える．なくてもプラグインで追加は簡単．
  - SQL データベース: PostgreSQL, MySQL, SQLite
  - 時系列データベース： InfluxDB
  - キーバリューストア： Redis
  - ドキュメントデータベース： MongoDB, CouchDB
- 実験ですでに使われているいろいろなデータ形式（スキーマ）に，時系列データならほぼ全て対応できる．
- 誰でもブラウザから対話的にプロットを構成できる．作ったものは保存して共有できる．

Grafana と違って，物理屋に使いやすいようになっています（ほぼ実装済み）:

- ズームや表示範囲の変更が簡単
- 対数軸への切り替えが簡単
- 新しいプロットをすぐに作れる
- URL からプロットを構成できる &rarr; いろんなプロットへのリンクをたくさん作れる
- ヒストグラムやエラーバー付きグラフも直接サポート
- 時系列以外のデータも普通に扱える
- 何も考えずに長期間のデータを表示してもブラウザがデータを溜め込まない
- 表示範囲のデータを簡単に CSV  等でダウンロードできる
- 表示プロットを Jupyter にエクスポートして解析を継続できる

さらに，コントロール用の機能も実装しています（８割くらい完成）:

- サーバー側にユーザの Python コードを置いて，ブラウザからコマンドを送れる
- サーバー側のユーザ Python コードが動的に生成したデータもストリーミング表示できる
- ブラウザ上でも簡単なデータ加工が行える
- ユーザ作成の任意の HTML コードを組み込める

将来的には，

- サーバー側での継続的データ処理とアラーム
- データベース以外からのデータのビジュアライズ（ROOT ファイルとか，どっかのストリーミングとか）
- ヒストグラムのフィティング等まで含めた埋め込みおよび対話的データ解析

Grafana にあって今の SlowDash にないもの（将来は実装されるかも）：

- 柔軟なレイアウト構成
- 円グラフ，重ね棒グラフ，みんな使ってる丸いゲージ，Excel によくあるチャート，...
- 地理データ表示（世界地図を塗り分けるとか；SlowDash でもできるけど地図がない）
- データベース等の設定ファイルのブラウザからの構築
- ユーザ管理，アクセス管理

実験でよく使われるけど，今の SlowDash にないもの：

- ３次元の絵
- トラックとかを描くイベントディスプレイ（描画要素の数が毎回変わるもの）

JSROOT や Streamlit，Bokeh との違い：

- SlowDash と Grafana にあるけど JSROOT/Streamlit/Bokeh にない機能
  - コーディングなし：マウス数回のクリックでデータベース上のデータを可視化
  - データを見るユーザが自分でブラウザ上でプロットを作成し，保存・共有できる
- SlowDash と LabVIEW UI にあるけど JSROOT/Bokeh にない機能
  - 装置の構成図の上にデータを表示して，デバイスを操作できる
  - たくさんのユーザ入力を受け取るフォームを作れる
- 数値データでなくても良い．ログメッセージとか，ステータス一覧とか，写真とか

- JSROOT や Bokeh でできて，今の SlowDash にないけど，やりたいこと（できる気がするもの）
  - 動いている ROOT の中身をリアルタイムにビジュアライズ
  - Jupyter でブラウザからサーバー側の解析コードを書いて，テストして，そのままデプロイ
  - (動いている Python/Matplotlib の中身(Figure)を抜き出してリアルタイムにビジュアライズすることはすでにできます）


### よくある宣伝
みんな書いているので，いちおう書いておきます．

- MVC アーキテクチャに基づいています．
- Web API は全て RESTful です．
- UI はレスポンシブです．
- プラグインで機能拡張できます．
- クラウドネイティブな設計です．
- オープンソースです．
- 最新のユーザー体験を提供します．
- 高度なデータ統合で DX を推進します．


#  インストール
### サーバー側動作環境
#### Docker
Docker があれば，DockerHub または GitHub CR にある SlowDash のイメージがすぐに利用できます (Linux / Windows WSL / MacOS)．

- Docker Hub: [https://hub.docker.com/r/slowproj/slowdash](https://hub.docker.com/r/slowproj/slowdash)
- GitHub CR: [https://github.com/slowproj/slowdash/pkgs/container/slowdash](https://github.com/slowproj/slowdash/pkgs/container/slowdash)

ただ，最初から Docker を使うと設定ファイルの扱いなどが面倒だと思います．ここでは，Docker を使う手順を最後に解説します．

#### 標準インストール
基本的に Python 3 (EOLでないもの) が動けばすぐ使えます．

- UNIX 風の OS．Ubuntu で開発，macOS とか Windows の WSL でも試験．WinPython でもある程度は動くらしい．
- Python 3.11 以上と venv

ここでのインストールでは，venv を使用してそこに必要なパッケージを自動インストールするので，手動で Python のパッケージなどを準備する必要はありません．(venv を使わずにインストールすることもできます．) 

##### Python が古い場合
もしシステムにインストールされている Python のバージョンが古い場合は，pyenv などを使用して新しいバージョンを別にインストールして使用してください．この手順が [関連ツール](RelatedTools_JP.html#pyenv) に説明してあります．なお，AlmaLinux など，新しいバージョンの Python がパッケージとして用意されている場合もあります．その場合は，新しいバージョンの python コマンドを `PYTHON` 環境変数に設定して(`export PYTHON=python3.12` など)から以下のインストールを行ってください．この環境変数の設定は SlowDash のインストール時だけに必要です．

### ウェブブラウザ
Firefox で開発していて，たまに Chrome と Edge と Safari でテストしています．タブレットや携帯などのモバイルデバイス上でもそこそこ動作します（プロットの移動やズームは二本指です）．


### ダウンロード
GitHub からダウンロードできます．
```console
$ git clone https://github.com/slowproj/slowdash.git --recurse-submodules
```
(`git` コマンドが利用できない場合，[github のページ](https://github.com/slowproj/slowdash) からパッケージをダウンロードすることもできます．）

これで，`slowdash` というディレクトリが作成されます．インストールおよび次の Quick Tour では，全てのファイルはこの `slowdash` のディレクトリ以下に作られるので，この過程でユーザのシステムが汚されることはありません．また，このディレクトリを削除すれば，全てをなかったことにできます．

### ドキュメント
公式ドキュメントは，展開したディレクトリの `docs` 以下にあります．`index.html` をブラウザで開いてください．
```console
$ firefox slowdash/docs/index.html
```
（macOS 等では，`firefox` コマンドを直接実行するのではなく，`open` コマンドを介するようです．）

日本語の隠しドキュメントは `FirstStep-JP.html` です．今読んでいるものですが，`docs` から読むと内部リンクが切れていません．
```console
$ firefox slowdash/docs/FirstStep-JP.html
```

### インストール 

```console
$ cd slowdash
$ make
```
これで，Python 周りのセットアップと，作成した venv へのパッケージのインストールを行います．

venv を使わない場合は，最後の `make` の代わりに `make without-venv` としてください．もし間違えて `make` してしまった場合は，`slowdash` ディレクトリの下にある `venv` ディレクトリを削除すれば同じになります．SlowDash の実行に必要なパッケージの `requirements.txt` ファイルも自動生成されるので，venv を使わない場合はこれを手動でインストールしてください（`pip install -r requirements.txt`）．

以上により，`slowdash/bin`  の下にシェルの設定するスクリプト `slowdash-bashrc` ができるので，これを `source`  してください．
```console
$ source PATH/TO/SLOWDASH/bin/slowdash-bashrc
```
ちなみに中身はこんな感じです．
```bash
export SLOWDASH_DIR=/PATH/TO/SLOWDASH
export PATH=$SLOWDASH_DIR/bin:$PATH
alias slowdash-activate-venv="source $SLOWDASH_DIR/venv/bin/activate"
```
設定ファイルの `source` は，新しいターミナルを開くたびに毎回必要です．
SlowDash を継続的に使うなら，上記の source コマンドを `.bashrc` (Mac では `.zshrc`) などに書いておくと毎回やる必要がなくなります．なお，複数のバージョンの SlowDash インストールを使い分けるなら，上記の source だけで全てを切り替えることができます．

インストールが成功したかは，`slowdash --help` コマンドを実行してチェックできます．
(`slowdash` コマンドは `slowdash/bin` の下にあります）
```console
$ slowdash --help
Running in venv at /PATH/TO/SLOWDASH/venv
usage: 
  Web-Server Mode:      slowdash.py [Options]
  Command-line Mode:    slowdash.py [Options] COMMAND

SlowDash Version 260823 "Stawamus"

positional arguments:
  COMMAND               API query string. Ex) "config", "channels", "data/CHANNELS?length=LENGTH"

options:
  -h, --help            show this help message and exit
  -p PORT, --port PORT  port number for web connection; command-line mode without this option
  --project-dir PROJECT_DIR
                        project directory (default: current dir if not specified by SLOWDASH_PROJECT environmental
                        variable)
...
```

任意のポート番号を指定して `slowdash` コマンドを実行し，ブラウザとの接続を確認してください．ここで，プロジェクトがないという警告が出ますが，今はこのまま先に進みます．
```console
$ slowdash --port=18881
23-05-15 20:12:35 WARNING: unable to find Slowdash Project Dir: specify it with the --project-dir option, set the SLOWDASH_PROJECT environmental variable, or run the slowdash commands at a project directory
listening at port 18881
```
```console
$ firefox http://localhost:18881
```

成功すれば以下のようなエラーメッセージが表示されます．

<img src="fig/QuickTour-Welcome.png" style="width:40%">

確認したら，`Ctrl-c` で `slowdash` コマンドを終了してください．

### アップデート
アップデートは，`slowdash-update` コマンドで行うのが簡単です（バージョン 261129 "Mamquam" 以降）．
```console
$ slowdash-update
```
アップデートで既存のシステムが動かなくなる可能性がある場合は，`--keep` オプションを付けると，現在のインストールを残したまま新しくインストールできます．
また，`--tag` オプションで特定のバージョンを指定することもできます（詳しくは後述の「SlowDash のアップデート」を参照）．

手動で行う場合は，`make` を使います．
```console
$ cd PATH/TO/SLOWDASH
$ make update
```
あるいは，以下のように行っても構いませんが，`--recurse-submodules` をつけるのを忘れないようにしてください：
```console
$ cd PATH/TO/SLOWDASH
$ git pull --recurse-submodules
$ make
```

アップデート直後は，ブラウザのキャッシュに古いスクリプトが残っていることがあります．動作がおかしい場合は，`Ctrl`-`F5` など（ブラウザにより微妙に異なる）で強制リロードを行ってください．（状況が許すなら，キャッシュの全削除をするのが確実です．すいません．この問題はいずれちゃんと対応します．）

# ダミーデータで UI を動かしてみる
ダミーデータを使って SlowDash の UI をテストするプロジェクトがあるので，これを使ってとりあえず動かしてみます．展開した SlowDash ディレクトリの下にある `ExampleProjects` の `DummyDataSource` に `cd` して，そこから `slowdash` を走らせてください．
```console
$ cd PATH/TO/SLOWDASH/ExampleProjects/DummyDataSource
$ slowdash --port=18881
```

プラウザを立ち上げて `http://localhost:18881` に接続すると作成済みページの一覧が表示されます．右上の SlowPlot にある `demo` をクリックすると，以下のようなプロットのデモページが表示されます．データに意味はなく，更新するたびに中身が変わりますが，SlowDash の表示要素の操作を一通り試してみることができます．

<img src="fig/QuickTour-DummyDataSource.png" style="width:40%">

# Quick Tour をやってみる
ここでは，公式ドキュメントの Quick Tour の内容の，ダミーデータで時系列プロットを作るところと，簡単なスクリプトでデバイスからデータを読んでみるのと，ブラウザからコントロールをするのをやってみます．

テスト用のデータストアには，SQLite を使います．これは，追加のライブラリをインストールせずに使用でき，また，データがファイルに保存されるため，使用後のクリーンアップが簡単なためです．

最初に，プロジェクト用のディレクトリを作成してください．ディレクトリを作る場所はどこでもいいです．このプロジェクトで作成されるファイルは全てこのディレクトリ以下に格納されます．プロジェクト終了後はディレクトリをまるごと削除しても大丈夫です．途中でプロジェクトディレクトリを別の場所へ移動することも可能です．
```console
$ mkdir QuickTour
$ cd QuickTour
```

## ダミーデータで動かしてみる

### 準備：SlowPy ライブラリを使ってテスト用のデータストアを作る
SlowPy は，SlowDash に含まれる Python のユーザライブラリ部分です．上記のインストールで，`source slowdash/bin/slowdash-bashrc` をしていれば，`slowdash-activate-venv` で SlowDash の venv に入れます（手動で activate しても構いません）．
```console
$ slowdash-activate-venv       (または source PATH/TO/SLOWDASH/venv/bin/activate)
```
インストール時に venv を使わなかった場合 (`pip install -r requrements.txt`した場合)は，この手順は必要ありません．venv から抜ける場合は，端末を閉じるか，`deactivate` コマンドを使ってください．

SlowPy を使って，一秒ごとに乱数の値４つを SQLite に書き込むスクリプトを作成します．

```python
import slowpy
device = slowpy.control.RandomWalkDevice()
datastore = slowpy.store.DataStore_SQLite('sqlite:///SlowStore.db', table='slowdata')
tasklet = slowpy.mesh.Tasklet()

@tasklet.loop(interval=1.0)
def loop():
    for ch in range(4):
        data = device.read(ch)
        datastore.append(data, tag=f'ch{ch:02d}')
    
if __name__ == '__main__':
    tasklet.run()
```

このスクリプトの詳細は公式ドキュメントの [Controls セクション](ControlsScript.html)に説明があります．ここでは，上記の内容をコピペして，`generate-testdata.py`  というファイル名でプロジェクトディレクトリに保存してください．

このスクリプトを走らせると，テスト用のデータファイルが生成されます．
```console
$ python generate-testdata.py
```
（もしコピペに失敗してエラーが出るようであれば，同じ内容のファイルが `slowdash/ExampleProjects/QuickTour/01_DummyData/sd_contents/slowtask-testdata.py` にあります．後で見るように，これをブラウザから実行することもできます．）

10 秒くらい経過したら `Ctrl`-`c` で止めて，できたファイルを確認してください．
```console
$ ls -l
-rw-r--r-- 1 sanshiro sanshiro 12288 Oct  7 07:41 SlowStore.db
-rwxr-xr-x 1 sanshiro sanshiro   376 Oct  7 07:38 generate-testdata.py
```

データの中身は `sqlite3` コマンドで確認できます．（このコマンドがインストールされてなければ，この手順は飛ばしていいです．）
```console
$ sqlite3  SlowStore.db 
SQLite version 3.46.1 2024-08-13 09:16:08
Enter ".help" for usage hints.
sqlite> .tables
slowdata
sqlite> .schema
CREATE TABLE slowdata(timestamp REAL, channel VARCHAR(100), value REAL, PRIMARY KEY(timestamp,channel));
sqlite> select * from slowdata limit 10;
1791384527.045|ch00|0.59
1791384527.074|ch01|3.537
1791384527.082|ch02|0.447
1791384527.093|ch03|-4.424
1791384528.038|ch00|0.302
1791384528.054|ch01|2.235
...
```

`sqlite3` の `.schema` コマンド出力にあるとおり，データは `slowdata` というテーブルに保存されていて，その構造は以下のようになっています．
```
slowdata(timestamp REAL, channel VARCHAR(100), value REAL, PRIMARY KEY(timestamp,channel));
```

この例では，時刻は実数の UNIX 時間で記録されています．
UNIX 時間の代わりにデータベースが持つ日付時刻型を使うこともできます．この場合は，なるべくタイムゾーン情報をもつ型を使用してください (PostgreSQL なら `TIMESTAMP WITH TIMEZONE` など）．タイムゾーンの間違いによる悲劇が報告されています．

時系列データのテーブルは，必ずしもこの例のようなチャンネルをデータとして保存する形 (Long Format と呼ばれる）になっている必要はありません．
特に，テーブルにカラムを追加するのが簡単なタイプのデータストアを使用している場合は，各チャンネルを各カラム割り当てるのも普通にアリだと思います（Wide Format）．この場合，同時に読み出したデータのグルーピングが簡単になるというメリットもあります．詳しくは，公式ドキュメントの [Data Binding](DataBinding.html) の章を参照してください．

ここでの例では，指定したテーブル以外のものを勝手に作らない，この単純な形式を使います．
実際の運用では，チャンネルを別のテーブルで管理する形式 (`ChannelTableFormat`) を推奨します．詳しくは，[Scripting](Scripting_JP.html) の章を参照してください．

### プロジェクト設定
SlowDash のプロジェクトでは，通常，専用のディレクトリを作って，そこに `slowdash.yaml` という名前のプロジェクト設定ファイルを置きます．（データファイルを直接読む場合などの例外はあります．）どこのデータベースからどのようなデータを読むかなどを，このプロジェクト設定ファイルに記述します．

プロジェクトディレクトリに，以下の内容で `slowdash.yaml` という名前のファイルを作成してください．
```yaml
slowdash_project:
  name: QuickTour   (なんでも良いが，スペースや特殊文字を含まない方が人生が楽になる)
  title: SlowDash Quick Tour  （なんでも良いが，改行や極悪な文字は含まない方がいいと思う）
  
  data_source:
    url: sqlite:///SlowStore.db
    time_series:
      schema: slowdata [channel] @timestamp(unix) = value
```

`schema` のところで，データのテーブル名と，どの情報がどのカラムに書かれているかを記述しています．フォーマットは，`テーブル名 [チャンネル情報のカラム名] @ 時刻情報のカラム名（時刻の表現形式）= データ値のカラム名` みたいな感じです．詳しくは，[DataBinding](DataBinding.html) の章を参照してください．

この例では，時刻情報が `timestamp` カラムに UNIX 時間で格納されていると記述しています．
別の場合で，例えば `datetime` カラムに日付時刻型で格納されている場合は，`schema` の記述を以下のようにしてください：
```yaml
      time_series:
        schema: slowdata[channel]@datetime(with timezone)=value
```

この情報は，SlowDash がクエリを構築する際に，データと同じ時刻表現を使用するために使われます．
指定できる時刻形式は以下のとおりです：

| 書式 | 意味 | データ例 | コメント |
|---|---|---|---|
| `unix` | UNIX時刻 | `1791384528.054` | 安全で扱いやすいが視認性が悪い |
| `with timezone` /  `aware` | タイムゾーンつき日付時刻 | `2026-10-07T07:19:25.496-07` | 安全で読みやすいが扱いにひと手間 |
| `without timezone` / `naive` | タイムゾーン指定のない日付時刻 | `2026-10-07T07:19:25.496` | 存在する理由なし |
| `unspecified utc` | 暗黙 UTC 時刻 | `2026-10-07T14:19:25.496` | これを使う人たちもいる |

タイムゾーンのない日付時刻の使用はおすすめしません．
（日本でしか使わないと思ってすでに without timezone 形式でデータを保存している場合は，夏時間の導入に反対しておいた方がいいです．）
`unspecified utc` は，SQLite などの一部のデータベースで必要になることがありますが，この場合でも，代わりにUNIX 時間を使うなどで避けられるなら避けたほうがいいです．

`slowdash config` コマンドで設定情報の一部が表示されるので，設定ファイルが読めているかのチェックができます．これは，`slowdash.yaml` ファイルを作成したプロジェクトディレクトリで実行してください．
```console
$ slowdash config --indent=2
Running in venv at /PATH/TO/SLOWDASH/venv
{
  "slowdash": {
    "version": "261008 \"Stawamus\""
  },
  "project": {
    "name": "QuickTour",
    "title": "SlowDash Quick Tour",
    "server_url": "http://slowpc:18881",
    "is_secure": false,
    "is_cgi": false,
    "is_command": true,
    "is_async": true
  },
  "data_source": {
    "SQLite": {
      "schemata": {
        "time_series": [
          "slowdata[channel]@timestamp(unix)=value"
        ],
        "object": [],
        "object_time_series": []
      }
    }
  },
  ...
```

データベースに正しくアクセスできる場合，`slowdash channels` コマンドでチャンネルの一覧を表示できます．
```console
$ slowdash channels
[
  {"name": "ch00"}, {"name": "ch01"}, {"name": "ch02"}, ...
]
```

データの中身は，`slowdash data/CHANNEL` コマンドで見ることができます．
```console
$ slowdash "data/ch00?length=10"
{
  "ch00": {
    "start": 1680223465, "length": 10, 
    "t": [0.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0], 
    "x": [5.180761, 5.92074, 5.515459, 4.883299, 5.650556, 4.284527, 3.884656, 3.223627, 2.06343]
  }
}
```
もう気づいたかもしれませんが，`slowdash` コマンドの第１引数は HTTP でアクセスした場合の URL で，出力はそのリプライです．

### サーバーを走らせる
SlowDash にネットワークからアクセスするために，`--port` オプションで適当なポート番号を指定します．これで，コマンドを HTTP 経由で受け取るようになります．
```console
$ slowdash --port=18881
```
SlowDash を走らせたままブラウザを立ち上げ，使ったポートに接続してください．
```console
$ firefox http://localhost:18881
```

今回はプロジェクト付きで走らせているので，以下のようなスタートページが表示されるはずです．

<img src="fig/QuickTour-Home.png" style="width:40%">

テスト用のデータベースにデータを継続的に記録するため，別ターミナルで先程のデータ生成プログラムを走らせてください．
```console
(別ターミナルを開く)
$ cd PATH/TO/MySlowDashProject
$ slowdash-activate-venv
$ python ./generate-testdata.py
```
データサイズは一時間で 5MB 程度なので，しばらくは走らせ続けて大丈夫です．データファイル（`SlowStore.db`）は，SlowDash が走ってなければ，いつ消しても構いません．またデータが欲しくなったら，再度 `generate-testdata.py` を走らせてください．（データファルを削除せずに走らせても問題ありません．複数同時に走らせたら変なことになると思います．）

プログラムの終了は，全て `Ctrl`-`c` です．それなりに上品に止まります．だめだったら，`Ctrl`-`\` を使ってください．


### ブラウザでデータを見る
ブラウザ上の青い文字のところをクリックすればいろいろとプロットを作成できます．上部の紫色は，某大学のテーマカラーですが，プロジェクト設定ファイルで変更できます．[Project Setup の章](ProjectSetup.html#styles)に説明があります．

右下の Tools にある New Plot Layout で新しい空のページを作ります．その中で，`Add a New Panel` を選んで，`Time-Axis Plot` を選んで，プロットを作成していきます．たぶん自明です．

左上の Channel List のチャンネル名をクリックすると，直近の時系列データのプロットを含んだページが作成されます．それを元にいろいろ追加していくこともできます．

ここまでの準備では時系列データしか生成していないので，すぐにできるのは，それを直接プロットする `Time-Axis Plot (Time-Series)` と，値分布のヒストグラムを作る `XY Plot (Histograms and Graphs)` &rarr; `Histogram of Time-Series Values` です．
以降の章で，ユーザの読み出しや解析スクリプトなどでヒストグラムやグラフなどを作成し，それらも表示するようにします．


## デバイスからデータを読む
SlowDash は，ウェブサーバとブラウザからなるアプリ部分と，ユーザの Python スクリプトで利用するライブラリ部分から構成されます．
上記のダミーデータ作成では，このライブラリ (SlowPy) を使用しました．アプリとライブラリは融合して動作しますが，それぞれを単体で使用することもできます．
この章では，SlowPy ライブラリを単体で使用してデバイスからデータを読んで，ダミーデータ生成と置き換えます．

### 準備
SlowPy は SlowDash インストール時に一緒にインストールされますが，標準インストールでは venv の中に入るので，最初にこの venv を有効にしておいてください．
```console
$ slowdash-activate-venv
```
これは新しいターミナルを開くごとに実行する必要があります．
もし SlowDash 専用のコンピュータを使っているなどで Python を他に使うことがないなら，`.bashrc` などの中に以下の行を追加しておけば毎回行う必要がなくなります．
```bash
source $SLOWDASH_DIR/venv/bin/activate
```

### 対象デバイス
ここでは，広く使われていてネットワーク制御が可能な電圧計（マルチメータ）から直流電圧を読み出す例を作成します．
多くの電圧計が同じコマンドを使いますが，特に以下のものについてはコマンドを確認してあります（ChatGPT 調べ，2025年8月）：

|メーカー | モデル |
|--------|-------|
| Keysight / Agilent | 34460A DMM |
| Tektronics / Keithley | DMM6500 |
| Rigol | DM3058 |
| BK Precision | 5492B DMM |

また，多くの電源モジュールも，出力電圧の読み出しで同じコマンドを使用します．なので，この例で同様に使用できます．
以下は確認済のモデルです（ChatGPT 調べ，2025年8月）

|メーカー | モデル |
|--------|-------|
| Keysight / Agilent | E363x/E364x |
| Tektronics / Keithley | 2230G/2231A |
| Rhode&Schwarz | NGA100 など |
| Rigol | DP800, DP2000 |
| BK Precision | 9180/9190 |

これらのデバイスは全てイーサーネット経由でコントロールできるものです．
次の手順に進む前に，ネットワークに接続し，電源を入れて，IP アドレス（と念の為ポート番号；マニュアルに書いてあります）を確認しておいてください．

#### 使えるデバイスがない場合
ChatGPT によると，ほとんどの電圧計と電源ユニットでは，ここで使うレベルのコマンドは共通らしいです． もしネットワーク経由で電圧を読めるデバイスがあるなら，ここでのテストに使えるかもしれません．

もしいずれのデバイスも利用できない場合は，SlowDash にシミュレータがあるので，代わりにこれを使用して例を実行することができます．
新しいターミナルを開いて，以下のコマンドを実行してください．

```console
$ slowdash-activate-venv
$ cd PATH/TO/SLOWDASH/utils
$ python ./dummy-scpi.py
listening at 172.26.0.1:5025
line terminator is: x0d
type Ctrl-c to stop
```

これで，このデバイスがネットワーク上にあるように振る舞います．使われる IP アドレスはローカルホストのものです．
終了は Ctrl-c を押してください．

### デバイスからの読み出し
上記のデバイスは全て，SCPI と呼ばれる単純なテキストコマンド体系を使用します．
以下は，ここで使う SCPI コマンドです．

|動作 | コマンド | 戻り値例 |
|----|---------|-------|
| デバイスIDの取得 | `*IDN?`  | `Keysight Technologies,34460A...` みたいな感じ |
| 設定リセット | `*RST`  | たぶんなし |
| DC 電圧値の読み出し | `MEAS:VOLT:DC?` | `3.24` みたいな感じ |

SlowPy ライブラリでは，デバイスの論理構造を反映させたツリーをまず構築します．
この例では，[測定システム] -> [イーサーネット] -> [SCPI コントロール] -> [各コマンド] のような形をしています．
そして，それぞれのツリーのノードに対して値の読み書きを `set(value)` または `value=get()` により行います．
例えば，以下の２行で，SlowPy を使用して，上記のデバイスからデバイスIDを取得して表示します．
```python
from slowpy.control import control_system as ctrl
print(ctrl.ethernet('172.26.0.1', 5025).scpi().command('*IDN?').get())
```
デバイスのアドレスとポート番号は適宜書き換えてください．
この時点でデバイスとの接続確認ができます．

```console
$ slowdash-activate-venv
$ python read-my.py
Keysight Technologies,34460A...
```

コネクションノード (`.ethernet()`) を複数回読んだときに複数のコネクションが使われるか同じものが再利用されるかはノードおよびパラメータによります．
通常はデバイスレベルで切って変数に保存すると便利です．

以下は，最初に設定リセットをして，1 秒ごとのデータ読み出しを永遠に続ける完全な例です．
```python
from slowpy.control import control_system as ctrl
device = ctrl.ethernet('172.26.0.1', 5025).scpi()

device.command('*RST').set()

while True:
    volt = device.command('MEAS:VOLT:DC?').get()

    print(volt)
    ctrl.sleep(1)
```
（`ctrl.sleep()` は，ここの時点では `time.sleep()` と同じです．この後で，シグナルなどによりループを止めようとしたときに小さな差が出ます．）

### データベースへの記録
SlowPy はデータベース読み書きの機能も提供しています．
以下は，画面への print の代わりにデータベース（この例では SQLite）に記録するようにした完全な例です．
```python
from slowpy.control import control_system as ctrl
device = ctrl.ethernet('172.26.0.1', 5025).scpi()

from slowpy.store import DataStore_SQLite
datastore = DataStore_SQLite('sqlite:///SlowStore.db', table="slowdata")

device.command('*RST').set()

while True:
    volt = device.command('MEAS:VOLT:DC?').get()

    datastore.append({'volt': volt})
    ctrl.sleep(1)
```

これをダミーデータ生成プログラムの代わりに走らせれば，実データに対して SlowDash を使えるようになります．
この時点では，停止に `Ctrl-c`（効かない場合は `Ctrl-\`）が必要です．
見苦しいことになると思いますが，実害はないはずです．

この例では，ダミーデータと同じ単純なテーブル形式を使っています．実際の運用では，チャンネルを別のテーブルで管理する `ChannelTableFormat` を推奨します（後述の「追加の詳細」を参照）．

### 読み出しスクリプトを SlowDash アプリに統合する
任意の Python スクリプト(SlowPyを使う必要もない)を SlowDash プロジェクトディレクトリの下の `sd_contents` ディレクトリ（すでに自動作成されているはず）に `slowtask-XXX.py` という名前で保存すると，SlowDash ホーム画面の左下の "SlowTask" セクションに作成したスクリプトが表示され，コントロールできるようになります．
`slowdash.yaml` の設定で，スクリプトを自動開始するようにしたり，ブラウザからこの Python ファイルを直接編集できるようにすることもできます．具体的な手順は，公式ドキュメントを参照してください．

ただし，上記のスクリプトは，（上品に）停止させるためのコードがありません．アプリ側から停止や再実行をできるようにするためには，アプリからのコントロールを受けられるようにする必要があります．そのために，以下のように読み出しループを SlowDash で規定されているコールバックに置き換えます：
```python
from slowpy.control import control_system as ctrl
device = ctrl.ethernet('172.26.0.1', 5025).scpi()

from slowpy.store import DataStore_SQLite
datastore = DataStore_SQLite('sqlite:///SlowStore.db', table="slowdata")

device.command('*RST').set()

def _loop():
    volt = device.command('MEAS:VOLT:DC?').get()

    datastore.append({'volt': volt})
    ctrl.sleep(1)
```
`while True` を `def _loop()` に置き換えただけです．
SlowDash がこのスクリプトを実行している間は `_loop()` 関数が繰り返し呼び出されます．

他にも `_initialize()` などのコールバック関数があります．詳しくは公式ドキュメントの「Controls Script」の章を参照してください．
スレッド構造や非同期実行オプションなどの詳細も書かれています．

このスクリプトの末尾に以下のブロックを追加しておくと，これを単独実行できるようになります．
```python
if __name__ == '__main__':
    while True:
      _loop()
```

さらにひと手間かけて，以下のようにすると，単独実行の際に Ctrl-c で上品に止まるようになります．
```python
if __name__ == '__main__':
    ctrl.stop_by_signal()
    while not ctrl.is_stop_requested():
        _loop()
```

ここまでを行った例が `ExampleProjects/QuickTour/02_RealDevice` にあります．
Python 読み出しスクリプトはその下の `sd_contents` においてあります．
```console
$ cd PATH/TO/SLOWDASH/ExampleProjects/QuickTour/02_RealDevice
$ slowdash --port=18881
```
ブラウザを開いて `http://localhost:18881` にアクセスすると，左下の "SlowTask" セクションに "read-my" が表示されてそこから [start] と [stop] ができます．
ブラウザからスクリプトを実行した場合，スクリプトの print() の表示内容はターミナルには出力されず，代わりにブラウザのホーム画面の左下の Console に表示されるようになります．

単体実行はいままでどおりです：
```console
$ slowdash-activate-venv
$ python sd_contents/slowtask-read-my.py
```


### 追加の詳細
電源ユニットを使用する場合で，出力電圧を設定するには以下のようにします．
```python
from slowpy.control import control_system as ctrl
device = ctrl.ethernet('172.26.0.1', 5025).scpi(append_opc=True)

device.command('VOLT').set(3.0)    # this will send "VOLT 3.0; *OPC?"
device.command('OUTP').set('ON')   # this will send "OUTP ON; *OPC?"
```
SlowPy では，全てのコマンドに戻り値があることを期待するので，戻り値のないコマンドが存在するようなデバイスでは，コマンドの完了を待ってそのステータスをかえすコマンド `*OPC?` を付加する必要があります．常に戻り値があるようなデバイスに `*OPC?` を付加しても，通常は無害です．
上記の例では，全ての set() に `*OPC?` を付加するように，`scpi()` ノード自体にオプションを設定しています．
（もともと戻り値のある get() には付加されません．）
もしコマンドごとに切り替えたいなら，自分でコマンドに `*OPC?` を付加しても全く構いません．
```python
device.command('OUTP ON; *OPC?').set()
```

イーサーネットではなく，USB や RS-232 などでコントロールするデバイスに対しては，デバイスツリーの対応する部分を置き換えます．
例えば，USB 接続を VISA 経由で使用するデバイスでは，以下のようになります．
```python
from slowpy.control import control_system as ctrl
ctrl.import_control_module('VISA')    # VISA は SlowPy プラグインとして提供されているので load する
device = ctrl.visa('USB00::0x2A8D::0x201:MY54700218::00::INSTR').scpi()

(あとは同じ)
```
`visa()` の引数（VISA アドレス: ベンダ/モデル/シリアル番号を含む）は多くのデバイスで設定画面に表示されます．

イーサーネット経由で SCPI を使うデバイスでも，HiSLIP などを使う場合は，VISA 経由で使用してください．`TCPIP0::<IPアドレス>::hislip0` みたいなアドレスになると思います．

実際の運用でデータを記録する場合は，データストアの作成時に `ChannelTableFormat` を指定することを推奨します．
```python
from slowpy.store import DataStore_SQLite, ChannelTableFormat
datastore = DataStore_SQLite('sqlite:///NewSlowStore.db', table="slowdata", table_format=ChannelTableFormat())
```
これにより，データテーブル `slowdata_raw` とチャンネルテーブル `slowdata_channels`，およびこれらを読むためのビュー（`slowdata_numeric` など）が自動的に作成されます．チャンネルテーブルには，単位や説明などの情報を追加できます．データを書き込む部分のコードは同じですが，`slowdash.yaml` では，以下のように新しいデータベースとビューの名前を指定してください．
```yaml
  data_source:
    url: sqlite:///NewSlowStore.db
    time_series:
      schema: slowdata_numeric [channel] @timestamp(unix) = value
```
すでに同じ名前のテーブルがある場合は，そのテーブルに従来の形式で書き込まれるため，この例では `NewSlowStore` という別のデータベースに保存しています．詳しくは，[Scripting](Scripting_JP.html) の章を参照してください．


### おまけ：Raspberry-Pi を SCPI デバイスにする
SlowPy ライブラリには SCPI のサーバー側インターフェースの機能も含まれています．これを使えば任意の Python プログラムに SCPI を使ったコントロールを追加し，SlowDash のデータ保存やモニタ，コントロールなどに直接接続できます．

```python
from slowpy.control import ScpiServer
scpi = ScpiServer()


class MyMemoryDevice:
    def __init__(self):
        self.value = 0
device = MyMemoryDevice()

@scpi.on('*IDN?')
def get_idn():
    return 'MyMemoryDevice'

@scpi.on('Volt')
def set_V(value:float):
    device.value = value
    
@scpi.on('MEASure:Volt?')
def get_V():
    return device.value


scpi.start(port=5025)
```

これにより以下の SCPI コマンドが実装されます（コマンドは大文字小文字を区別しません）：

|コマンド | 動作 | コマンド例 | 戻り値例 |
|---|---|---|---|
| `*IDN?` | デバイスIDを返す | `*IDN?` | `MyMemoryDevice` |
| `Volt <Value>` | 値を設定する |  `V 10` | (なし) |
| `MEASure:Volt?` | 値を取得する |  `MEAS:V?` | `10` |
| `*OPC?` | コマンドの完了を待ち，ステータスを返す | `*OPC?` | `1` |
| `SYSTem:ERRor?` | エラーメッセージを返す |  `SYST:ERR?` | `invalid command: IDN?` <br>(前に `*IDN?` を `IDN?` とした) |

SlowPy の SCPI Server では，デコレータを使って SCPI コマンドとハンドラを結びつけています．
この例の `set_V(value:float)` のように，ハンドラ関数の引数に型アノテーションをつけると，呼び出し時に型チェックと型変換を行います．
SCPI のコマンド連結などはハンドラが呼び出される前に処理されます．
`*OPC?` や `SYSTem:ERRor?` などの一部の標準コマンドに対してはデフォルトのハンドラ実装があります．

systemd に登録するか `/etc/rc.local` に書くかなどにより，作成したスクリプトをシステム起動時に自動で実行するようにすれば，これが SCPI デバイスとして使えるようになります．
例えば，Raspberry-Pi で systemd を使う場合，以下のような内容のファイルを `myscpi.service` のような名前で `/etc/systemd/system` に置いて，`sudo systemctl enable myscpi.service` とします．
（この例では，SlowDash の venv の中で実行するようにしています．）

```ini
[Unit]
Description=My SCPI Server

[Service]
Type=simple
User=MY_USER_NAME
WorkingDirectory=/PATH/TO/PROJECT
ExecStart=/PATH/TO/SLOWDASH/venv/bin/python /PATH/TO/PROJECT/myscpi.py
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```

## Web GUI からコントロールする
上の２つの例では，最初に SlowDash をデータブラウザとして使用し，次に SlowPy ライブラリを使ってデータを取得しましたが，それぞれ別のものでした．ここでは，これらを統合し，ブラウザからデバイスをコントロールしてデータを取得し，それをデーターベース経由または直接ストリーミングでブラウザに送って表示するようにしてみます．

ここでは，以下の４段階で進めます：

1. ブラウザにボタンを並べた入力フォームを作成し，ボタンクリックで Python スクリプトの関数を呼び出す
2. ブラウザに入力要素を配置し，関数呼び出しの引数に渡す
3. Python コードからブラウザにデータを直接送り，コントロールパネルの表示を状況に合わせて変化させる
4. Python コードでヒストグラムを作成し，ブラウザに直接送ってリアルタイム表示させる

最終的に，以下のような SlowDash Layout を作成します．

<img src="fig/QuickTour-DeviceControlFull.png" style="width:70%;box-shadow:0px 0px 15px -5px rgba(0,0,0,0.7);">


### ブラウザからの関数呼び出し
（ここで使うコードは `ExampleProjects/QuickTour/03_RealDeviceControl/01_StartStop` に置いてあります．）

SlowDash ブラウザ上には，ユーザ作成の HTML フォームを表示できます．ここに `<input type="number">` などの入力エレメントを配置し，`<input type="submit">` でボタンを作ると，ボタンをクリックしたときにユーザの Python スクリプトの関数を呼び出すことができます．
このときの呼び出す関数名は，ボタンの `name` 属性で指定します．

まず，上記の例で作成したデバイスからの読み出しスクリプトに，読み出しの開始と停止の機能を追加します．今回は，`slowtask-testdaq.py` というファイル名にして，`sd_contents` ディレクトリに保存します．
```python
from dataclasses import dataclass

@dataclass
class RunStatus:
    running: bool = False
run_status = RunStatus()
    

from slowpy.control import control_system as ctrl
device = ctrl.ethernet('192.168.1.34', 5025).scpi()

from slowpy.store import DataStore_SQLite
datastore = DataStore_SQLite('sqlite:///SlowStore.db', table="slowdata")


def _loop():
    if run_status.running:
        try:
            volt = float(device.command('MEAS:VOLT:DC?').get() or 'nan')
            datastore.append({'volt': volt})
        except Exception as e:
            print(f'ERROR: {e}')
        
    ctrl.sleep(1)


def start():
    run_status.running = True
    
    
def stop():
    run_status.running = False
```
データクラス `run_status` で，現在のランの状態を管理します．この後，ここにいろいろな状態変数を追加していきますが，今は「動作中」を示すフラグ `running` だけです．メインのループでこの変数を見て，デバイスからデータを読み出すかを決めます．また，この変数を外部から設定するための関数 `start()` と `stop()` を作成します．
ついでに，エラー処理も追加して，もう少し現実的な状況で使えるようにしました．

この `start()` と `stop()` をブラウザから呼ぶためのフォーム，`html-testdaq.html` というファイルを作成し，`sd_contents` 以下に配置します．ファイル名は，`html-` で始まり，拡張子は `.html` である必要があります．

```html
<form>
  <input type="submit" name="testdaq.start()" value="Start">
  <input type="submit" name="testdaq.stop()" value="Stop">
</form>    
```

ここでは，それぞれの関数に対応したボタンを２つ作成しているだけです．それぞれのボタンの `name` 属性で，そのボタンがクリックされたときにどのファイルのどの関数を呼ぶかを指定しています．`name` の形式は，スクリプトファイル名（`slowtask-XXX.py` の `XXX` の部分）と，その中の関数名です．

これらのファイルを作成して `sd_contents` 以下に配置したら，slowdash を立ち上げ直してください．ホーム画面の左下の SlowTask セクションに `testdaq` というタスクがあるはずなので，そこの start をクリックしてスクリプトをスタートさせてください．
毎回手動でスタートするのが面倒な場合は，`slowdash.yaml` に以下のように書くと，スクリプトを slowdash 開始時に自動で開始するようにできます．
```yaml
slowdash_project:
  name: QuickTour
  title: SlowDash Quick Tour
  
  data_source:
    url: sqlite:///SlowStore.db
    time_series:
      schema: slowdata [channel] @timestamp(unix) = value

  task:
    name: testdaq
    auto_load: true
```

スクリプトが無事に走ったら，New Plot Layout で新しいレイアウトを作成し，Add New Panel から HTML Form を選んで，HTML ファイルに testdaq を指定してください．これにより，２つのボタンが並んだフォームがレイアウトに作成されるはずです．
ボタンをクリックするとデータの取得や停止を行うことができ，データが保存されると，今までと同じ手順で時系列プロットが作成できます．
（最初の Start までデータが存在しないので，プロットの作成はできません．Start 後に Channel List の更新ボタンを押すか，レイアウトを保存してからページ全体をリロードしてください．）

### ブラウザからパラメータを渡す
（ここで使うコードは `ExampleProjects/QuickTour/03_RealDeviceControl/02_Params` に置いてあります．）

次に，フォームに入力要素を追加して，その値を関数の引数にしてスクリプトに渡すようにします．
ここでは，ランの長さを指定して，指定時間経過後にランが自動で止まるようにするオプションを追加します．
追加する変数は，実数値のランの長さ `run_length` と，自動停止を行うかの真偽値 `auto_stop` です．
HTML 側の変更は，入力要素を追加するだけです．真偽値にはチェックボックスを使っています．

```html
<form>
  <input type="checkbox" name="auto_stop">Stop After:
  <input type="number" name="run_length" value="10">
  <br>
  <input type="submit" name="testdaq.start()" value="Start">
  <input type="submit" name="testdaq.stop()" value="Stop">
</form>    
```

`<input>` エレメントの `name` 属性が，スクリプト側の仮引数の名前になります．
スクリプト側では，ボタンを押したときに呼ばれる関数に，引数を追加します．
自動停止などを行うために，RunStatus に必要なフィールドをいくつか追加しています．

```python
@dataclass
class RunStatus:
    auto_stop: bool = False
    run_length: float = 0
    start_time: float = 0
    running: bool = False
run_status = RunStatus()


def _loop():
    if run_status.running:
        try:
            volt = float(device.command('MEAS:VOLT:DC?').get() or 'nan')
            datastore.append({'volt': volt})
        except Exception as e:
            print(f'ERROR: {e}')
            
        if run_status.auto_stop:
            now = time.time()
            if now - run_status.start_time >= run_status.run_length:
                run_status.running = False
                        
    ctrl.sleep(1)


def start(auto_stop:bool, run_length:float):
    run_status.auto_stop = auto_stop
    run_status.run_length = run_length

    run_status.start_time = time.time()
    run_status.running = True
    
    
def stop():
    run_status.running = False
```

この例のように，引数に型情報を追加すると，関数呼び出しの前に型チェックと型変換が自動で行われ，型が合わない場合には，関数が呼ばれる前にブラウザにエラーが返されるようになります．

### スクリプトからブラウザにステータス情報を送る
（ここで使うコードは `ExampleProjects/QuickTour/03_RealDeviceControl/03_Status` に置いてあります．）

ブラウザ側には，現在の状態を表示したり，それに合わせて Start や Stop などのボタンの有効・無効を切り替えられると便利です．
このために，スクリプト側からブラウザに直接データを送って，HTML のフォームをコントロールしたりできるようにします．

スクリプトからデータベースを経由せずにブラウザに直接データを送るためには，ControlSystem のインスタンス `ctrl` に対して `ctrl.stream(name:str, value)` メソッドを使います（async の場合は `await ctrl.aio_stream(name, value)`）．
ここで，value に渡す値として，数値や文字列の他，dataclass や dict なども使えます．
数値や文字列はスカラデータとして，dataclass や dict は Tree 型データとして扱われます．

以下の例では，一秒ごとに Run Status を送るようにしています．

```python
def _loop():
    if run_status.running:
        try:
            volt = float(device.command('MEAS:VOLT:DC?').get() or 'nan')
            datastore.append({'volt': volt})
        except Exception as e:
            print(f'ERROR: {e}')
            
        if run_status.auto_stop:
            now = time.time()
            if now - run_status.start_time >= run_status.run_length:
                run_status.running = False

    ctrl.stream('run_status', run_status)
    ctrl.sleep(1)
```
Run Status は dataclass なので，ブラウザ側は Tree データとしてそのまま表示できます．
SlowDash を走らせなおすか，SlowTask のパネルからこのスクリプトを Stop して Start しなおすと，Data Channels に `current tree` 型のデータとして `run_status` が表示されます．
先程作成した入力フォームを含むレイアウトで， Add a New Panel -> Tree -> `run_status` により，これをレイアウトに追加できます．

HTML フォームとしてレイアウトに追加される HTML では，SlowDash による拡張として，`<input>` エレメントに `sd-enabled` 属性を指定でき，ここでデータ値に応じて `enabled` 属性を動的に切り替えることができます．
ただし，`sd-enabled` のデータ値は，真偽値である必要があります．
データ値が真偽値でない場合は，SlowDash の Data Transform の機能を使って，真偽値に変換します．
この例では，`run_status` は Tree 型なので，そこから `running` フィールドを取り出して，必要に応じてロジック反転（`invert()`）を行います．
Data Transform についてはまだ試験実装段階で，将来変更する可能性がありますが，ここで使う程度の基本的な部分についてはそのままになる可能性が高いです．

```html
<form>
  <input type="checkbox" name="auto_stop">Stop After:
  <input type="number" name="run_length" value="10">
  <br>
  <input type="submit" name="testdaq.start()" value="Start" sd-enabled="run_status['running']->invert()">
  <input type="submit" name="testdaq.stop()" value="Stop" sd-enabled="run_status['running']">
</form>    
```
`sd-enabled` 属性でよく使われる他の Data Transform としては，数値の大小を判定する `->gt(thresh)` / `->lt(thresh)` や，文字列に対する `->match(pattern)` などがあります．

### スクリプトで解析を行ってブラウザに送る
（ここで使うコードは `ExampleProjects/QuickTour/03_RealDeviceControl/04_Analysis` に置いてあります．）

SlowPy ライブラリには軽量なヒストグラムなどの解析データオブジェクトが含まれていて，これを使って構築したヒストグラムなどもブラウザにストリーミングすることができます．（普通にデータベースに保存することもできます．）
以下は，1秒ごとにデータを読み出し，それをデータベースに記録するとともに，ヒストグラムも更新してブラウザにリアルタイムに送る例です．

```python
from slowpy import Histogram
histogram = Histogram(nbins=20, range_min=-10, range_max=10)


def _loop():
    if run_status.running:
        try:
            volt = float(device.command('MEAS:VOLT:DC?').get() or 'nan')
            datastore.append({'volt': volt})
            histogram.fill(volt)
        except Exception as e:
            print(f'ERROR: {e}')
            
        if run_status.auto_stop:
            now = time.time()
            if now - run_status.start_time >= run_status.run_length:
                run_status.running = False

    ctrl.stream('run_status', run_status)
    ctrl.stream('hist01', histogram)
    ctrl.sleep(1)
```
SlowDash を走らせなおすか，SlowTask のパネルからこのスクリプトを Stop して Start しなおすと，Data Channels に `current histogram` 型のデータとして `hist01` が表示されます．
レイアウトにも， Add a New Panel -> XY Plot -> Histogram Object -> `hist01` により，これをレイアウトに追加できます．


## Mesh と Tasklet
複数の SlowTask はお互いに通信することができ，また，複数のPC上に展開させることができます．
このための通信基盤が SlowMesh で，SlowMesh への接続やタスクの開始・停止などのライフサイクルをコントロールするためのインターフェースが Tasklet です．
つまり，Tasklet を備えた SlowTask スクリプトは，SlowMesh 上で通信をしながら協調動作をすることができます．
ここでは，前章で作成した SlowTask スクリプトを読み出し・解析・記録などの各機能に分解し，それらを複数プロセスとして展開して SlowMesh で連携させてみます．

### SlowTask スクリプトのTasklet 化
#### ライフサイクルコールバック
前章では，`_initialize()` や `start()` などのコールバックが暗黙に使用されていました．
Tasklet では，Python のデコレータを使用して関数のコールバックを明示的に宣言し，また，追加のコントロールを実装します．
また，コールバック関数は Python の通常関数と async 関数のどちらでも構いません．
コールバック関数を async とすることにより，関数の中で `await` を使った非同期処理を使えるようになり，
多くの場面で効率的に動作するため，以下の例では async を使用します．
async 関数に馴染みがなくても，必要になるまでは中身を通常の関数と同様に書いても問題ありません．
（ただし，以下で説明するように，`time.sleep()` および `ctrl.sleep()`は使用しないでください．）

Tasklet を使った場合，前章の例で暗黙に呼ばれていた `_initialize()` は，以下のように宣言されます．

```python
from slowpy.mesh import Tasklet
tasklet = Tasklet()

@tasklet.initialize()
async def my_init():
    ...
```

関数の名前（ここでは `my_init()`）は何でも構いません．以前のままの `_initialize()` でもいいです．
さらに，async でなくても構いません．
複数の `@tasklet.initialize()` を作成することもできます．

SlowDash 設定ファイル（`slowdash.yaml` ）からパラメータを受け取ることもできます．
```python
@tasklet.initialize()
async def my_init(parameters:dict):
    db_url = parameters.get('DB_URL')
    ...
```

繰り返し呼び出しの `_loop()` は以下のようになります．
```python
@tasklet.loop(interval=1)
async def my_loop():
  ...
```

`loop()` デコレータの引数に `interval` 引数を渡すことにより，この関数は指定間隔で呼ばれるようになります．
つまり，ユーザの関数の中で sleep をする必要がありません．
`ticks` 引数を追加することにより，ループの中でさらに間引きができます．

```python
@tasklet.loop(interval=1, ticks=10)
async def my_loop(ticks):
  # ここは１秒ごとに呼ばれる．
  # データ読み出しとヒストグラムフィルとか
  if ticks:
    # ここは10秒ごと(loop の 10 回呼び出しごと)に呼ばれる．
    # ヒストグラムの保存とか
```

複数の ticks を指定することもできます．

```python
@tasklet.loop(interval=0.1, ticks={'monitor':10, 'store':100})
async def my_loop(ticks):
  # ここは 0.1 秒ごとに呼ばれる．
  if ticks.monitor:
    # ここは1秒ごと(loop の 10 回呼び出しごと)に呼ばれる．
  if ticks.store:
    # ここは10秒ごと(loop の 100 回呼び出しごと)に呼ばれる．
```

interval や ticks を活用することで，sleep をする必要がほとんどなくなるはずです．
SlowTask は基本的にシングルスレッドの非同期 (async) システムなので，ユーザースクリプトの中で `time.sleep()` / `ctrl.sleep()`などのブロッキングをすると全体が停止してしまいます．どうしてもスリープが必要な場合は，非同期スリープである `await ctrl.aio_sleep()` （または `await asyncio.sleep()`） を使用してください．

`_run()` の代わりには `@tasklet.once(delay=0)` を使用します：
```python
@tasklet.once()
async def my_run():
  ...
```

その他，`@tasklet.schedule("08:00,16:00")` や `@tasklet.finalize()` などもあります．

スクリプトで Tasklet を使用した場合，`_initialize()` などの暗黙のコールバックは呼ばれなくなります．
詳しくは，Mesh のドキュメントを参照してください．


#### 関数エクスポート
SlowTask スクリプト中の Python 関数をブラウザなどから呼び出せるようにするためには，Mesh に関数をエクスポートします．

```python
@tasklet.mesh.export()
async def start(auto_stop:bool, run_length:float):
  ...
```

関数は async でなくても構いません．
以前の Tasklet を使用しない場合は全ての関数が暗黙にエクスポートされていました．Tasklet を使用した場合は明示的なエクスポートが必要です．

#### コンテンツ生成関数

`@tasklet.content(FILE_NAME)` デコレータにより，プロジェクトの `sd_contents` ディレクトリの内容を動的に生成できます．
以下は，前章の `sd_contents/html-testdaq.html` ファイルをタスクスクリプトから生成するようにしたものです．

```python
@tasklet.content('html-testdaq.html')
async def html():
    return '''
      <form>
        <input type="checkbox" name="auto_stop">Stop After:
        <input type="number" name="run_length" value="10">
        ...
      </form>
    '''
```

これにより，タスクスクリプトと HTML の整合を取りやすくなります．

さらに，HTML パネルにおいて，`On Update: Reload HTML` をチェックすることにより，ページのアップデートのたびにこの関数呼び出しを行うようにすることができ，これを使ってデータなどを含む動的な HTML ページを作成できます．例えば，以下は，ディスクの使用量をモニタして，テーブルに整形した HTML を生成する例です．

```python
import shutil, datetime

@tasklet.content('html-disk_usage.html')
async def html_disk_usage():
    total, used, free = tuple((int(x*1e-8)/10.0) for x in shutil.disk_usage('.'))
    used_percent = int(100 * used/total) if total > 0 else 100
    return f'''
        <span style="font-size:300%">{used_percent}</span>
        <span style="font-size:250%">% used</span>
        <p>
        <table>
          <tr><td>Total</td><td>{total} GB</td></tr>
          <tr><td>Used</td><td>{used} GB</td></tr>
          <tr><td>Free</td><td>{free} GB</td></tr>
        </table>
        <p>
        As of {str(datetime.datetime.now())}
    '''
```

この関数は SlowDash によって定期的に呼び出されるだけで，中身は普通の Python 関数なので，Jinja などのテンプレートエンジンも使用できます．


#### フォーム同期

HTML パネルにおいて，フォームエレメントに名前をつけることにより，フォームの入力内容が変更ごと (change イベント)にサーバーに送られ，同じページを表示している複数のブラウザ間で表示値が即座に同期されるようになります．また，サーバー終了時の値がプロジェクトディレクトリのファイル（`registry-pubsub.sd.form.json`）に保存され，次回起動時にその値がフォーム初期値として使用されるようになります．

```html
<form name="testdaq">
  <input type="checkbox" name="auto_stop">Stop After:
  <input type="number" name="run_length" value="10">
  ...
</form>    
```

ちなみに，`registry-pubsub.sd.form.json` の内容な以下のような感じです．
```json
{
  "testdaq.run_length": {
    "value": {
      "sender_id": "a21586ac-fa5e1120-5c99e150-9d906172",
      "form": "testdaq",
      "element": "run_length",
      "value": 10
    },
    "revision": 1,
    "updated": 1791993688.100811
  }
  ...
}
```

#### 例
前章の `QuickTour/03_RealDeviceControl/04_Analysis` の SlowTask のスクリプトを Tasklet を使って書き換えた例が `QuickTour/04_Mesh/01_Tasklet` にあります．動作は全く変わりません．

変更点は以下のとおりです：

- `Tasklet` を import してインスタンス `tasklet` を作成
- `_loop()` コールバックを `@tasklet.loop(interval=1.0)` で明示的に指定．`_loop()` の中の `time.sleep(1.0)` を削除
- ブラウザから呼ばれる関数 `start()` および `stop()` を，`@tasklet.mesh.export()` で明示的に指定
- `sd_contents/html-testdaq.html` ファイルを削除し，変わりにスクリプト中の `tasklet.content("html-testdaq.html")` の関数で生成
- HTML フォームに名前をつけて，入力値のブラウザ間同期と永続性を有効化

以下は，変更後の完全な SlowTask スクリプト(`sd_contents/slowtask-testdaq.py`)です．


```python
### 先頭部分は以前と同じ

import time
from dataclasses import dataclass

@dataclass
class RunStatus:
    auto_stop: bool = False
    run_length: float = 0
    start_time: float = 0
    running: bool = False
run_status = RunStatus()


from slowpy.control import control_system as ctrl
device = ctrl.ethernet('192.168.1.34', 5025).scpi()

from slowpy.store import DataStore_SQLite
datastore = DataStore_SQLite('sqlite:///SlowStore.db', table="slowdata")

from slowpy import Histogram
histogram = Histogram(nbins=20, range_min=-10, range_max=10)


### ここ以降を Tasklet 化した

from slowpy.mesh import Tasklet
tasklet = Tasklet()


@tasklet.loop(interval=1)
async def loop():
    if run_status.running:
        try:
            volt = float(device.command('MEAS:VOLT:DC?').get() or 'nan')
            datastore.append({'volt': volt})
            histogram.fill(volt)
        except Exception as e:
            print(f'ERROR: {e}')
            
        if run_status.auto_stop:
            now = time.time()
            if now - run_status.start_time >= run_status.run_length:
                run_status.running = False

    ctrl.stream('run_status', run_status)
    ctrl.stream('hist01', histogram)


@tasklet.mesh.export()
async def start(auto_stop:bool, run_length:float):
    run_status.auto_stop = auto_stop
    run_status.run_length = run_length

    run_status.start_time = time.time()
    run_status.running = True
    

@tasklet.mesh.export()
async def stop():
    run_status.running = False


@tasklet.content('html-testdaq.html')
async def html():
    return '''
      <form name="testdaq">
        <input type="checkbox" name="auto_stop">Stop After:
        <input type="number" name="run_length" value="10">
        <br>
        <input type="submit" name="testdaq.start()" value="Start" sd-enabled="run_status['running']->invert()">
        <input type="submit" name="testdaq.stop()" value="Stop" sd-enabled="run_status['running']">
      </form>
    '''
```


### Mesh による機能分離と協調動作
#### PubSub ネットワーク通信
Mesh は SlowTask が協調動作するための通信基盤で，以下の機能を提供しています．

- Publish / Subscribe (PubSub) によるメッセージ交換
- Export した関数を呼び出す遠隔関数呼び出し (Remote Procedure Call; RPC)
- 名前付きの値のタスク間共有 (Key-Value Store / Registry) とセッション間保存(永続化)

PubSub では，受信相手を知らずに持っているものを Publish し，受信側は送信元を知らずに必要なトピックを Subscribe して受信します．
これは，相手の動作・インターフェースを知った上で通信する遠隔関数呼び出しと大きく異なり，要素間の相互依存を大幅に減少させます．

SlowDash では，PubSub を積極的に活用し，「データを読んだら（知らない誰かが処理すると思って）メッシュに投げる」「操作をメッシュに投げて，知らない誰かにやってもらう」「関連あるトピックは自分で受信する」「受信データに対して自分の責任を果たす」「処理結果を生成したらメッシュに投げる」というモデルで分散処理を行います．

メッセージには data や command，alarm などのトピック名が付き，受信側はトピックを指定して受信します．
この通信モデルでは，トピック名とそのトピックで交換されるメッセージの内容と構造（スキーマ）が共通の了解事項となります．
トピックは `sd.data.store.HV.ch01.setpoint` のようにピリオド区切りで階層構造にでき，受信側も `sd.data.store.>` （`sd.data.store` 以下全て）や `sd.data.*.HV.>` のように階層に対するパターン指定ができます．

<img src="fig/SlowMeshConcept.png" width="40%">

メッシュにデータを Publish するには，以下のようにします．
```python
from slowpy.mesh import DataPacket

@tasklet.loop(interval=...)
async def read_data():
    volt = float(device.command('MEAS:VOLT:DC?').get() or 'nan')
    await tasklet.mesh.aio_publish(DataPacket({'volt': volt}).to('sd.data.store'))
```

ここでは，`sd.data.store` というトピックにデータメッセージを Publish しています．`DataPacket` は，そのトピックで規定されるメッセージのスキーマに変換するためのものです．`DataPacket` のコンストラクタパラメータは `DataStore.append()` と同じなので，DataStore に直接書き出すコードをほぼそのまま使用できます．

メッシュにメッセージを送る関数 `aio_publish()` は async な関数なので，呼び出しには `await` が必要で，内部で await を使用する関数（この例では `read_data()`）も async でなければなりません．async でない関数を使用している場合は，`aio_publish()` の代わりに `publish()` 関数を使用してください．

```python
from slowpy.mesh import DataPacket

@tasklet.loop(interval=...)
def read_data():
    volt = float(device.command('MEAS:VOLT:DC?').get() or 'nan')
    tasklet.mesh.publish(DataPacket({'volt': volt}).to('sd.data.store'))
```

メッシュの `sd.data.` から始まるトピック（`sd.data.store` を含む）からデータを受信するためには，以下のようにします．
```python
@tasklet.mesh.on('sd.data.>')
async def handle_data(data: DataPacket):
    t = data.timestamp
    for ch, value in data.values.items():
      ...
```
受信メッセージを解読するために，`DataPacket` が再び使われています．


#### 例
ここでは，前章の例を，メッシュで通信する３つのタスクプロセスに分離してみます．

- `slowtask-read.py`: SCPI デバイスからデータを読み出してメッシュに publish
- `slowtask-store.py`: メッシュからデータを受信してデーターベースに保存
- `slowtask-histogram.py`: メッシュからデータを受信してヒストグラムを作成，それをまたメッシュに publish

この例のファイルは，`ExampleProjects/QuickTour/04_Mesh/02_Mesh` にあります．今まで同様，プロジェクトディレクトリで `slowdash --port=18881` で起動でき，動作は同じです．`Ctrl`-`c` でサーバーを終了させれば，全てのタスクプロセスも自動で終了します．予期しないサーバークラッシュ時も，あるいは `kill -KILL` でサーバーが即時強制終了させられたときでも，そこから起動されたタスクプロセスは全て自動終了します（WSL でない Windows ではしないかもしれません）．


##### `slowtask-read.py`
読み出しタスクは，以前の `slowtask-testdaq.py` と大きくは変わりません．
データストアに保存する代わりに，メッシュに publish しています．
また，ヒストグラムの作成もここでは行っていません．

```python
@tasklet.loop(interval=1)
async def loop():
    if run_status.running:
        try:
            volt = float(device.command('MEAS:VOLT:DC?').get() or 'nan')
            await tasklet.mesh.aio_publish(slowpy.mesh.DataPacket({'volt': volt}).to('sd.data.store'))   # データを送り出す
        except Exception as e:
            print(f'ERROR: {e}')
            
        if run_status.auto_stop:
            now = time.time()
            if now - run_status.start_time >= run_status.run_length:
                run_status.running = False

    ctrl.stream('run_status', run_status)

@tasklet.mesh.export()
async def start(auto_stop:bool, run_length:float):
    run_status.auto_stop = auto_stop
    run_status.run_length = run_length

    await tasklet.mesh.aio_publish('mydaq.control.start', {})   # 開始を知らせる
    
    run_status.start_time = time.time()
    run_status.running = True
    
@tasklet.mesh.export()
async def stop():
    run_status.running = False
```

`start()` の中で，他のタスクに開始を
知らせるために，`mydaq.control.start` トピックにメッセージを送っています．
これは，例えば後でヒストグラムの初期化などに使われます．
メッシュで使用するトピック名は SlowDash 全体で予約されていますが，`my` から始まるものと大文字から始まるもの (`KamLAND.ctrl` など）はユーザーが自由に使用できます．

##### `slowtask-store.py`
データベース記録専用タスクで，メッシュの `sd.data.store` トピックからデータを受け取ってデータベースへ書き込みます．

```python
import slowpy
tasklet = slowpy.mesh.Tasklet()

datastore = slowpy.store.DataStore_SQLite('sqlite:///SlowStore.db', table="slowdata")

@tasklet.mesh.on('sd.data.store.>')
async def store(data: slowpy.mesh.DataPacket):
    datastore.append(data.values)
```

##### `slowtask-histogram.py`
メッシュの `sd.data.store` トピックからデータを受け取って，`volt` のデータに対してヒストグラムを作成します．
作成したヒストグラムは一秒ごとに `sd.data.stream` トピックに publish されます．
以前使っていた `ctrl.stream(name, value)` は，内部で `aio_publish(DataPacket({name:value}).to('sd.data.stream'))` を使用して `sd.data.stream` にデータパケットを publish しています．

```python
import slowpy

tasklet = slowpy.mesh.Tasklet()
histogram = slowpy.Histogram(nbins=20, range_min=-10, range_max=10)
    
@tasklet.mesh.on('sd.data.store.>')
async def process_data(data: slowpy.mesh.DataPacket):
    for ch, value in data.values.items():
        if ch == 'volt':
            histogram.fill(value)

@tasklet.loop(interval=1)
async def stream_result():
    await tasklet.mesh.aio_publish(slowpy.mesh.DataPacket(histogram, tag='hist01').to('sd.data.stream'))

@tasklet.mesh.on('mydaq.control.start')   # read タスクが知らせてくれるランの開始
async def clear():
    histogram.clear()
```
`slowtask-read.py` タスクがランの開始時に publish する `mydaq.control.start` メッセージを使ってヒストグラムをクリアしています．
また，`loop()` の中で publish することにより，ヒストグラムの publish がデータレートによらないようになっています．

# Docker コンテナで使う
### 基本
DockerHub と GitHub に SlowDash のコンテナイメージがあります．どちらも同じです．

- DockerHub: [slowproj/slowdash:TAG](https://hub.docker.com/r/slowproj/slowdash/tags)
- GitHub Container Registry: [ghcr.io/slowproj/slowdash:TAG](https://github.com/slowproj/slowdash/pkgs/container/slowdash)

コンテナ内での SlowDash プロジェクトディレクトリは `/project` です．これをボリュームマウントして使ってください．以下は，`slowdash.yaml` ファイルが作ってあるプロジェクトディレクトリからコンテナの SlowDash サーバーを実行する例です．
```console
$ docker run --rm -p 18881:18881 -v $(pwd):/project slowproj/slowdash
```

毎回打つのは大変なので，`docker-compose.yaml` を使うのが簡単です．SlowDash の `ExampleProjects` 以下にあるプロジェクト例には，すべて `docker-compose.yaml` ファイルが含まれています．
```yaml
services:
  slowdash:
    image: slowproj/slowdash
    volumes:
      - .:/project
    ports:
      - "18881:18881"
```
このファイルがある場所で `docker compose up` とすればイメージがダウンロードされ，実行が開始されます．（初回は少し時間がかかります．）
```console
$ docker compose up
```

SlowDash のコマンドを使用したい場合，`docker run` または `docker compose up` でコンテナを走らせてから，`docker exec` でコンテナの中から実行してください．
```console
$ docker ps
CONTAINER ID   IMAGE         COMMAND                   CREATED          STATUS         PORTS       NAMES
70e0b99483ae   slowdash      "/slowdash/app/docke…"   10 seconds ago   Up 9 seconds   18881/tcp   elastic_jackson
$ docker exec -it 70e    slowdash config -i4       （70e は上の行で表示されているコンテナID； -i4 は整形オプション）
{
    "slowdash": {
        "version": "250128 \"Skykomish\""
...
```

# SlowDash のアップデート
## 直接インストール
`slowdash-update` コマンドで更新できます（バージョン 261129 "Mamquam" 以降）：
```console
$ slowdash-update
```
これは，現在のインストールをその場で更新します．

アップデートで既存のシステムが動かなくなる可能性がある場合は，`--keep` オプションを付けると，現在のインストールを残すことができます．
```console
$ slowdash-update --keep
```
現在のインストールは `PATH/TO/SLOWDASH_261129_Mamquam` のようにバージョン名を付けてリネームされ，元の場所に新しくインストールされます．
バージョンを切り替えるには，使う方の `slowdash-bashrc` を `source` してください．
```console
$ source PATH/TO/SLOWDASH_261129_Mamquam/bin/slowdash-bashrc    # 以前のバージョン
$ source PATH/TO/SLOWDASH/bin/slowdash-bashrc                   # 新しいバージョン
```

最新ではなく特定のバージョンを使う場合は，`--tag` オプションでそのバージョンの git タグを指定します（`--keep` と組み合わせることもできます）．
```console
$ slowdash-update --tag 261129
$ slowdash-update --keep --tag 261129
```
指定したタグが存在しない場合は，最近のタグの一覧が表示されます．
タグを使っている間は，`--tag` なしの `slowdash-update` ではその場での更新ができません．別のバージョンに切り替えるには `--tag` を，最新版を新しくインストールするには `--keep` を使ってください．

`slowdash-update` を使わず，手動で（その場で）更新する場合は，`make` を使います：
```console
$ cd PATH/TO/SLOWDASH
$ make update
```

`make` を使わずに行う場合は，`git pull` の際に`--recurse-submodule` を忘れないようにしてください．
```console
$ cd PATH/TO/SLOWDASH
$ git pull --recurse-submodules
$ make
```
この `--recurse-submodules` を忘れることがとても多いです．そして，その場合には，異なるバージョンのソースが混ざるので，それに気づかないとデバッグがとても難しくなります．`slowdash-update` または `make update` を使うのがおすすめです．

## Docker コンテナ
latest タグの SlowDash コンテナを使っている場合，`docker pull` コマンドで最新のものに置き換えることができます．
```console
$ docker pull slowproj/slowdash
```
または，compose のディレクトリから compose コマンドで行うこともできます．
```console
$ docker compose pull
```
使用中の SlowDash バージョンが SlowDash のホーム画面の左上に表示されているので，ここでちゃんと更新されたかを確認できます．


# 動作確認用テスト環境
SlowDash が頻繁に利用するデータベースや Jupyter などを集めたコンテナが `slowdash/utils/testbench` にあります．
システム開発時に本番用のデータベースを使いたくない場合や，開発用サーバのインストールが面倒な場合に，すぐに使えてすぐに消せて便利です．
```console
$ cd PATH/TO/SLOWDASH/utils/testbench
$ docker compose up
$ docker compose down   （終了後データを消す）
```
PostgreSQL, MySQL, InfluxDB, Redis, MQTT, Jupyter などがすべて使えるようになります．
（これらがすでに走っている場合は，ポートが衝突してエラーになるので，コメントアウトかポート番号の変更が必要です．）

このテスト環境は，SlowDash 自体がコンテナに入っていなくても（直接実行でも）使えます．
SlowDash をコンテナ内で使用する場合でも，設定ファイルやスクリプトの開発はコンテナの外で（SlowDash だけはターミナルで直接実行）して，ある程度完成してからコンテナに入れた方が，変更のたびにコンテナの再起動をしなくて済むので楽です．

# セキュリティについて
<b>SlowDash は，ファイアウォールの内部で使う目的で作られています．</b> このためセキュリティ関係の機能は実装されていません．SlowDash のポートを外部からアクセスできるところに開けないようにしてください．外部からは，VPN もしくは SSH のトンネルを経由して使用するのが想定です．


### 基本認証

もし内部の人を信用できない場合，最低限として，基本認証を使ってパスワードを設定することはできます．
`slowdash.yaml` に `authentication` エントリを追加し，パスワードハッシュを指定してください．

```yaml
slowdash_project:
  ...

  authentication:
    type: Basic
    key: slow:$2a$12$UWLc20NG5E3drX35cfA/5eFxuDVC0U79dGg4UP/mo55cj222/vuRS
```

パスワードハッシュは，Apache の bcrypt と同じ形式ですが，`slowdash/utils` にある `slowdash-generate-key.py` プログラムで作ることもできます．
```console
$ python3 PATH/TO/SLOWDASH/utils/slowdash-generate-key.py slow dash
{
    "type": "Basic",
    "key": "slow:$2a$12$UWLc20NG5E3drX35cfA/5eFxuDVC0U79dGg4UP/mo55cj222/vuRS"
}
```

ここでのパスワードは，暗号化せずにやりとりされるので，基本認証を使う場合は HTTPS を使って通信を暗号化する必要があります．
これは，外部のリバースプロキシを使って行うことが想定されています．

SlowDash をデフォルトの ASGI モードで使っている場合は，リバースプロキシの代わりに，組み込みの HTTPS サーバーを使うこともできます．SSL/TLS 鍵ファイルと認証ファイルを指定して `slowdash` を起動してください．
```console
$ slowdash  --port=18881  --ssl-keyfile=KEY_FILE  --ssl-certfile=CERT_FILE
...
Listening at port 18881 (ASGI HTTPS)
```
ただし，この機能は将来の SlowDash では削除されるかもしれません．長期使用するシステムでは，ちゃんとしたリバースプロキシを使用するのがいいと思います．

# リバースプロキシ
SlowDash はデフォルトで暗号化されていない HTTP/1.1 を使用します．これに，Nginx や Apache などの外部のリバースプロキシを接続し，HTTP/2 などに乗せ替えることで，通信を暗号化し，また，ブラウザとの間で HTTP/2 の効率的な通信を使用できるようになります．通常，ここが通信上のボトルネックで，これをするとレスポンスがかなり良くなることが多いです．（SlowDash に HTTP/2 を喋らせることもできますが，広く使われているリバースプロキシを使用する方がトラブルに遭遇したときの対処が楽です．）

### Docker Compose
SlowDash を Docker Compose で使う場合，その中に Nginx または Apache を含めてリバースプロキシとする例が `ExampleProjects/ReverseProxy` にあります．多くの場合，証明書類を置き換えるだけでそのまま使えるはずです．

```yaml
services:
  nginx:
    build: ./nginx
    ports:
      - "80:80"
      - "443:443"
    depends_on:
      - slowdash

  slowdash:
    image: slowproj/slowdash
    expose:
      - "18881"
    volumes:
      - .:/project
```

ここでは SlowDash のポートは外部に接続されていないことに注意してください．

`ExampleProjects/ReverseProxy/Nginx` の下には，`nginx` という名前で Nginx の設定ファイルがあります（Apache の方もほぼ同様です）．
```console
$ tree Nginx
Nginx/
├── slowdash.yaml
├── docker-compose.yaml
└── nginx
    ├── Dockerfile
    ├── certs
    │   ├── fullchain.pem
    │   └── privkey.pem
    ├── default.conf
    ├── generate-htpasswd.sh
    ├── generate-selfsigned-certificates.sh
    └── htpasswd
```
使用する前に，`nginx` サブディレクトリもコピーし，さらに，その下の `certs` に証明書類を，`htpassword` ファイルにパスワードを設定しておいてください．
`htpassword` の中身は，基本認証の `"key"` の値の一行です（上記の例で `slow:` から始まる部分）．
内部使用のためのオレオレ証明書を，`generate-selfsigned-certificates.sh` により作成できます．
(ホスト名が外部から解決できる場合は Let's Encrypt でちゃんとした証明書を無料で取得できます．その瞬間だけ外部からアクセスできるようにして，SlowDash を走らせる前に閉めるという方法もあるようです．）

準備ができたら，`docker compose up --build` して，ブラウザから `https://localhost/slowdash/` にアクセスしてください．（`--build` オプションは，パスワードや設定ファイルを変更した場合だけ必要です．）

### 直接インストール
SlowDash にコンテナを使っていない場合でも，リバースプロキシだけを Docker で動かすこともできます．この場合の設定は，すべてを Docker Compose で使う場合とほぼ同じになります (`docker-compose.yaml` の slowdash を削除し，`nginx/defaults.conf` の `proxy_pass` をホストマシンにする)．SlowDash のポートが外部から直接アクセスできないようにファイアーウォールを設定してください．

すべてを Docker でない環境で使う場合の設定方法は，使用している環境に合わせた方法を AI が詳しく教えてくれます．SlowDash で指定のポート番号で ASGI インターフェースを使っている旨を伝えれば，設定ファイルを一通り書いてくれます．暗号化していないもとのポートを塞いでおくのを忘れないでください．参考までに，上記の例で Nginx を Docker Compose 内でリバースプロキシとして使用する場合の設定ファイルを示します．だいたい似たような感じになると思います．

```conf
server {
    listen 443 ssl;
    http2 on;
    server_name localhost;   # これは自分のホスト名に変える

    ssl_certificate /etc/nginx/certs/fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/privkey.pem;

    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers EECDH+AESGCM:EDH+AESGCM;
    ssl_prefer_server_ciphers off;

    auth_basic "SlowDash Password Required";
    auth_basic_user_file /etc/nginx/.htpasswd;

    location /slowdash/ {
        proxy_pass http://slowdash:18881/;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}

# HTTP への接続は HTTPS に転送する
server {
    listen 80;
    server_name localhost;
    return 301 https://$host$request_uri;
}
```


<div style="margin-bottom:10rem"></div>
