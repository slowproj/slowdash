# Task: Kafka Bridge

Forwards messages between SlowMesh and Apache Kafka. The example uses a SlowDash browser to control an external program and display the measurements it sends back.

| Property | Description |
|---|---|
| Name | `kafka_bridge` |
| Input Topics | SlowMesh topics specified in `exports` |
| Output Topics | SlowMesh topics specified in `imports`, with the Kafka message key appended if present |
| Export Functions | - |
| Config Contents | `html-kafka_info.html` |
| External Dependencies | Apache Kafka, Python package `confluent-kafka` |

Maintainer: Sanshiro Enomoto


## Description
SlowMesh uses a hierarchy of topic names. In Kafka, messages on the same topic can have different keys. The bridge uses the Kafka key to carry part or all of the SlowMesh topic name.

For example, with the project file below, the task forwards messages in two directions.

- **Export** (SlowMesh to Kafka). The task subscribes to `control.>` and forwards the messages to the Kafka topic `control`. With `kafka_key_offset: 1`, it drops the first component of the SlowMesh topic name. A message on `control.HV.ch00.enabled` therefore has the Kafka key `HV.ch00.enabled`.
- **Import** (Kafka to SlowMesh). The task subscribes to the Kafka topic `data` and appends each message key to `kafka.data`. A message with the key `HV.ch00.readback` goes to `kafka.data.HV.ch00.readback`. A message with an empty or missing key goes to `kafka.data`.

The Kafka value is the JSON representation of the SlowMesh message body. The key is a UTF-8 string. On import, both a Kafka tombstone and a JSON `null` become Python `None`.

Either direction can be used alone. When using both, choose the topic mappings so that imported messages do not get exported back to the same Kafka topic. The bridge does not detect forwarding loops.


## Usage

### Setup
Use Python 3.12 or later for this task. You will also need a Kafka broker and the `confluent-kafka` Python package. If the package is missing from the SlowDash virtual environment, install it there.

```console
slowdash-activate-venv
python -m pip install 'confluent-kafka>=2.16,<3'
```

For a temporary Kafka broker at `localhost:9092`, use the Docker Compose setup in `utils/testbench` of SlowDash.

```console
cd PATH/TO/SLOWDASH/utils/testbench
docker compose up -d kafka
```

The bridge waits for Kafka to respond before subscribing to SlowMesh. Kafka topics listed in `imports` can be created later. The consumer checks for new topics every five seconds.

### Project file example
Add the task to `slowdash.yaml`.

```yaml
slowdash_project:
  name: KafkaBridge

  tasks:
    - name: "@toolbox/kafka_bridge"
      auto_start: true
      parameters:
        bootstrap.servers: localhost:9092
        auto.offset.reset: latest
        exports:
          - mesh_topic: control.>
            kafka_topic: control
            kafka_key_offset: 1
        imports:
          - kafka_topic: data
            mesh_topic: kafka.data
```

### Parameters

| Name | Default | Description | Example |
|---|---|---|---|
| `bootstrap.servers` | `localhost:9092` | Comma-separated list of brokers in the same Kafka cluster | `kafka01:9092,kafka02:9092` |
| `exports` | `[]` | SlowMesh to Kafka mappings | See above |
| `imports` | `[]` | Kafka to SlowMesh mappings | See above |
| `group.id` | `slowtask-{task_name}` | Kafka consumer group for imports | `slowdash-monitor` |
| `auto.offset.reset` | `latest` | Where to start reading when the group has no valid committed offset | `earliest` |
| `enable.idempotence` | `true` | Enable Kafka producer idempotence | `true` |
| `linger.ms` | `5` | Time in milliseconds to wait for more messages to fill a batch | `10` |
| `batch.size` | `131072` | Producer batch size in bytes | `65536` |
| `compression.type` | `lz4` | Compression used by the producer | `gzip` |

Each of `exports` and `imports` accepts a single mapping or a list of mappings. The singular names `export` and `import` are also accepted.

