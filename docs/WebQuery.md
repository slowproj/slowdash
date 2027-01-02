---
title: Web Query
---

# URL Parameters
## SlowPlot
### URL
#### Case 1: Start from blank
```http
http://ADDRESS:PORT/slowplot.html?OPTIONS
```

#### Case 2: Making a plot of (a) specified channel(s)
```
http://ADDRESS:PORT/slowplot.html?channel=CHANNELS&OPTIONS
```

- CHANNELS is a list of channels separated by `,` without spaces.
- To make multiple plots, separate the channels by `;`.
- Plots can have type specifier, separated by `/`. Default is "timeseries".
- Example: `channel=ch0,ch1;log/table`.

#### Case 3: Using saved configuration file
```
http://ADDRESS:PORT/slowplot.html?config=CONFIG_FILE&OPTIONS
```

### Mandatory Options
- For Case 2: `channel=CAHNNEL_LIST`
- For Case 3: `config=CONFIG_FILE`

### Optional Options
- `to=TIME` (in UNIX time or ISO format, default: current time)
- `length=LENGTH` (default: 900)
- `reload=RELOAD` (default: 300)
- `grid=GRID` (default: 2x1)


## SlowDash
### URL
```
http://ADDRESS:PORT/slowdash.html?config=CONFIG_FILE&OPTIONS
```
### Mandatory Options
- `config=CONFIG_FILE`

### Optional Options
- `time=TIME` (in UNIX time or ISO format, default: current time)
- `length=LENGTH` (default: 3600)
- `reload=RELOAD` (default: 300)

## SlowCruise
### URL
```
http://ADDRESS:PORT/slowcruise.html?config=CONFIG_FILE&OPTIONS
```

### Mandatory Options
- `config=CONFIG_FILE`

### Optional Options
- `interval=INTERVAL` (default: 60)



# Web API

## Ping
### Request
```
GET http://ADDRESS:PORT/api/ping
```
### Reply
```json
"pong"
```

## Echo Request
### Request
```
GET http://ADDRESS:PORT/api/echo/PATH?OPTIONS
```
### Reply
```json
{
    "URL": "echo/PATH?OPTIONS",
    "Path": [ PATH_ELEMENTS ],
    "Opts": { OPTION_ELEMENTS }
}
```

## Getting Project Configuration
### Request
```
GET http://ADDRESS:PORT/api/config
```

### Reply Example (ExampleProjects/SlowTask/PID)
```json
{
   "slowdash": {
       "version": "261128 \"Mamquam\""
   },
   "project": {
       "name": "PID Control",
       "title": "PID Control",
       "server_url": "http://vp13:18881",
       "is_secure": true,
       "is_cgi": false,
       "is_command": true,
       "is_async": true
    },
    "data_source": {
        "SQLite": {
            "schemata": {
                "time_series": [
                    "numeric_data[channel]@timestamp(unix)=value"
                ],
                "object": [],
                "object_time_series": [
                    "object_data[channel]@timestamp(unix)=value"
                ]
            }
        }
    },
    ...
}
```

## Channel List Query
### Request
```
GET http://ADDRESS:PORT/api/channels
```
### Reply
```json
[
    { "name": CH0_NAME, "type": CH0_TYPE },
    ...
]
```
All the fields except for `name` are optional. If available, `unit` (string), `decoding` (JSON object), `description` (string), and `options` (JSON object) are also included (see "Channel Information" in [Data Binding](DataBinding.html)).
Add the `force_rescan=true` option to read the list again from the data sources.

In addition to the channels in the data sources (databases), the list includes:

- Names of variables exported by SlowTasks
- Data channels flowing on SlowMesh `sd.data.*` topics (via WebMesh)

## Data Query
### Request
```
GET http://ADDRESS:PORT/api/data/CHANNEL_LIST?OPTIONS
```
channel list is:
```
CH0,CH1,CH2...
```
options are:

