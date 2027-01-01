# Created by Sanshiro Enomoto on 3 June 2023 #


import os, sys, time, json, math, numbers, logging
from urllib.parse import urlparse
from .store import DataStore


class TableFormat:
    def __init__(self):
        self.db = None
        self.table = None

    
    def bind(self, db, table):
        self.db = db
        self.table = table

        
    # override as needed
    def is_table_ready(self, cur):
        table_list = [ name.upper() for name in self.db.get_table_list(cur) ]
        return self.table.upper() in table_list

    
    # override as needed
    def create_table(self, cur, tag, fields, values):
        if self.table is None or len(values) == 0:
            return False

        if self.db.get_relations(cur).get(self.table.upper()) == 'view':
            logging.error(
                f'SQL: "{self.table}" is a view, not a table; data cannot be written with {type(self).__name__}. '
                'If the view was created by ChannelTableFormat, specify "table_format=ChannelTableFormat()".'
            )
            return False
        
        result = False
        try:
            if isinstance(values[0], numbers.Real) and not isinstance(values[0], bool):
                result = self.create_numeric_table(cur)
            else:
                result = self.create_text_table(cur)   # complex goes here
        except Exception as e:
            logging.error(f'SQL: unable to create table "{self.table}": {e}')
            result = False

        return result

    
    # to be implemented in a subclass    
    def create_numeric_table(self, cur):
        return False

    
    # to be implemented in a subclass    
    def create_text_table(self, cur):
        return False

    
    # override as needed
    def write(self, cur, timestamp, tag, fields, values, update):
        channels = DataStore._channels(tag, fields)
        try:
            for i in range(min(len(channels), len(values))):
                self.write_single(cur, timestamp, channels[i], values[i], update)
        except Exception as e:
            logging.error('SQL Error: %s' % str(e))
            if update is True:
                self.db.rollback()  # keep the existing data that has been deleted for this update

            
    # override as needed
    def write_single(self, cur, timestamp, channel, value, update):
        if update is True:
            # DELETE and INSERT (in a transaction):
            # this is worse than UPSERT, as DELETE/INSERT might trigger re-indexing,
            # but there is no reliable standard way for UPSERT usable in all RDBMS...
            sql = f"DELETE FROM {self.table} WHERE channel={self.db.placeholder}"
            logging.debug(f'{sql}: {(channel,)}')
            cur.execute(sql, (channel,))
            
        if isinstance(value, numbers.Real) and not isinstance(value, bool):
            if not math.isfinite(value):
                # inf/nan -> None
                # MySQL and SQLite cannot handle NaN, MySQL cannot handle inf
                self.insert_numeric_data(cur, timestamp, channel, None)  
            else:
                self.insert_numeric_data(cur, timestamp, channel, float(value))
        elif isinstance(value, str):
            self.insert_text_data(cur, timestamp, channel, value)
        else:
            try:
                jval = json.dumps(value)
                self.insert_text_data(cur, timestamp, channel, jval)
            except:
                self.insert_text_data(cur, timestamp, channel, str(value))
            
    # to be implemented in a subclass
    def insert_numeric_data(self, cur, timestamp, channel, value):
        pass

    
    # to be implemented in a subclass
    def insert_text_data(self, cur, timestamp, channel, value):
        pass
    

    
class LongTableFormat(TableFormat):
    # these can be overriden. Set None to disable table creation
    # Note: REAL is 64 bit in MySQL and SQLite. For PostgreSQL, timestamp will be DateTime with TimeZone.
    schema_numeric = '(timestamp REAL, channel VARCHAR(100), value REAL, PRIMARY KEY(channel,timestamp))'
    schema_text = '(timestamp REAL, channel VARCHAR(100), value TEXT, PRIMARY KEY(channel,timestamp))'

    
    def create_numeric_table(self, cur):
        if self.schema_numeric is None:
            return False
        else:
            cur.execute(f'CREATE TABLE {self.table}{self.schema_numeric}')
            return True

    
    def create_text_table(self, cur):
        if self.schema_text is None:
            return False
        else:
            cur.execute(f'CREATE TABLE {self.table}{self.schema_text}')
            return True


    def insert_numeric_data(self, cur, timestamp, channel, value):
        sql = f"INSERT INTO {self.table}(timestamp,channel,value) "
        sql += f"VALUES(%.3f,%s,%s);" % (timestamp, self.db.placeholder, self.db.placeholder)
        params = (channel, value)
        cur.execute(sql, params)

        
    def insert_text_data(self, cur, timestamp, channel, value):
        sql = f"INSERT INTO {self.table}(timestamp,channel,value) "
        sql += f"VALUES(%.3f,%s,%s);" % (timestamp, self.db.placeholder, self.db.placeholder)
        params = (channel, str(value))
        cur.execute(sql, params)
            
            

