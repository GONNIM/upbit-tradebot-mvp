"""
✅ 1204-01 F1 (2026-12-04): 주문 조회·취소를 주소(query string) 방식으로 보내는 감싸개.

까닭:
- 2026-12-01 부터 업비트가 조건을 요청 내용(body)에 실은 GET 을 403(HTML)으로 막는다.
  pyupbit get_order·cancel_order 는 GET/DELETE + body(data=) 로 보내고 예외를 삼켜 None 을 준다
  → OrderReconciler 가 체결 확정을 못 했다(계획 docs/plans/2026-12-04-order-lookup-fix/plan.md S1~S5).
- 업비트 문서(get-order)는 uuid 를 query 파라미터로 정한다. 같은 uuid 를 주소로 보내면 200.

동작:
- QueryUpbit(upbit).get_order(uuid) → GET  https://api.upbit.com/v1/order?uuid=...
- QueryUpbit(upbit).cancel_order(uuid) → DELETE https://api.upbit.com/v1/order?uuid=...
- 성공(200 + JSON dict)이면 그 dict, 그 밖의 모든 실패(403 HTML·JSON 오류 응답·시간 초과·네트워크 예외)는
  None + WARNING 1줄(HTTP 상태·업비트 error.name 만 — 키·토큰·응답 본문은 쓰지 않는다).
  None 은 지금 pyupbit 가 오류 때 주는 값과 같아 OrderReconciler._handle 의 기존 경로(대기 유지·재시도)를 탄다.
- 나머지 속성(get_balances 등)은 원래 pyupbit 객체로 넘긴다(__getattr__).

인증 머리는 core/trader.py `_build_auth_headers` 와 같은 방식(urlencode → unquote → SHA512 query_hash, JWT).
core/trader.py 를 import 하지 않는 까닭: 그 모듈은 import 때 logging.basicConfig·pyupbit 로거 설정 등
부수 효과가 있고 비공개 함수라, 같은 로직을 여기 따로 둔다(core/trader.py 는 고치지 않음).
"""
from __future__ import annotations

import hashlib as _hashlib
import logging
import uuid as _uuid
from typing import Any, Dict, Optional
from urllib.parse import urlencode as _urlencode, unquote as _unquote

import jwt as _jwt
import requests as _requests

logger = logging.getLogger(__name__)

UPBIT_ORDER_URL = "https://api.upbit.com/v1/order"
QUERY_HTTP_TIMEOUT = 10  # seconds — 계획 F1 시간 상한


def _keys():
    """config 에서 키를 그때그때 읽는다(시험이 바꿔 넣을 수 있게). 값은 어디에도 쓰지 않는다."""
    import config
    return config.ACCESS, config.SECRET


def build_query_auth_headers(params: Dict[str, Any]) -> Dict[str, str]:
    """core/trader.py _build_auth_headers 와 같은 방식 — query_hash 는 실제 보내는 주소 문자열의 SHA512."""
    access, secret = _keys()
    query = _unquote(_urlencode(params, doseq=True))
    query_hash = _hashlib.sha512(query.encode("utf-8")).hexdigest()
    token = _jwt.encode(
        {
            "access_key": access,
            "nonce": str(_uuid.uuid4()),
            "query_hash": query_hash,
            "query_hash_alg": "SHA512",
        },
        secret,
    )
    return {"Authorization": f"Bearer {token}"}


def _error_name(resp) -> Optional[str]:
    try:
        body = resp.json()
    except Exception:
        return None
    if isinstance(body, dict):
        err = body.get("error")
        if isinstance(err, dict):
            name = err.get("name")
            return str(name) if name is not None else None
    return None


def _request(method: str, uuid: str) -> Optional[Dict[str, Any]]:
    op = "get_order" if method == "GET" else "cancel_order"
    params = {"uuid": uuid}
    try:
        headers = build_query_auth_headers(params)
        resp = _requests.request(method, UPBIT_ORDER_URL, params=params, headers=headers,
                                 timeout=QUERY_HTTP_TIMEOUT)
    except Exception as e:
        logger.warning(f"[UPBIT-QUERY] {op} 실패 | uuid={uuid} status=None exception={type(e).__name__}")
        return None

    status = getattr(resp, "status_code", None)
    if status == 200:
        try:
            body = resp.json()
        except Exception:
            body = None
        if isinstance(body, dict) and "error" not in body:
            return body
        logger.warning(f"[UPBIT-QUERY] {op} 실패 | uuid={uuid} status={status} error=응답이 주문 정보 아님")
        return None

    logger.warning(f"[UPBIT-QUERY] {op} 실패 | uuid={uuid} status={status} error={_error_name(resp)}")
    return None


class QueryUpbit:
    """pyupbit.Upbit 감싸개 — get_order·cancel_order 만 주소 방식으로 바꾸고 나머지는 원래 객체로 넘긴다."""

    def __init__(self, upbit):
        self._upbit = upbit

    def get_order(self, uuid, *args, **kwargs) -> Optional[Dict[str, Any]]:
        return _request("GET", str(uuid))

    def cancel_order(self, uuid, *args, **kwargs) -> Optional[Dict[str, Any]]:
        return _request("DELETE", str(uuid))

    def __getattr__(self, name):
        # __init__ 전(복사·피클 등)에 _upbit 를 찾다 무한 재귀하지 않게
        if name == "_upbit":
            raise AttributeError(name)
        return getattr(self._upbit, name)
