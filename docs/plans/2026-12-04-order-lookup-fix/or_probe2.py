import os, sys
sys.path.insert(0, "/root/upbit-tradebot-mvp"); os.chdir("/root/upbit-tradebot-mvp")
import pyupbit, requests
from config import ACCESS, SECRET
u = pyupbit.Upbit(ACCESS, SECRET)
data = {"uuid": "9b288608-xxxx-xxxx-xxxx-xxxxxxxxxxxx"}
r = requests.get("https://api.upbit.com/v1/order", headers=u._request_headers(data), data=data, timeout=10)
print("body_as_form status", r.status_code, "len", len(r.content), "ctype", r.headers.get("content-type"))