class LongTableFormat_DateTime_PostgreSQL(LongTableFormat):
    # REAL in PostgreSQL is 32-bit, whereas it is 64-bit in MySQL and SQLite. We use DOUBLE (64-bit) for the default
    schema_numeric = '("timestamp" TIMESTAMP WITH TIME ZONE , channel VARCHAR(100), value DOUBLE PRECISION, PRIMARY KEY(channel,"timestamp"))'
    schema_text = '("timestamp" TIMESTAMP WITH TIME ZONE, channel VARCHAR(100), value TEXT, PRIMARY KEY(channel,"timestamp"))'

    
    def insert_numeric_data(self, cur, timestamp, channel, value):
        sql = f'INSERT INTO {self.table}("timestamp",channel,value) '
        sql += f"VALUES(TO_TIMESTAMP(%.3f),%s,%s);" % (timestamp, self.db.placeholder, self.db.placeholder)
        params = (channel, value)
        cur.execute(sql, params)

        
    def insert_text_data(self, cur, timestamp, channel, value):
        sql = f'INSERT INTO {self.table}("timestamp",channel,value) '
        sql += f"VALUES(TO_TIMESTAMP(%.3f),%s,%s);" % (timestamp, self.db.placeholder, self.db.placeholder)
        params = (channel, str(value))
        cur.execute(sql, params)
        


class LongTableFormat_DateTime_MySQL(LongTableFormat):
    # Timestamps in MySQL are stored in UTC. As of Mar 2025, pymysql and aiomysql cannot handle this properly
    # (treated as "naive"), so if this format is used, use "unspecified utc" time type in SlowDash.
    # Also, the timestamp values cannot go beyond year 2038...
    schema_numeric = '(timestamp TIMESTAMP(3) , channel VARCHAR(100), value REAL, PRIMARY KEY(channel,timestamp))'
    schema_text = '(timestamp TIMESTAMP(3), channel VARCHAR(100), value TEXT, PRIMARY KEY(channel,timestamp))'

    
    def insert_numeric_data(self, cur, timestamp, channel, value):
        sql = f"INSERT INTO {self.table}(timestamp,channel,value) "
        sql += f"VALUES(FROM_UNIXTIME(%.3f),%s,%s);" % (timestamp, self.db.placeholder, self.db.placeholder)
        params = (channel, value)
        cur.execute(sql, params)

        
    def insert_text_data(self, cur, timestamp, channel, value):
        sql = f"INSERT INTO {self.table}(timestamp,channel,value) "
        sql += f"VALUES(FROM_UNIXTIME(%.3f),%s,%s);" % (timestamp, self.db.placeholder, self.db.placeholder)
        params = (channel, str(value))
        cur.execute(sql, params)
        


