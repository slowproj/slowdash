---
title: Toolbox
---

# 概要
Slow Task および User Module の Python スクリプトは，Toolbox に入れることにより，共有部品として使用可能になります．
SlowDash パッケージには，すでにいくつかの汎用の Slow Task スクリプトが含まれています．

Toolbox にあるスクリプトを使用するには，`slowdash.yaml` の `task` エントリで，タスク名の前に `@toolbox/` を付加します．
その他は，プロジェクトディレクトリの `sd_contents` にあるスクリプトと同様の振る舞いになります．

以下は，Toolbox にある `data_request_redis` という Slow Task を使用する例です．

```yaml
slowdash_project:
  title: Redis Streaming-on-Demand

  environment:
    - REDIS_URL=redis://localhost:6379/12

  task:
    - name: "@toolbox/data_request_redis"
      auto_load: true
      parameters:
        redis_url: ${REDIS_URL}

  data_source:
    url: ${REDIS_URL}
```
YAML の文法により，`@toolbox/` を指定する場合は値全体を `"` で囲まなければならないことに注意してください．

SlowTask の実体は，`toolbox/tasks` 以下にあります．`name` フィールドの `@toolbox/` 以降の部分の名前 `{name}` に対し，`toolbox/tasks/_common/{name}/slowtask-{name}.py` が検索され，それが存在しない場合，`toolbox/tasks/{name}/slowtask-{name}.py` が検索されます．`{name}` にはサブディレクトリも使用できます．
```yaml
  task:
    - name: "@toolbox/project8/store"    # toolbox/tasks/project8/store/slowtask-store.py
      auto_load: true
```
この場合，タスク名は，`/` 区切りの最後の部分になります（この例では `store`）．
現時点では，`name` に `.` 文字を含むことはできません．

同じスクリプトを複数走らせたい場合は，異なる `name` を使い，スクリプトを別に `script` として指定してください．
```yaml
  task:
    - name: redis_1
      script: "@toolbox/data_request_redis"
      auto_load: true
      parameters:
        redis_url: ${REDIS_URL_1}
        
    - name: redis_2
      script: "@toolbox/data_request_redis"
      auto_load: true
      parameters:
        redis_url: ${REDIS_URL_2}
```

あるいは，`file_path` を直接指定しても構いません．
```yaml
  task:
    - name: redis_1
      file_path: "@toolbox/data_request_redis/slowtask-data_request_redis.py"
      auto_load: true
      parameters:
        redis_url: ${REDIS_URL_1}
        
    - name: redis_2
      file_path: "@toolbox/data_request_redis/slowtask-data_request_redis.py"
      auto_load: true
      parameters:
        redis_url: ${REDIS_URL_2}
```


Toolbox の Task ディレクトリには，Python スクリプトの他に，それぞれのタスク専用のドキュメント (`docs`) および使用例 (`examples`) があります．
