---
title: SlowDash で Kafka を使う
---

# できること
- Kafka のメッセージを SlowDash の SlowMesh に転送する
- SlowDash の SlowMesh 上のメッセージを Kafka に転送する
- Kafka の統計情報を SlowDash のaブラウザに表示


# 使い方
SlowDash の Toolbox に Kafka Bridge タスクがあります．`slowdash.yaml` を編集してこれを追加してください．

```yaml
slowdash_project:
  tasks:
    - name: "@toolbox/kafka_bridge"
      auto_start: true
      parameters:
        bootstrap.servers: localhost:9092
        auto.offset.reset: latest
        exports:
          - mesh_topic: sd.control.>
            kafka_topic: control
            kafka_key_offset: 2
        imports:
          - kafka_topic: data
            mesh_topic: kafka.data
```

`exports` で SlowMesh から Kafka へのメッセージ転送を指定します．
この例では，SlowMesh の `sd.control.>` トピック（`sd.control.` から始まる全て）を Kafka の `control` トピックに転送するようにしています．
`kafka_key_offset` により，トピック名階層の（０始まりで）２番め以降を Kafka メッセージのキーとしています．
つまり，SlowMesh の `sd.control.HV.ch00.enabled` トピックは，Kafka の `control` トピックに，`HV.ch00.enabled` をキーとして送り出されます．

`imports` で Kafka から SlowMesh へのメッセージ転送を指定します．
この例では，Kafka の `data` トピックのメッセージを，SlowMesh の `kafka.data` トピックへ転送しています．
SlowMesh でのトピック名は，Kafka のトピック名とメッセージのキーを結合したものになります．
例えば，Kafka の data トピックにある `HV.ch00.readback` は，`kafka.data.HV.ch00.readback` というトピック名で SlowMesh に転送されます．

`parameters` には，Kafka のいくつかのパラメータを設定できます．
現在サポートされているパラメータは以下のとおりです．

| パラメータ名 | Kafka ターゲット | Kafka パラメータ | デフォルト値 |
|---|---|---|---|
|`enable.idempotence`| Producer | `enable.idempotence` |  true |
|`linger.ms` | Producer | `linger.ms` | 5 |
|`batch.siz` | Producer | `batch.size` | 128*1024 |
|`compression.type` | Producer | `compression.type` |  lz4 |
| `group.id` | Consumer | `group.id` | slowtask-{TaskName} |
| `auto.offset.reset` | Consumer | `auto.offset.reset` |  latest |

このタスクを実行すると，接続された Kafka に関する情報を保持する以下のものが生成されます：
- データチャンネル `kafka_info`: AdminClient, Producer, および Consumer に関する詳細情報の Tree 型データ
- HTML フォーム `html-kafka_info`: Kafka Info を簡略表示した HTML ページフラグメント


# 例

ツールボックスの Examples（`slowdash/toolbox/tasks/_common/kafka_bridge/examples`) に Kafka を使う例があります．

この例では，Kafka Bridge を使って Kafka のメセージと SlowMesh のメッセージを接続し，さらに別の SlowTask で SlowMesh のメッセージを処理しています．

### Kafka Bridge を使う SlowTask スクリプト

`slowdash.yaml` では，これらの２つの SlowTask を定義しています．

```yaml
slowdash_project:
  name: KafkaBridge

  system:
    our_security_is_perfect: true

  tasks:
    - name: "@toolbox/kafka_bridge"
      auto_start: true
      parameters:
        bootstrap.servers: localhost:9092
        auto.offset.reset: latest
        exports:
          - mesh_topic: sd.control.>
            kafka_topic: control
            kafka_key_offset: 2
        imports:
          - kafka_topic: data
            mesh_topic: kafka.data

    - name: kafka_test
      auto_start: true
```

この例で SlowMesh 上でメッセージを処理する SlowTaskスクリプトが，`sd_contents` にある `slowtask-kafka_test.py`です．
ここでは，以下のことを行っています．