class ChannelTableFormat(TableFormat):
    '''
    Long format with a separate table for channels. For the table name "X", these are created if they do not exist:
      - X_raw: data table, (channel_id, timestamp, value, value_text)
      - X_channels: channel table, (channel_id, name, type, unit, decoding, description, options)
      - X: view for all the data, (timestamp, channel, value, value_text)
      - X_numeric: view for numeric data, (timestamp, channel, value)
      - X_text: view for strings and JSON objects such as histograms, (timestamp, channel, value)
    New channels are added to the channel table with "name" and "type" when data is written for the first time.
    The other columns are for users: SlowPy never modifies existing rows, and users can add more columns.
    If a table (not a view) named "X" already exists, data is written there in the default format of the DB.
    '''

    schema_channels = {
        'sqlite': '''(
            channel_id INTEGER PRIMARY KEY,
            name TEXT NOT NULL UNIQUE,
            type TEXT NOT NULL,
            unit TEXT,
            decoding TEXT,
            description TEXT,
            options TEXT
        )''',
        'postgresql': '''(
            channel_id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
            name TEXT NOT NULL UNIQUE,
            type TEXT NOT NULL,
            unit TEXT,
            decoding TEXT,
            description TEXT,
            options TEXT
        )''',
        # the default collation of MySQL is case-insensitive
        'mysql': '''(
            channel_id INTEGER AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL UNIQUE,
            type VARCHAR(32) NOT NULL,
            unit VARCHAR(255),
            decoding TEXT,
            description TEXT,
            options TEXT
        )''',
    }
    
    schema_raw = {
        'sqlite': '''(
            channel_id INTEGER NOT NULL,
            timestamp REAL NOT NULL,
            value REAL,
            value_text TEXT,
            PRIMARY KEY (channel_id, timestamp)
        )''',
        # REAL in PostgreSQL is 32-bit
        'postgresql': '''(
            channel_id INTEGER NOT NULL,
            "timestamp" TIMESTAMP WITH TIME ZONE NOT NULL,
            value DOUBLE PRECISION,
            value_text TEXT,
            PRIMARY KEY (channel_id, "timestamp")
        )''',
        # TEXT in MySQL is limited to 64 kB
        'mysql': '''(
            channel_id INTEGER NOT NULL,
            timestamp DOUBLE NOT NULL,
            value DOUBLE,
            value_text LONGTEXT,
            PRIMARY KEY (channel_id, timestamp)
        )''',
    }

    
    def __init__(self):
        super().__init__()
        self.fallback_format = None    # used if a table already exists with the name for the view
        self.channel_table = {}        # { name: (channel_id, type) }, only for those committed to DB
        self.warned_channels = set()

        
    def bind(self, db, table):
        super().bind(db, table)
        
        self.raw_table = f'{table}_raw'
        self.channels_table = f'{table}_channels'

        self.time_column = 'timestamp'
        self.time_value = '%.3f'
        if self.db.dialect == 'postgresql':
            self.time_column = '"timestamp"'
            self.time_value = 'TO_TIMESTAMP(%.3f)'

        source = f'FROM {self.raw_table} r JOIN {self.channels_table} c ON c.channel_id = r.channel_id'
        columns = f'r.{self.time_column}, c.name AS channel'
        self.views = {
            f'{table}': f'SELECT {columns}, r.value, r.value_text {source}',
            f'{table}_numeric': f'SELECT {columns}, r.value {source} WHERE r.value_text IS NULL',
            f'{table}_text': f'SELECT {columns}, r.value_text AS value {source} WHERE r.value_text IS NOT NULL',
        }

        
    def is_table_ready(self, cur):
        try:
            relations = self.db.get_relations(cur)
        except Exception as e:
            logging.error(f'SQL: unable to get table list: {e}')
            return False
        
        if relations.get(self.table.upper()) == 'table':
            if self.fallback_format is None:
                self.fallback_format = self.db.default_table_format()
                self.fallback_format.bind(self.db, self.table)
                logging.warning(
                    f'SQL: table "{self.table}" already exists; '
                    f'using {type(self.fallback_format).__name__} instead of {type(self).__name__}'
                )
            return True
        
        names = [ self.channels_table, self.raw_table, *self.views.keys() ]
        return all(name.upper() in relations for name in names) and self._check_columns(cur)

    
    def create_table(self, cur, tag, fields, values):
        if self.db.dialect not in self.schema_raw:
            logging.error(f'SQL: {type(self).__name__} is not available for {type(self.db).__name__}')
            return False
        
        relations = self.db.get_relations(cur)
        for name, schema in ((self.channels_table, self.schema_channels), (self.raw_table, self.schema_raw)):
            if name.upper() not in relations:
                if not self._create(cur, name, f'CREATE TABLE IF NOT EXISTS {name} {schema[self.db.dialect]}'):
                    return False
        if not self._check_columns(cur):
            return False

        # data can be written without the views
        for name, query in self.views.items():
            kind = relations.get(name.upper())
            if kind is None:
                self._create(cur, name, f'CREATE VIEW {name} AS {query}')
            elif kind != 'view':
                logging.warning(f'SQL: table "{name}" already exists; the view for "{self.raw_table}" is not created')

        return True


    def _create(self, cur, name, sql):
        try:
            logging.debug(sql)
            cur.execute(sql)
            self.db.conn.commit()
            return True
        except Exception as e:
            self.db.conn.rollback()
            # another process might have just created it ("IF NOT EXISTS" is not enough for concurrent creation in PostgreSQL)
            if name.upper() in self.db.get_relations(cur):
                return True
            logging.error(f'SQL: unable to create "{name}": {e}')
            return False


    def _check_columns(self, cur):
        try:
            for name, columns in (
                (self.channels_table, 'channel_id, name, type'),
                (self.raw_table, f'channel_id, {self.time_column}, value, value_text')
            ):
                cur.execute(f'SELECT {columns} FROM {name} WHERE 1=0')
                cur.fetchall()
            return True
        except Exception as e:
            self.db.conn.rollback()
            logging.error(f'SQL: existing table "{name}" cannot be used for {type(self).__name__}: {e}')
            return False

        
    def write(self, cur, timestamp, tag, fields, values, update):
        if self.fallback_format is not None:
            return self.fallback_format.write(cur, timestamp, tag, fields, values, update)

        # Adding a new channel commits the transaction, therefore all the channels are resolved before writing any data.
        records = []
        for channel, value in zip(DataStore._channels(tag, fields), values):
            try:
                record = self._resolve(cur, channel, value)
            except Exception as e:
                logging.error(f'SQL Error: channel "{channel}": {e}')
                continue
            if record is not None:
                records.append(record)

        try:
            for channel_id, number, text in records:
                if update is True:
                    cur.execute(f'DELETE FROM {self.raw_table} WHERE channel_id={self.db.placeholder}', (channel_id,))
                sql = f'INSERT INTO {self.raw_table}(channel_id,{self.time_column},value,value_text) '
                sql += f'VALUES(%s,{self.time_value},%s,%s)' % (self.db.placeholder, timestamp, self.db.placeholder, self.db.placeholder)
                cur.execute(sql, (channel_id, number, text))
        except Exception as e:
            logging.error('SQL Error: %s' % str(e))
            if update is True:
                self.db.rollback()  # keep the existing data that has been deleted for this update

            
    def _resolve(self, cur, channel, value):
        '''
        - return value: tuple of (channel_id, number, text), or None if there is nothing to write
        - None is not recorded. NaN is recorded as a row with NULL, to indicate that there is no data at that time.
        '''
        if value is None:
            return None

        number, text = None, None
        if isinstance(value, numbers.Real) and not isinstance(value, bool):
            # inf/nan -> None: MySQL and SQLite cannot handle NaN, MySQL cannot handle inf
            number = float(value) if math.isfinite(value) else None
        elif isinstance(value, str):
            text = str(value)
        else:
            try:
                text = json.dumps(value)
            except:
                text = str(value)

        entry = self._find_channel(cur, channel)
        if entry is None:
            entry = self._add_channel(cur, channel, 'numeric' if text is None else self._identify_text_type(text))
        channel_id, datatype = entry
        
        if ((datatype == 'numeric') != (text is None)) and (channel not in self.warned_channels):
            self.warned_channels.add(channel)
            logging.warning(
                f'SQL: channel "{channel}" is registered as "{datatype}" in "{self.channels_table}", '
                f'but a {"numeric" if text is None else "text"} value is being written: {str(value)[:50]}'
            )
            
        return (channel_id, number, text)

    
    def _find_channel(self, cur, channel):
        if channel not in self.channel_table:
            cur.execute(f'SELECT channel_id,type FROM {self.channels_table} WHERE name={self.db.placeholder}', (channel,))
            rows = cur.fetchall()
            if len(rows) == 0:
                return None
            self.channel_table[channel] = (rows[0][0], rows[0][1])
            
        return self.channel_table[channel]

    
    def _add_channel(self, cur, channel, datatype):
        error = None
        try:
            sql = f'INSERT INTO {self.channels_table}(name,type) VALUES({self.db.placeholder},{self.db.placeholder})'
            cur.execute(sql, (channel, datatype))
            self.db.conn.commit()
        except Exception as e:
            # another process might have just added it
            self.db.conn.rollback()
            error = e

        entry = self._find_channel(cur, channel)
        if entry is None:
            raise error or RuntimeError('unable to add the channel')
        return entry


    # This must be consistent with Schema.identify_datatype() in app/server/sd_dataschema.py
    @staticmethod
    def _identify_text_type(text):
        text = text.strip()
        if not (len(text) > 2 and text[0] == '{' and text[-1] == '}'):
            return 'string'
        try:
            doc = json.loads(text)
        except Exception:
            return 'string'
        
        if 'counts' in doc:
            return 'histogram2d' if 'xbins' in doc else 'histogram'
        for key, datatype in (('y', 'graph'), ('table', 'table'), ('tree', 'tree'), ('mime', 'blob')):
            if key in doc:
                return datatype
        return 'json'


        
