"""施工区交接看板路由。

放在通用资源路由之前注册，使 /api/segment/workzones 等固定路径优先于
/api/{module} 动态匹配。状态流转仍全部落在 services/workzone.py。
"""
from __future__ import annotations

from fastapi import APIRouter

from app.schemas import ActionResult, EntryPayload
from app.services.workzone import WorkzoneService

router = APIRouter(prefix="/api/segment", tags=["施工区交接看板"])
service = WorkzoneService()


def _serve(call, *args, **kwargs) -> ActionResult:
    try:
        data = call(*args, **kwargs)
    except ValueError as exc:
        return ActionResult(ok=False, message=str(exc))
    return ActionResult(ok=True, message="操作成功", data=data)


@router.get("/workzones", response_model=dict)
def list_boards() -> dict:
    """全部施工区的交接看板。"""
    return {"items": service.list_boards()}


@router.post("/workzones", response_model=ActionResult)
def create_workzone(payload: EntryPayload) -> ActionResult:
    return _serve(service.create_workzone, payload.values)


@router.get("/workzones/{workzone_id}/board", response_model=dict)
def get_board(workzone_id: int) -> dict:
    try:
        return service.board(workzone_id)
    except ValueError as exc:
        return {"ok": False, "message": str(exc)}


@router.post("/workzones/{workzone_id}/releases", response_model=ActionResult)
def record_release(workzone_id: int, payload: EntryPayload) -> ActionResult:
    return _serve(service.record_release, workzone_id, payload.values)


@router.post("/workzones/{workzone_id}/claims", response_model=ActionResult)
def register_claim(workzone_id: int, payload: EntryPayload) -> ActionResult:
    return _serve(service.register_claim, workzone_id, payload.values,
                  auto_trim=payload.auto_trim)


@router.get("/claims", response_model=dict)
def list_claims() -> dict:
    """路段领办清单。"""
    from app.store import store
    from app.services.workzone import CLAIMS

    return {"items": [
        {k: v for k, v in row.items() if not k.startswith("_")}
        for row in store.rows(CLAIMS)
    ]}


@router.get("/dispatch", response_model=dict)
def dispatch_list() -> dict:
    """养护方案待派工清单（已放行范围不进入派工）。"""
    return service.dispatch_list()


@router.post("/repairs", response_model=ActionResult)
def register_repair(payload: EntryPayload) -> ActionResult:
    """工长从领办清单登记养护方案，实领桩号取自领办记录。"""
    return _serve(service.register_repair, payload.values)