| Name | Default | Description | Example |
|---|---|---|---|
| `kafka_topic` | Required | Kafka topic to write to or read from | `control`, `data` |
| `mesh_topic` (export) | Required | SlowMesh topic or subscription pattern | `control.>` |
| `kafka_key_offset` (export) | `0` | Number of leading dot-separated components to remove from the topic name. With `0`, the entire name becomes the key. | `1` |
| `mesh_topic` (import) | Value of `kafka_topic` | SlowMesh topic to which the key is appended | `kafka.data` |

If the same Kafka topic appears more than once in `imports`, the last mapping takes effect.

### Restarting the bridge
Forwarding is best-effort. The bridge stores offsets after publishing to SlowMesh and commits them to Kafka every second. A restart can therefore cause duplicate messages. The bridge logs forwarding errors without retrying the failed message. Committing a later offset in the same partition can skip it.

### Kafka information
The task provides two ways to inspect Kafka from a SlowDash browser.

- The HTML form `html-kafka_info.html` shows the cluster ID, controller ID, brokers and a table of topics in the cluster. **Stored Msgs** sums the difference between the latest and earliest offsets over the partitions. **Total Msgs** sums the latest offsets. Both are estimates, particularly for compacted topics.
- The Tree channel `kafka_bridge.kafka_info` contains the `admin`, `producer` and `consumer` branches. The task queries Kafka for cluster information when the channel is read. The `producer` and `consumer` branches are for the bridge's own Kafka clients.


## Example

### Overview
The [example project](../examples/slowdash.yaml) runs two tasks, `kafka_bridge` and `kafka_test`. A separate Python program, [test-kafka-randomwalk.py](../examples/test-kafka-randomwalk.py), simulates a device that accepts commands and sends measurements through Kafka.

| Action | SlowMesh topic | Kafka topic | Kafka key |
|---|---|---|---|
| Start (export) | `control.start` | `control` | `start` |
| Stop (export) | `control.stop` | `control` | `stop` |
| Measurement (import) | `kafka.data.randomwalk` | `data` | `randomwalk` |

Clicking **Start** sends the value of the **Target** field in the message body, for example `{"target": "10"}`. The program starts a random walk around the target and sends a JSON object with `timestamp` and `value` fields about every 0.2 seconds.

The [kafka_test task](../examples/sd_contents/slowtask-kafka_test.py) subscribes to `kafka.data.>`, streams each measurement to the browser as `randomwalk` and updates the one-second averages in `trend_randomwalk`. The bridge itself does not require any particular fields in the JSON body.

### Running the example
Start Kafka first. If you use a broker other than `localhost:9092`, change `bootstrap.servers` in `examples/slowdash.yaml` and `servers` in `examples/test-kafka-randomwalk.py`.

On a new broker, create the `control` and `data` topics before starting the example so that both consumers can subscribe before the first **Start** command. For the testbench broker, run the following in `utils/testbench` once Kafka is ready.

```console
for topic in control data; do
    docker compose exec -T kafka /opt/kafka/bin/kafka-topics.sh \
        --bootstrap-server localhost:9092 --create --if-not-exists \
        --topic "$topic" --partitions 1 --replication-factor 1
done
```

Run the simulated device in one terminal.

```console
cd PATH/TO/SLOWDASH/toolbox/tasks/_common/kafka_bridge/examples
slowdash-activate-venv
python test-kafka-randomwalk.py
```

In another terminal, start SlowDash from the same directory.

```console
cd PATH/TO/SLOWDASH/toolbox/tasks/_common/kafka_bridge/examples
slowdash --port=18881
```

Open [SlowDash](http://localhost:18881) and select the [kafka_test layout](../examples/sd_contents/slowplot-kafka_test.json). Allow a few seconds for the consumers to subscribe, enter a target and click **Start**. The current value and its trend should appear alongside the Kafka information. Change the target and click **Start** again to see the values approach the new target. Click **Stop** to stop generating measurements.

If the simulated device does not print `RECEIVED: "control,start"`, click **Start** again after a few seconds. With `latest`, the first command can arrive before the device is ready to receive it.