class DataStore_SQL(DataStore):
    # to be implemented in a subclass
    dialect = None
    placeholder = '?'
    def construct(self):
        return None # conn
    def default_table_format(self):
        return LongTableFormat()
    def get_table_list(self, cur):
        return []
    def get_relations(self, cur):
        # return { NAME (in upper case): 'table' | 'view' }
        return { name.upper(): 'table' for name in self.get_table_list(cur) }
    
    
    def __init__(self, db_url, table, table_format, lazy_construction=False):
        super().__init__()
        
        self.lazy_construction = lazy_construction
        
        self.table = None
        self.conn = None
        self.table_exists = None
        
        if (type(table) is not str) or not table.replace('_', '').isalnum():
            logging.error(f'SQL: bad table name {table}')
            return
        
        self.db_url = db_url
        self.table = table
        self.table_format = table_format if table_format is not None else self.default_table_format()
        self.table_format.bind(self, table)

        if self.lazy_construction:
            self.table_exists = False
            return
        
        self.conn = self.construct()
        if self.conn is None:
            return

        cur = self.conn.cursor()
        self.table_exists = self.table_format.is_table_ready(cur)


    def __del__(self):
        try:
            self.close()
        except:
            pass

        
    def close(self):
        if self.conn is not None:
            self.conn.close()
            self.conn = None
            logging.info('DB "%s" is disconnected.' % self.db_url)


    def rollback(self):
        try:
            self.conn.rollback()
        except Exception as e:
            # the transaction is not committed anyway, if the connection is lost
            logging.warning('SQL rollback(): %s' % str(e))

            
    def _write(self, values, tag=None, timestamp=None, update=False):
        if self.lazy_construction:
            self.lazy_construction = False
            self.conn = self.construct()
            if self.conn is None:
                self.table_exists = None
        
        super()._write(values, tag, timestamp, update)

        
    def _write_one(self, cur, timestamp, tag, fields, values, update):
        if self.table_exists is None:
            return

        # None is not recorded
        channels = fields if fields is not None else [ None ] * len(values)
        records = [ (channel, value) for channel, value in zip(channels, values) if value is not None ]
        if len(records) == 0:
            return
        values = [ value for channel, value in records ]
        if fields is not None:
            fields = [ channel for channel, value in records ]
        
        if self.table_exists is False:
            if (self.table is None) or (len(self.table)) == 0:
                return
            
            # No table -> update the table list
            self.table_exists = self.table_format.is_table_ready(cur)
                    
            if self.table_exists is False:
                # still no table -> create the table
                self.table_exists = self.table_format.create_table(cur, tag, fields, values)
            
                if self.table_exists is False:
                    # still no table -> give up
                    self.table_exists = None  # no further retrying
                    return

        self.table_format.write(cur, timestamp, tag, fields, values, update)

                    
        