```
length=LENGTH [SEC, default 3600]
to=TO [TIMESTAMP, 0 (now, default)]
resample=RESAMPLE [BUCKET_WIDTH_SEC, -1 (no resampling, default), 0 (auto)]
reducer=REDUCER ["last" (default), "mean", "sum", ...]
filler=FILLER ["fillna" (default), "last", "linear", ...]
envelope=1 [ 0 (no envelope, default), 1 (with envelope) ]
```

For details see the [Data Model section](DataModel.html).

In addition to the data in the data sources (databases), the following can be queried with the same API and the same reply format:

- Values of variables exported by SlowTasks
  - Values are returned only if the query period specified by `length` and `to` includes the current time (typically a query with `to=0`).
- Data flowing on SlowMesh `sd.data.*` topics, cached by WebMesh (returned only if other components do not return the requested data)

The same API can also be used to read the SlowMesh Registry and the PubSub Last-Value Cache; see the next section.

For details of SlowMesh, see [SlowMesh](Mesh.html).

## Mesh Registry / PubSub Cache Query
The SlowMesh Registry (Key-Value Store) and the PubSub Last-Value Cache can be accessed with the same API as the Data Query, by using channel names of the form `@registry:KEY`.
Although the API and the reply format are the same, the contents are essentially different from the data in the data sources:

- What is returned is the **current value** held in the Registry, not time-series data from a database. There is no history; the query period (`length` and `to`) does not select the value.
- The value is placed in the `x` field of the reply:
  - A number is returned as is (scalar).
  - A dict is returned as `{"tree": VALUE}` (tree), which can be displayed with a Tree panel.
  - Other values are returned as strings.
  - If the key does not exist, `{}` is returned.

### Request
```
GET http://ADDRESS:PORT/api/data/@registry:KEY
```

- Multiple channels can be requested, separated by `,`, and can be mixed with other data channels.
- If the KEY ends with `>`, the value including all sub-branches is returned as a single JSON object (tree). Do not forget the final `>` when you want the whole subtree.

### Registry Values
Values written to the Registry by SlowTasks (or by other SlowMesh clients) can be read directly.

#### Example
```console
$ curl "http://localhost:18881/api/data/@registry:state.run"
{
    "@registry:state.run": {
        "start": 1781858837.4758086,
        "t": 3600.0,
        "x": {"tree": {"$value": "running", "mode": "physics", "number": 123}}
    }
}
```

### PubSub Last-Value Cache
The SlowDash server subscribes to all SlowMesh PubSub topics (except for RPC topics, `sd.rpc.*`), and keeps the last message of each topic in the Registry under the key `pubsub.TOPIC`.
Through the Registry, therefore, the last published value of any PubSub topic can be read with the same API, even if the message was published before the client connected.

| Channel | Contents |
|---|---|
| `@registry:pubsub.TOPIC` | Last message published to `TOPIC` |
| `@registry:pubsub.sd.task.spec.TASK_NAME.>` | Spec of the task, as a single JSON object |
| `@registry:pubsub.sd.task.heartbeat.>` | Heartbeats of all tasks, as a single JSON object |
| `@registry:pubsub.sd.form.FORM_NAME.>` | Last input values of the web form |
| `@registry:pubsub.>` | Entire PubSub Last-Value Cache, as a tree |

#### Example
```console
$ curl "http://localhost:18881/api/data/@registry:pubsub.sd.task.heartbeat.>"
```

