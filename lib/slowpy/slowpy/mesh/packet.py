# Created by Sanshiro Enomoto on 13 July 2026 #

import time, logging
from typing import Any

from .mesh import MeshPacket
from .. import DataElement
from ..store import DataStore
from ..basetypes import TimeSeries, DataElement


class DataPacket(MeshPacket):
    def __init__(self, values, tag=None, timestamp=None):
        '''
        Creates a SlowMesh packet for the "sd.data.>" topics.
        The arguments are the same as slowpy.store.DataStore.append().
        - Arguments:
            - values: one of the followings:
                - scalar value, which is a number, string, or data-element,
                - dict for pairs of a field-name and a scalar-value, or
                - time-series, an instance of slowpy.TimeSeries.
            - tag: tag for channels. The channel names are composed of the tag values and field names.
            - time: UNIX time-stamp, if None is given, the current time will be used. Not used if values are time-series.
        '''

        self.values = values
        self.tag = tag
        self.timestamp = timestamp

        self.topic_prefix = 'sd.data.store'


    def to_stream(self):
        self.to('sd.data.stream')
        return self
    
        
    def to_store(self):
        self.to('sd.data.store')
        return self

    
    def pack(self):
        '''
        - return value: tuple of (topic, headers, body)
        '''
            
        if isinstance(self.values, TimeSeries):
            if self.tag is None:
                logging.error(f'mesh.DataPacket: tag is required for time-series data type')
                return (None, None, None)

            t = [ self.values.start + t for t in self.values.t ]
            fields = self.values.fields
            values = self.values.values
            body = { self.tag: { 't': t } | { fields[i]: values[i] for i in range(len(fields)) } }
        else:    
            t = self.timestamp if self.timestamp is not None else time.time()
            if type(t) in [ int, float ] and t <= 0:
                t += time.time()
                
            if isinstance(self.values, DataElement):
                if self.tag is None:
                    logging.error(f'mesh.DataPacket: tag is required for DataElement data')
                    return (None, None, None)
                body = { self.tag: { 't':t ,'x': self.values.to_json() } }
            elif self.tag is not None:
                body = { self.tag: { 't':t ,'x': self.values } }
            elif type(self.values) is dict:
                body = { ch: { 't':t ,'x': x } for ch, x in self.values.items() }
            else:
                logging.error(f'mesh.DataPacket: unknown data type: {type(self.values)}')
                return (None, None, None)

        if self.tag is not None:
            topic = '.'.join([self.topic_prefix, self.tag])
        else:
            topic = '.'.join([self.topic_prefix, '_'])  # 'sd.data.*._' for multiple channels
            
        return (topic, {}, body)

            
    @classmethod
    def unpack(cls, headers, body):
        if not isinstance(body, dict):
            logging.error('mesh.DataPacket: received non-dict body')
            return MeshPacket()

        tag = None
        timestamp = None
        values = {}
        
        for ch, data in body.items():                
            t = data.get('t')
            if isinstance(t, list):
                if len(values) > 0:
                    logging.error('mesh.DataPacket: received badly formatted data: scalar and timeseries mixed')
                    continue  # skip only this data
                fields = [ str(key) for key in data.keys() if key != 't' ]
                values = TimeSeries(fields=fields, start=data.get('start', 0), length=data.get('length', None))
                values.t = t
                tag = ch
                values.values = [ data.get(field, None) for field in fields ]
                for v in values.values:
                    if len(v) != len(t):
                        logging.error('mesh.DataPacket: received badly formatted data: inconsistent field-data lengths')
                        
            elif isinstance(t, (int, float)):
                if isinstance(values, TimeSeries):
                    logging.error('mesh.DataPacket: received badly formatted data: scalar and timeseries mixed')
                    break
                if timestamp is None:
                    timestamp = t
                elif t is not None:
                    if abs(timestamp - t) > 1:
                        logging.error('mesh.DataPacket: received data with multiple distinct timestamps')
                values[ch] = data.get('x', None)
                
            else:
                logging.error(f'mesh.DataPacket: received data with a wrong time type: {type(t)}')

        if timestamp is None and not isinstance(values, TimeSeries):
            logging.error('mesh.DataPacket: received data without a timestamp')
            timestamp = time.time()

        return DataPacket(values, tag=tag, timestamp=timestamp)



class FormPacket(MeshPacket):
    def __init__(self, form:str, element:str, value):
        '''
        Creates a SlowMesh packet for the "sd.form.>" topics.
        - Arguments:
            - form: the name of the form
            - element: the name of the form element
            - value: the value of the form element
        '''

        self.form = form
        self.element = element
        self.value = value
        
        self.topic_prefix = 'sd.form'


    def pack(self):
        '''
        - return value: tuple of (topic, headers, body)
        '''

        topic = f'{self.topic_prefix}.{self.form}.{self.element}'
        headers = {}
        body = {
            'form': self.form,
            'element': self.element,
            'value': self.value,
        }
            
        return (topic, headers, body)

            
    @classmethod
    def unpack(cls, headers, body):
        if not isinstance(body, dict):
            logging.error('mesh.DataPacket: received non-dict body')
            return MeshPacket()

        return FormPacket(
            form = body.get('form', None),
            element = body.get('element', None),
            value = body.get('value', None)
        )


    def get(self, name:str, default):
        if name == self.element:
            return self.value
        else:
            return default