- Kafka から転送されたデータトピック `kafka.data.>` を購読し，
  - トピック名からデータチャンネル名を取得
  - メッセージ本体を JSON として解釈し，`timestamp` と `value` を取得
  - SlowDash データストリーム `sd.data.stream` に publish
  - チャンネルごとにデータレートのトレンドを作成し，１秒ごとに SlowDash データストリームに publish
- Kafka へ転送される `sd.control` トピックに対し，
  - SlowMesh へ `sd.control.start` および `sd.control.stop` メッセージを（HTML から直接）送信

つまり，Kafka 側の何か（接続されている別コンポーネント）が，Kafka の `control` トピックを購読し，それに応じて `data` トピックに事前合意フォーマット（`timestamp` と `value` を持った JSON）でデータを出すことが想定されています．

以下は，このスクリプトの全体です．

```python
import slowpy
from slowpy.control import control_system as ctrl

tasklet = slowpy.mesh.Tasklet()
trends = {}

@tasklet.mesh.on('kafka.data.>')
async def process_kafka_data(headers, body):
    topic = headers['topic']
    channel = '.'.join(topic.split('.')[2:])
    timestamp = body.get('timestamp')
    value = body.get('value')
    
    await tasklet.mesh.aio_publish(
        slowpy.mesh.DataPacket(value, tag=channel, timestamp=timestamp).to('sd.data.stream')
    )

    if channel not in trends:
        trends[channel] = slowpy.Trend(length=3600, tick=1)
    trends[channel].fill(timestamp, value)


@tasklet.loop(interval=1.0)
async def stream_analyzed():
    for ch, trend in trends.items():
        await ctrl.aio_stream(f'trend_{ch}', trend)
    

@tasklet.content('html-kafka_test.html')
def html():
    return '''
    <form name="kafka_test">
      Target: <input name="target" value="10">
      <p>
      <button name="publish sd.control.start()">Start</button>
      <button name="publish sd.control.stop()">Stop</button>
    </form>
    '''
```

最後の `html()` 関数で，ブラウザに表示するフォームを作成していて，このフォームから `publish sd.control.start()` にバインドされたボタンを作成することにより，このボタンを押したときに `sd.control.start` というトピックのメッセージが SlowMesh に publish され，これがさらに Kafka Bridge により Kafka の `control` トピックに転送されます．

HTMLフォームが `target` という名前の INPUT を持っているため，この名前のフィールドを持った JSON ドキュメントがメッセージ本体になります．メッセージ本体のフォーマットを変更したい場合は，この例のように HTML から直接 Kafka Bridge へ向けて publish するのではなく，一度 SlowTask で受け取ってから再度 Kafka Bridge へ向けて publish してください．

### Kafka 側のダミー
`examples` ディレクトリには，ランダムウォークにより疑似データを生成して Kafka の `data` トピックに publish するテストスクリプト `test-kafka-randomwalk.py` があります．
このスクリプトは，Kafka の `control` トピックを subscribe して，`start` および `stop` キーをもつメッセージによりランダムウォークを開始・停止します．
このテストスクリプトがメッセージ本体に出すデータは，`timestamp` (float) および `value` (float) をフィールドに持つ JSON です．
さらに，このスクリプトは，`control` メッセージの本体の JSON を解釈し，`target` というフィールドからランダムウォークの目標値を取得します．

このスクリプトを走らせる前に，Kafka 本体を走らせておいてください．
Kafka は，`localhost:9092` で接続できることが想定されています．そうでない場合は，スクリプトの先頭付近を書き換えてください．

テストスクリプトは，SlowDash の venv を有効にしてから通常の Python スクリプトとして実行します．

```console
$ slowdash-activate-venv
$ python ./test-kafka-randomwalk
```

テストスクリプト開始後，SlowDash の example を開始できます（ここの順序は前後しても大丈夫なはずです）．

```console
$ slowdash
```
