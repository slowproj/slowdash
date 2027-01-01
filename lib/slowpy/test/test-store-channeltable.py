
import time
from slowpy import Histogram
from slowpy.control import RandomWalkDevice
from slowpy.store import DataStore_SQLite, ChannelTableFormat

# This creates tables "slowdata_raw" and "slowdata_channels", and views "slowdata", "slowdata_numeric", and "slowdata_text".
# In slowdash.yaml, use the views:
#   time_series:
#     schema: slowdata_numeric[channel]@timestamp(unix)=value
#   object:
#     schema: slowdata_text[channel]@timestamp(unix)=value
datastore = DataStore_SQLite('sqlite:///NewSlowStore.db', table="slowdata", table_format=ChannelTableFormat())
device = RandomWalkDevice(n=4)
histogram = Histogram(nbins=20, range_min=-10, range_max=10)


while True:
    records = { 'ch%01d'%ch: device.read(ch) for ch in range(4) }
    records['status'] = 'HIGH' if records['ch0'] > 0 else 'LOW'
    print(records)
    
    datastore.append(records)
    
    # numbers, strings, and objects can be stored in the same table
    histogram.fill(records['ch0'])
    datastore.update(histogram, tag="ch0_hist")
    
    time.sleep(1)