class DataStore_SQLite(DataStore_SQL):
    dialect = 'sqlite'
    placeholder = '?'
    
    def __init__(self, db_url, table, table_format=None, wal=True):
        # WAL allows writing while other processes are reading; applied only when a new DB file is created
        self.wal = wal
        
        # lazy_construction is enabled so that the same thread is used for both connect() and write()
        super().__init__(db_url, table, table_format, lazy_construction=True)
        

    def another(self, table, table_format=None):
        if table_format is None:
            table_format = type(self.table_format)()
            
        return DataStore_SQLite(self.db_url, table, table_format, wal=self.wal)
        
        
    def construct(self):
        db_url = self.db_url
        if db_url.startswith('sqlite:///'):
            db_url = db_url[10:]
        if db_url.endswith('.db'):
            db_url = db_url[0:-3]
            
        import sqlite3
        db_file = '%s.db' % db_url
        is_new = not os.path.exists(db_file) or os.path.getsize(db_file) == 0
        if is_new:
            logging.info('DB file "%s" does not exist. Creating...' % db_file)
        self.conn = sqlite3.connect(db_file)
        if is_new and self.wal:
            self._enable_wal()
        
        logging.info(f'DB "{self.db_url}" is connected for table "{self.table}"')
        return self.conn


    def close(self):
        if self.conn is not None:
            # Move data from the "-wal" file to the DB file. SQLite does this by itself only when the last connection
            # is closed, therefore not if another process such as SlowDash is using the DB. No effect if not in the WAL mode.
            try:
                is_busy = self.conn.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone()[0]
                if is_busy:
                    logging.warning(f'SQLite: DB "{self.db_url}" is in use; some data remains in the "-wal" file')
            except Exception as e:
                logging.warning(f'SQLite: checkpoint failed for "{self.db_url}": {e}')
        super().close()

        
    def _enable_wal(self):
        import sqlite3
        try:
            try:
                self.conn.execute('PRAGMA journal_mode=WAL')
            except sqlite3.OperationalError:
                time.sleep(0.1)   # another process might be creating the same DB file
                self.conn.execute('PRAGMA journal_mode=WAL')
            mode = self.conn.execute('PRAGMA journal_mode').fetchone()[0]
        except Exception as e:
            mode = str(e)
        if mode.lower() != 'wal':
            logging.warning(f'SQLite: unable to use the WAL mode for "{self.db_url}": {mode}')

        
    def get_table_list(self, cur):
        try:
            cur.execute('select name from sqlite_master where type="table";')
        except Exception as e:
            logging.error('SQLite: unable to get table list: %s: %s' % (self.db_url, str(e)))
            return []
        
        return [ table_name[0] for table_name in cur.fetchall() ]

    
    def get_relations(self, cur):
        cur.execute("SELECT name,type FROM sqlite_master WHERE type IN ('table','view')")
        return { name.upper(): kind for name, kind in cur.fetchall() }

    
    def _open_transaction(self):
        if self.conn is None:
            return None
        cur = self.conn.cursor()
        #cur.execute('BEGIN TRANSACTION;')  # not necesssary for default SQLite setting
        return cur
        
    
    def _close_transaction(self, cur):
        try:
            self.conn.commit()
        except Exception as e:
            logging.error('SQLite commit(): %s' % str(e))
            self.rollback()
        finally:
            try:
                cur.close()
            except Exception as e:
                logging.warning('SQLite cursor close(): %s' % str(e))

    
    
