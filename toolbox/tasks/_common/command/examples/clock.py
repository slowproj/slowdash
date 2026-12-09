#! /bin/env python3

import time, datetime

while True:
    print(datetime.datetime.now().strftime('%a, %d %b %Y, %H:%M:%S'))
    time.sleep(1)