For the Registry and the PubSub Last-Value Cache, see also [Registry (Key-Value Store)](#registry-key-value-store) below and [SlowMesh](Mesh.html).

## Fetching Blob Data Content
### Request
```
GET http://ADDRESS:PORT/api/blob/CHANNEL?id=ID
```

## Listing User Content Entries
### Request
```
GET http://ADDRESS:PORT/api/content/itemlist
```

Contents provided by SlowTasks are also included in the list, in the same form as files under the project `sd_contents` directory.

## Fetching User Content
This returns decoded contents in JSON. If the file is YAML, it is converted into JSON. If the file is a Python script, the reply content will be dynamically generated.

### Request
```
GET http://ADDRESS:PORT/api/content/item/FILENAME
```

If the content is provided by a SlowTask, the content generated by the task is returned.

## Listing User Content Files
### Request
```
GET http://ADDRESS:PORT/api/content/filelist
```

## Fetching User Content Files
This returns the raw content of the file

### Request
```
GET http://ADDRESS:PORT/api/content/file/FILENAME
```

- The FILENAME must:
  - start with an alphabet or `_`
  - consist of only alphabets, digits, `_`, `-`, `.`
  - end with one of: `.json`, `.yaml`, `.html`, `.png`, `.jpg`, `.jpeg`, `.svg`, `.csv`


## Uploading User Content Files
### Request
```
POST http://ADDRESS:PORT/api/content/file/NAME?OPTIONS
[ with JSON text as contents ]
```
- The NAME must:
  - consist of only alphabets, digits, `.`, `_` and `-`.
- Depending on securiy settings, only certain file names and types might be accepted.
- Files are stored under the `content` sub-directory of the user project directory.

### Response
- If the file writing is not permitted by the file system,
    - returns the HTTP response code 403 (Forbidden).
- If the file already exists, and OPTION does not include `overwrite=yes`,
    - returns the HTTP response code 202 (Accepted) without overwriting.
- Otherwise, the file will be created or overwritten, and
    - if writing is successful, returns HTTP response 201 (Created).
    - otherwise returns HTTP response 500 (Internal Server Error).


### JavaScript Snippet
```javascript
fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json; charset=utf-8' },
    body: JSON.stringify(doc, null, 2)
})
.then(response => {
    if (response.status == 202) {
       // file already exists. retry with overwrite=yes to overwrite
       return;
    }
    if (! response.ok) {
        throw new Error(response.status + " " + response.statusText);
    }
    //// success ////
    ....
})
.catch(e => {
    //// error  ////
    ....
});
```


## Sending Commands to User Modules
### Request
```
POST http://ADDRESS:PORT/api/control
[ with JSON text as contents ]
```

### Response
- If the command is not recognized, returns the HTTP response 400 (Bad Request).
- If the command is processed, returns the HTTP response 200, with contents of:
  - If the user module provides custom result JSON (typically with `{"status": ...; "message": ...}`), it will be returned.
  - Otherwise, returns `{"status": "ok"}` on success, or  `{"status": "error"}` on error.

### JavaScript Snippet
A typical JavaScript would look like:
```javascript
fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json; charset=utf-8' },
    body: JSON.stringify(doc, null, 2)
})
.then(response => {
    if (! response.ok) {
        throw new Error(response.status + " " + response.statusText);
    }
    return response.json();
})
.then(doc => {
    if ((doc.status ?? '').toUpperCase() == 'ERROR') {
        throw new Error(doc.message ?? '');
    }
    //// success ////
    ....
})
.catch(e => {
    //// error ////
    ....
});
```


## Sending Commands to SlowTasks
The same `api/control` endpoint is used to send requests to SlowTasks through SlowMesh.

### Request
```
POST http://ADDRESS:PORT/api/control
[ with JSON text as contents ]
```

- The contents is a JSON document containing HTML Form input values (an object collecting the `name` and `value` of `<input>` elements in the form).
- The `name` of a `<button>` element (or an `<input type="submit">` element) is interpreted as the request.

#### RPC Call Request
- Syntax: `TASK_NAME.FUNCTION_NAME(FIXED_PARAMETER_LIST)`
- Example: `<button name="run_controller.start(run_mode='normal')">`
- The RPC arguments are formed by adding the fixed parameters to the `name` and `value` pairs of the `<input>` elements in the Form (excluding elements with `type="submit"`).
- The RPC signature is inspected so that only required parameters are selected, with type checking and type conversion also performed.

#### Publish Request
- Syntax: `publish TOPIC_NAME(FIXED_PARAMETER_LIST)`
- Example: `<button name="publish my_setup.start(run_mode='normal')">`
- A JSON object of Key-Value Pairs is published to the topic, formed by adding the fixed parameters to the `name` and `value` pairs of the `<input>` elements in the Form (excluding elements with `type="submit"`).

### Response
For an RPC Call Request:

- Success: 200, `{ "status": "ok", "return_value": RETURN_VALUE }`
- RPC error (exception at the called destination): 200, `{ "status": "error", "message": ERROR_MESSAGE }`
- RPC cancellation (Async-Task Cancelled at the called destination): 200, `{ "status": "cancelled" }`
- Background execution accepted (`concurrency` is `single` or `parallel`): 200, `{ "status": "accepted" }`
- Background execution not started because already running (`concurrency` is `single`): 200, `{ "status": "notice", "message": MESSAGE }`
- Other errors: a 4xx error response

For a Publish Request:

- Success: 200, `{ "status": "ok" }`
- Error: a 4xx error response


## SlowTask Control
For details of SlowTask, see [SlowMesh](Mesh.html).

### Task Catalog
Returns a list of task settings derived from task configuration, script files, and related information.

#### Request
```
GET http://ADDRESS:PORT/api/task/catalog
```

#### Reply Example
```json
{
  "randomwalk": {
    "name": "randomwalk",
    "file_path": "sd_contents/slowtask-randomwalk.py",
    "command": "slowdash-task sd_contents/slowtask-randomwalk.py --name=randomwalk",
    "auto_start": true
  },
  "store": {
    "name": "store",
    "file_path": "sd_contents/slowtask-store.py",
    "command": "slowdash-task sd_contents/slowtask-store.py --name=store",
    "auto_start": true
  }
}
```

### Task Status
Returns a list of the status of all tasks, including Task Specs of running tasks.

#### Request
```
GET http://ADDRESS:PORT/api/task/status
```

#### Reply Example
```json
[
  {
    "name": "store",
    "proc_id": [ 17769 ],
    "heartbeat_expire": 1787536123,
    "spec": {
      "mesh_id": "store_vp13_17769_1",
      "name": "store",
      "timestamp": 1787535529.8033955,
      "heartbeat_interval": 5,
      "functions": {},
      "variables": { ... },
      "contents": { ... },
      "stdio": {
        "stdin": [ "sd.task.stdin.store.store_vp13_17769_1" ],
        "stdout": [ "sd.task.stdout.store.store_vp13_17769_1" ],
        "stderr": [ "sd.task.stdout.store.store_vp13_17769_1" ]
      }
    }
  },
  {
    "name": "randomwalk",
    ...
  }
]
```

### Starting / Stopping Tasks
Starts, stops, or forcibly terminates the specified task.

#### Request
```
POST http://ADDRESS:PORT/api/task/control/TASK_NAME
{ "action": ACTION }
```

- `ACTION` is one of `start` / `stop` / `kill`.
  - `start` is available only when the catalog contains a `command`. The task is executed as a child process.
  - `stop` is available only when a Heartbeat of the task exists on SlowMesh. The task's `_sd_stop()` function is called through SlowMesh RPC.
  - `kill` is available only when the status contains a process ID (a SlowTask started externally cannot be killed). SIGKILL is sent.


## Registry (Key-Value Store)
For details of the Registry, see [SlowMesh](Mesh.html).

The Registry also holds the PubSub Last-Value Cache under the key `pubsub.TOPIC`, so the last published message of a topic can be read through this API (e.g., `api/registry/value/pubsub.sd.task.heartbeat.>`). See [PubSub Last-Value Cache](#pubsub-last-value-cache).

### Getting a Value
#### Request
```
GET http://ADDRESS:PORT/api/registry/value/KEY?OPTIONS
```

options are:
```
with_meta=true  [ false (value only, default), true (with metadata) ]
```

#### Reply Example
```console
$ curl "http://localhost:18881/api/registry/value/state.run"
{"$value": "running", "mode": "physics", "number": 123}
```

- If the KEY ends with `>`, the value including all sub-branches is returned as a single JSON object (e.g., `pubsub.sd.task.heartbeat.>`).
- With `with_meta=true`, a JSON document including metadata is returned:
```json
{
    "key": KEY,
    "value": VALUE,
    "revision": CAS_REVISION,
    "updated": LAST_WRITE_TIME
}
```

### Listing Keys
#### Request
```
GET http://ADDRESS:PORT/api/registry/keys/PATH?OPTIONS
```

options are:
```
limit=LIMIT  [ default 100 ]
```

### Reading Registry Values as Data
Registry values, including the PubSub Last-Value Cache (`pubsub.TOPIC`), can also be read through the Data Query API, with channel names of the form `@registry:KEY`. See [Mesh Registry / PubSub Cache Query](#mesh-registry-pubsub-cache-query).


## Log
Returns recent SlowMesh log messages retained in memory by the server. Up to 1000 entries are retained; older entries are discarded. Logs do not survive a server restart.

### Request
```
GET http://ADDRESS:PORT/api/log
```

### Reply
```json
{
    "columns": [ "Time", "Level", "Source", "Location", "Message" ],
    "table": [
        [ TIMESTAMP, LEVEL_NAME, LOGGER, MODULE, MESSAGE ],
        ...
    ]
}
```


## WebMesh (SlowMesh PubSub over HTTP)
WebMesh allows Publish / Subscribe operations on SlowMesh to be performed over HTTP.
Publish is implemented using ordinary POST requests, while Subscribe is implemented using Server-Sent Events (SSE).
For details, see [SlowMesh](Mesh.html).

### Attaching an SSE Connection
#### Request
```
GET http://ADDRESS:PORT/event/webmesh/attach
[ as an EventSource (Server-Sent Events) ]
```

#### Events
- `register` event: the server distributes a client ID, as `{ "client_id": CLIENT_ID }`
- `message` event: subscribed messages, including data and standard output. The JSON body contains `subscribed_topic`, `headers`, and `body`.

#### JavaScript Snippet
```javascript
let sse = new EventSource('http://ADDRESS:PORT/event/webmesh/attach');
let client_id = null;
sse.addEventListener("register", (event) => {
    client_id = JSON.parse(event.data).client_id;
});
sse.addEventListener("message", (event) => {
    const message = JSON.parse(event.data);
    const headers = message.headers;
    const body = message.body;
    ....
});
```

### Subscribing
Specifies a topic to subscribe to. It may be called multiple times.

#### Request
```
POST http://ADDRESS:PORT/api/webmesh/subscribe
{ "client_id": CLIENT_ID, "topic": TOPIC }
```

- At present, only the following topics can be subscribed to. SlowMesh topic filters cannot be used; use `*` and `>` literally as shown, and replace the `{...}` portion as appropriate.
  - `sd.data.*.{channel}`
  - `sd.form.{form_name}.>`
  - `sd.task.life_event.>`
  - `sd.task.heartbeat.>`
  - `sd.task.stdout.>`

#### Response
- Success: `{ "status": "ok" }`
- Error (invalid topic, unknown client ID): `{ "status": "error", "message": ERROR_MESSAGE }`

### Unsubscribing
Specifies a topic, or cancels all subscriptions for the specified client ID.

#### Request
Unsubscribing a topic:
```
POST http://ADDRESS:PORT/api/webmesh/unsubscribe
{ "client_id": CLIENT_ID, "topic": TOPIC }
```

Cancalling all subscriptions for the client ID:
```
POST http://ADDRESS:PORT/api/webmesh/unsubscribe
{ "client_id": CLIENT_ID }
```

### Publishing
Publishes the JSON contents to the SlowMesh topic.

#### Request
```
POST http://ADDRESS:PORT/api/webmesh/publish/TOPIC
[ with JSON text as contents ]
```

#### Response
- Success: `{ "status": "ok" }`
- Error: `{ "status": "error", "message": ERROR_MESSAGE }`

#### JavaScript Snippet
```javascript
const topic = 'sd.control.start';
const message = {
    'run_number': 10,
    'length': 3600,
};
fetch('http://ADDRESS:PORT/api/webmesh/publish/' + encodeURIComponent(topic), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json; charset=utf-8' },
    body: JSON.stringify(message),
});
```