class DataStore_PostgreSQL(DataStore_SQL):
    dialect = 'postgresql'
    placeholder = '%s'
        
    def __init__(self, db_url, table, table_format=None):
        super().__init__(db_url, table, table_format)

        
    def default_table_format(self):
        return LongTableFormat_DateTime_PostgreSQL()

    
    def another(self, table, table_format=None):
        if table_format is None:
            table_format = type(self.table_format)()
            
        return DataStore_PostgreSQL(self.db_url, table, table_format)
        
        
    def construct(self):
        db_url = self.db_url
        if not db_url.startswith('postgresql://'):
            db_url = 'postgresql://' + db_url
            
        logging.debug('connecting to %s...' % db_url)
        import psycopg2 as pg2
        for i in range(12):
            try:
                self.conn = pg2.connect(db_url)
                break
            except Exception as e:
                logging.warning(e)
                logging.warning('Unable to connect to the Db server. Retrying in 5 sec...')
                time.sleep(5)
        else:
            self.conn = None
            logging.error('Unable to connect to PostgreSQL')
            return

        logging.info(f'DB "{self.db_url}" is connected for table "{self.table}"')
        return self.conn

        
    def get_table_list(self, cur):
        try:
            cur.execute("select tablename from pg_tables where schemaname='public';")
            result = [ table_name[0] for table_name in cur.fetchall() ]
        except Exception as e:
            logging.error('PostgreSQL: unable to get table list: %s: %s' % (self.db_url, str(e)))
            result = []
        
        return result

    
    def get_relations(self, cur):
        # tables (including partitioned and foreign) and views that can be accessed without a schema name
        cur.execute('''
            SELECT relname, CASE WHEN relkind IN ('v','m') THEN 'view' ELSE 'table' END
            FROM pg_class WHERE relkind IN ('r','p','f','v','m') AND pg_table_is_visible(oid)
        ''')
        return { name.upper(): kind for name, kind in cur.fetchall() }
    

    def _open_transaction(self):
        if self.conn is None:
            return None
        return self.conn.cursor()
        
    
    def _close_transaction(self, cur):
        try:
            self.conn.commit()
        except Exception as e:
            logging.error('PostgreSQL commit(): %s' % str(e))
            self.rollback()
        finally:
            try:
                cur.close()
            except Exception as e:
                logging.warning('PostgreSQL cursor close(): %s' % str(e))


                
