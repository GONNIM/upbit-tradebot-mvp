# 읽기 전용: 주문 1건 조회가 왜 빈 값인지 예외 이름·상태 코드만 출력 (키·응답 본문 출력 안 함)
import os, sys
sys.path.insert(0, "/root/upbit-tradebot-mvp")
os.chdir("/root/upbit-tradebot-mvp")
import pyupbit
from pyupbit import request_api
print("pyupbit", getattr(pyupbit, "__version__", "?"))
from config import ACCESS, SECRET  # 엔진과 같은 출처
u = pyupbit.Upbit(ACCESS, SECRET)
uuid = "9b288608-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
data = {"uuid": uuid}
headers = u._request_headers(data)
import requests
r = requests.get("https://api.upbit.com/v1/order", headers=headers, params=data, timeout=10)
print("status", r.status_code)
try:
    j = r.json()
    if isinstance(j, dict) and "error" in j:
        print("error_name", j["error"].get("name"), "|", j["error"].get("message"))
    else:
        print("keys", sorted(j.keys())[:12] if isinstance(j, dict) else type(j).__name__)
        if isinstance(j, dict):
            print("state", j.get("state"), "trades", len(j.get("trades") or []))
except Exception as e:
    print("json_fail", type(e).__name__)
try:
    request_api._send_get_request("https://api.upbit.com/v1/order", headers=headers, data=data)
    print("pyupbit_path ok")
except Exception as e:
    print("pyupbit_path_exc", type(e).__name__, str(e)[:160])