class DataStore_MySQL(DataStore_SQL):
    dialect = 'mysql'
    placeholder = '%s'
        
    def __init__(self, db_url, table, table_format=None):
        super().__init__(db_url, table, table_format)

        
    def default_table_format(self):
        #return LongTableFormat_DateTime_MySQL()   # this is faulty... see the comment in the class
        return LongTableFormat()

    
    def another(self, table, table_format=None):
        if table_format is None:
            table_format = type(self.table_format)()
            
        return DataStore_MySQL(self.db_url, table, table_format)
        
        
    def construct(self):
        db_url = self.db_url
        if not db_url.startswith('mysql://'):
            db_url = 'mysql://' + db_url

        parsed = urlparse(db_url)
        user = parsed.username
        password = parsed.password
        host = parsed.hostname
        port = parsed.port or 3306
        db = parsed.path.lstrip('/')
            
        #import pymysql as mysql
        import mysql.connector as mysql
        
        logging.debug('connecting to %s...' % db_url)
        for i in range(12):
            try:
                self.conn = mysql.connect(host=host, port=port, user=user, password=password, db=db)
                break
            except Exception as e:
                logging.warning(e)
                logging.warning('Unable to connect to the Db server. Retrying in 5 sec...')
                time.sleep(5)
        else:
            self.conn = None
            logging.error('Unable to connect to MySQL: %s' % db_url)
            return

        logging.info(f'DB "{self.db_url}" is connected for table "{self.table}"')
        return self.conn

        
    def get_table_list(self, cur):
        try:
            # views are included, except for those created by ChannelTableFormat
            relations = self.get_relations(cur)
            result = [
                name for name, kind in relations.items()
                if not (kind == 'view' and f'{name}_RAW' in relations and f'{name}_CHANNELS' in relations)
            ]
        except Exception as e:
            logging.error('MySQL: unable to get table list: %s: %s' % (self.db_url, str(e)))
            result = []
        
        return result

    
    def get_relations(self, cur):
        cur.execute("SHOW FULL TABLES")
        return { name.upper(): ('view' if 'VIEW' in kind.upper() else 'table') for name, kind in cur.fetchall() }
    

    def _open_transaction(self):
        if self.conn is None:
            return None
        return self.conn.cursor()
        
    
    def _close_transaction(self, cur):
        try:
            self.conn.commit()
        except Exception as e:
            logging.error('MySQL commit(): %s' % str(e))
            self.rollback()
        finally:
            try:
                cur.close()
            except Exception as e:
                logging.warning('MySQL cursor close(): %s' % str(e))
