"""施工区交接看板领域服务。

围绕路段划分的封闭施工区，维护可交接给下一班的分段视图：

- 分段放行只改变本施工区、本方向的封闭范围，同桩号反向车道保持封闭；
- 领办只能命中「尚待处置」桩号，已放行/已有效领办的部分一律拒绝；
- 放行与领办在同一事务快照下校验，并发提交只有一份能领到重叠桩号；
- 有效领办同步进养护方案待派工清单，已放行范围不产生派工；
- 工长登记养护方案时从领办清单取得实领桩号，方案确认再次验证这些桩号。
"""
from __future__ import annotations

from typing import Any

from app.services import roadway
from app.services.repair import RepairService
from app.store import store

WORKZONES = "segment_workzone"
RELEASES = "segment_release"
CLAIMS = "segment_claim"
DISPATCH = "repair_dispatch"

DIRECTIONS = ("东行", "西行", "南行", "北行")
# 领办生命周期：有效 -> 复查员更正放行边界后可能失效，失效后不可再用于派工/方案。
CLAIM_ACTIVE = "有效"
CLAIM_STALE = "待更正"
DISPATCH_PENDING = "待派工"
DISPATCH_ASSIGNED = "已派工"
DISPATCH_STALE = "待更正"


class WorkzoneService:
    COLLECTIONS = (WORKZONES, RELEASES, CLAIMS, DISPATCH)

    def __init__(self):
        for name in self.COLLECTIONS:
            store.ensure_collection(name)

    # ------------------------------------------------------------------ 读取
    def _workzone_or_raise(self, workzone_id: int, data: dict[str, list]) -> dict[str, Any]:
        workzone = next(
            (row for row in data[WORKZONES] if row["id"] == workzone_id), None
        )
        if workzone is None:
            raise ValueError(f"施工区 {workzone_id} 不存在或已归档")
        return workzone

    def releases_of(self, workzone_code: str) -> list[dict[str, Any]]:
        return [
            row for row in store.rows(RELEASES)
            if row["施工区编号"] == workzone_code
        ]

    def claims_of(self, workzone_code: str) -> list[dict[str, Any]]:
        return [
            row for row in store.rows(CLAIMS)
            if row["施工区编号"] == workzone_code
        ]

    def active_claims(self, workzone_id: int, rows: list[dict[str, Any]] | None = None):
        workzone = store.find(WORKZONES, workzone_id)
        code = workzone["施工区编号"] if workzone else workzone_id
        rows = self.claims_of(code) if rows is None else rows
        return [
            row for row in rows
            if row["施工区编号"] == code and row["领办状态"] == CLAIM_ACTIVE
        ]

    def _remaining(
        self,
        workzone: dict[str, Any],
        data: dict[str, list],
    ) -> list[tuple[float, float]]:
        """封闭范围扣掉已放行和已有效领办后的尚待处置区间。"""
        code = workzone["施工区编号"]
        taken = [row["_range"] for row in data[RELEASES] if row["施工区编号"] == code]
        taken += [
            row["_range"] for row in data[CLAIMS]
            if row["施工区编号"] == code and row["领办状态"] == CLAIM_ACTIVE
        ]
        return roadway.subtract([workzone["_range"]], taken)

    def board(self, workzone_id: int) -> dict[str, Any]:
        """单个施工区的交接看板：放行段、已领段、尚待处置段与各自长度。"""
        workzone = store.find(WORKZONES, workzone_id)
        if workzone is None:
            raise ValueError(f"施工区 {workzone_id} 不存在或已归档")
        code = workzone["施工区编号"]
        releases = self.releases_of(code)
        claims = self.claims_of(code)
        release_rows = roadway.merge([row["_range"] for row in releases])
        active_rows = roadway.merge([
            row["_range"] for row in claims if row["领办状态"] == CLAIM_ACTIVE
        ])
        remaining = roadway.subtract([workzone["_range"]], release_rows + active_rows)
        total = workzone["封闭长度"]
        released_length = roadway.total_length(release_rows)
        claimed_length = roadway.total_length(active_rows)
        pending_length = roadway.total_length(remaining)
        return {
            "施工区": {k: v for k, v in workzone.items() if not k.startswith("_")},
            "封闭总长": total,
            "已放行长度": released_length,
            "已领办长度": claimed_length,
            "待领长度": pending_length,
            "长度守恒": round(released_length + claimed_length + pending_length, 3)
                          == round(total, 3),
            "放行段": [
                {"区间": roadway.format_interval(item), "长度": round(item[1] - item[0], 3)}
                for item in release_rows
            ],
            "已领线段": [
                {"区间": roadway.format_interval(item), "长度": round(item[1] - item[0], 3)}
                for item in active_rows
            ],
            "尚待处置段": [
                {"区间": roadway.format_interval(item), "长度": round(item[1] - item[0], 3)}
                for item in remaining
            ],
            "待更正领办": [
                {k: v for k, v in row.items() if not k.startswith("_")}
                for row in claims if row["领办状态"] == CLAIM_STALE
            ],
            "放行记录": [
                {k: v for k, v in row.items() if not k.startswith("_")} for row in releases
            ],
            "领办记录": [
                {k: v for k, v in row.items() if not k.startswith("_")} for row in claims
            ],
        }

    def list_boards(self) -> list[dict[str, Any]]:
        return [self.board(row["id"]) for row in store.rows(WORKZONES)]

    def dispatch_list(self) -> dict[str, Any]:
        """养护方案待派工清单：只收有效领办，失效（已放行覆盖）项移出待派。"""
        claims_by_id = {row["id"]: row for row in store.rows(CLAIMS)}
        items = []
        for dispatch in store.rows(DISPATCH):
            claim = claims_by_id.get(dispatch["领办编号"])
            item = {k: v for k, v in dispatch.items() if not k.startswith("_")}
            item["领办状态"] = claim["领办状态"] if claim else "领办不存在"
            item["实领桩号"] = claim["实领桩号"] if claim else ""
            items.append(item)
        return {
            "待派工": [item for item in items if item["派工状态"] == DISPATCH_PENDING],
            "已派工": [item for item in items if item["派工状态"] == DISPATCH_ASSIGNED],
            "待更正": [item for item in items if item["派工状态"] == DISPATCH_STALE],
            "items": items,
        }

    # ------------------------------------------------------------------ 写入
    def create_workzone(self, values: dict[str, Any]) -> dict[str, Any]:
        code = str(values.get("施工区编号") or "").strip()
        name = str(values.get("施工区名称") or "").strip()
        direction = str(values.get("方向") or "").strip()
        start_text = values.get("起点桩号")
        end_text = values.get("终点桩号")
        if not code:
            raise ValueError("缺少施工区编号")
        if direction not in DIRECTIONS:
            raise ValueError(f"方向「{direction}」不合法，应为 {'/'.join(DIRECTIONS)}")
        interval = roadway.parse_range(start_text, end_text)
        with store.edit_modules(WORKZONES) as rows:
            if any(row["施工区编号"] == code for row in rows):
                raise ValueError(f"施工区编号 {code} 已存在")
            # 同向封闭区间不允许正长度重叠；反向车道同桩号各自独立。
            for row in rows:
                if row["方向"] == direction and roadway.overlaps(row["_range"], interval):
                    raise ValueError(
                        f"与同向施工区 {row['施工区编号']} 的封闭范围 "
                        f"{roadway.format_interval(row['_range'])} 重叠"
                    )
            entry = {
                "id": max((int(row.get("id", 0)) for row in rows), default=0) + 1,
                "施工区编号": code,
                "施工区名称": name or code,
                "方向": direction,
                "起点桩号": roadway.format_stake(interval[0]),
                "终点桩号": roadway.format_stake(interval[1]),
                "封闭长度": round(interval[1] - interval[0], 3),
                "负责人": str(values.get("负责人") or "").strip(),
                "看板状态": "封闭中",
                "_range": interval,
            }
            rows.append(entry)
            return {k: v for k, v in entry.items() if not k.startswith("_")}

    def record_release(self, workzone_id: int, values: dict[str, Any]) -> dict[str, Any]:
        """复查员登记一次分段放行，并更正与领办冲突的放行边界。"""
        operator = str(values.get("复查员") or values.get("负责人") or "").strip()
        interval = roadway.parse_range(values.get("放行起点"), values.get("放行终点"))
        with store.edit_modules(WORKZONES, RELEASES, CLAIMS, DISPATCH) as data:
            workzone = self._workzone_or_raise(workzone_id, data)
            start, end = interval
            base_start, base_end = workzone["_range"]
            if start < base_start - roadway.EPSILON or end > base_end + roadway.EPSILON:
                raise ValueError(
                    f"放行范围必须落在施工区 {workzone['施工区编号']} 封闭范围 "
                    f"{roadway.format_interval(workzone['_range'])} 内"
                )
            if any(
                row["施工区编号"] == workzone["施工区编号"]
                and roadway.overlaps(row["_range"], interval)
                for row in data[RELEASES]
            ):
                raise ValueError("该范围已放行，不能重复登记放行")

            release = {
                "id": max((int(row.get("id", 0)) for row in data[RELEASES]), default=0) + 1,
                "施工区编号": workzone["施工区编号"],
                "方向": workzone["方向"],
                "放行起点": roadway.format_stake(start),
                "放行终点": roadway.format_stake(end),
                "放行长度": round(end - start, 3),
                "复查员": operator,
                "_range": (start, end),
            }
            data[RELEASES].append(release)

            # 放行边界覆盖到已领办桩号：对应领办与待派工项一并标记待更正，
            # 已放行的东行桩号不再允许安排新的封闭作业（领办只发剩余段）。
            stale_claim_ids = []
            for claim in data[CLAIMS]:
                if (
                    claim["施工区编号"] == workzone["施工区编号"]
                    and claim["领办状态"] == CLAIM_ACTIVE
                    and roadway.overlaps(claim["_range"], interval)
                ):
                    claim["领办状态"] = CLAIM_STALE
                    stale_claim_ids.append(claim["id"])
            for dispatch in data[DISPATCH]:
                if dispatch["领办编号"] in stale_claim_ids:
                    dispatch["派工状态"] = DISPATCH_STALE

            released = roadway.merge(
                [row["_range"] for row in data[RELEASES]
                 if row["施工区编号"] == workzone["施工区编号"]]
            )
            if released and released[0][0] <= base_start + roadway.EPSILON \
                    and released[-1][1] >= base_end - roadway.EPSILON:
                workzone["看板状态"] = "全部放行"
            else:
                workzone["看板状态"] = "分段放行"

            board = self.board(workzone_id)
            return {
                "放行": {k: v for k, v in release.items() if not k.startswith("_")},
                "更正领办编号": stale_claim_ids,
                "待领长度": board["待领长度"],
                "尚待处置段": board["尚待处置段"],
            }

    def register_claim(
        self,
        workzone_id: int,
        values: dict[str, Any],
        *,
        auto_trim: bool = False,
    ) -> dict[str, Any]:
        """工长领办一段尚待处置桩号。

        ``auto_trim=False``（默认，严格模式）：申请范围只要含已放行或已领办
        部分就整单退回，并回执当前可领范围供重新领取；
        ``auto_trim=True``：自动裁掉不可领部分，仅对实际仍待处置段发放领办。
        """
        foreman = str(values.get("工长") or values.get("负责人") or "").strip()
        if not foreman:
            raise ValueError("缺少领办工长")
        interval = roadway.parse_range(values.get("领办起点"), values.get("领办终点"))
        with store.edit_modules(WORKZONES, RELEASES, CLAIMS, DISPATCH) as data:
            workzone = self._workzone_or_raise(workzone_id, data)
            remaining = self._remaining(workzone, data)
            if not remaining:
                raise ValueError(
                    f"施工区 {workzone['施工区编号']} 已无尚待处置桩号，不能再领办"
                )
            claimable = roadway.subtract([interval], roadway.subtract([workzone["_range"]], remaining))
            claimable = roadway.merge(claimable)
            if not claimable:
                raise ValueError(
                    "申请范围全部已放行或已被领办；当前可领范围："
                    f"{roadway.format_intervals(remaining)}"
                )
            dropped = roadway.subtract([interval], claimable)
            if dropped and not auto_trim:
                raise ValueError(
                    "申请范围含已放行或已被领办的桩号，请重新领取；"
                    f"本次可领部分：{roadway.format_intervals(claimable)}；"
                    f"需退回部分：{roadway.format_intervals(dropped)}；"
                    f"当前全部可领范围：{roadway.format_intervals(remaining)}"
                )

            claim_id = max((int(row.get("id", 0)) for row in data[CLAIMS]), default=0) + 1
            claim = {
                "id": claim_id,
                "领办编号": f"CLM-{claim_id:04d}",
                "施工区编号": workzone["施工区编号"],
                "方向": workzone["方向"],
                "领办起点": roadway.format_stake(claimable[0][0]),
                "领办终点": roadway.format_stake(claimable[-1][1]),
                "实领桩号": roadway.format_intervals(claimable),
                "实领长度": roadway.total_length(claimable),
                "工长": foreman,
                "领办状态": CLAIM_ACTIVE,
                "_range": (claimable[0][0], claimable[-1][1]),
                "_intervals": claimable,
            }
            data[CLAIMS].append(claim)

            # 有效领办同步到养护方案待派工清单；已放行范围不会出现在这里。
            dispatch_id = max(
                (int(row.get("id", 0)) for row in data[DISPATCH]), default=0
            ) + 1
            dispatch = {
                "id": dispatch_id,
                "派工编号": f"DISP-{dispatch_id:04d}",
                "领办编号": claim_id,
                "施工区编号": workzone["施工区编号"],
                "方向": workzone["方向"],
                "实领桩号": claim["实领桩号"],
                "待派长度": claim["实领长度"],
                "工长": foreman,
                "派工状态": DISPATCH_PENDING,
                "关联方案编号": "",
                "_intervals": claimable,
            }
            data[DISPATCH].append(dispatch)

            board = self.board(workzone_id)
            return {
                "领办": {k: v for k, v in claim.items() if not k.startswith("_")},
                "派工": {k: v for k, v in dispatch.items() if not k.startswith("_")},
                "裁退范围": roadway.format_intervals(dropped),
                "待领长度": board["待领长度"],
                "尚待处置段": board["尚待处置段"],
            }

    def register_repair(self, values: dict[str, Any]) -> dict[str, Any]:
        """工长从领办清单登记养护方案：实领桩号直接取自有效领办。"""
        claim_code = str(values.get("领办编号") or "").strip()
        with store.edit_modules(WORKZONES, RELEASES, CLAIMS, DISPATCH, "repair") as data:
            claim = next(
                (row for row in data[CLAIMS] if row["领办编号"] == claim_code), None
            )
            if claim is None:
                raise ValueError(f"领办 {claim_code} 不存在")
            if claim["领办状态"] != CLAIM_ACTIVE:
                raise ValueError(
                    f"领办 {claim_code} 已因放行边界更正而失效，请重新领取后再登记方案"
                )
            dispatch = next(
                (row for row in data[DISPATCH]
                 if row["领办编号"] == claim["id"] and row["派工状态"] == DISPATCH_PENDING),
                None,
            )
            if dispatch is None:
                raise ValueError(f"领办 {claim_code} 已派工，不能重复登记养护方案")

            repair_values = {
                "方案编号": str(values.get("方案编号") or "").strip()
                            or f"REPA-FROM-{claim['领办编号']}",
                "病害类型": str(values.get("病害类型") or "").strip() or "封闭段养护",
                "处置措施": str(values.get("处置措施") or "").strip() or "待补充",
                "预估造价": values.get("预估造价", ""),
                "负责人": claim["工长"],
                "附注": str(values.get("附注") or "").strip(),
                "施工区编号": claim["施工区编号"],
                "实领桩号": claim["实领桩号"],
            }
            repair_service = RepairService()
            entry = repair_service.build_entry(data["repair"], repair_values)
            entry.update({
                "施工区编号": repair_values["施工区编号"],
                "实领桩号": repair_values["实领桩号"],
            })
            data["repair"].append(entry)
            dispatch["派工状态"] = DISPATCH_ASSIGNED
            dispatch["关联方案编号"] = entry["方案编号"]
            return {
                "方案": entry,
                "派工": {k: v for k, v in dispatch.items() if not k.startswith("_")},
            }

    def validate_repair_claims(self, repair_entry: dict[str, Any]) -> None:
        """方案确认前验证实领桩号：须仍被有效领办覆盖且未放行。"""
        stake_text = str(repair_entry.get("实领桩号") or "").strip()
        if not stake_text:
            return  # 通用养护方案不走施工区派工链路，不强制校验。
        workzone_code = str(repair_entry.get("施工区编号") or "").strip()
        workzone = next(
            (row for row in store.rows(WORKZONES) if row["施工区编号"] == workzone_code),
            None,
        )
        if workzone is None:
            raise ValueError(f"实领桩号关联的施工区 {workzone_code} 不存在")
        wanted = [
            roadway.parse_range_text(piece)
            for piece in stake_text.replace("，", "、").split("、")
            if piece.strip()
        ]
        releases = [
            row["_range"] for row in store.rows(RELEASES)
            if row["施工区编号"] == workzone_code
        ]
        active_claims = [
            row["_range"] for row in self.active_claims(workzone["id"])
        ]
        for interval in wanted:
            # 已放行范围是最硬的边界：放行段一律不得再安排封闭作业。
            if any(roadway.overlaps(interval, cut) for cut in releases):
                raise ValueError(
                    "实领桩号包含已放行范围，已放行段不能安排封闭作业："
                    f"{roadway.format_interval(interval)}"
                )
            covered = roadway.subtract([interval], roadway.subtract([interval], active_claims))
            if roadway.total_length(covered) < roadway.total_length([interval]) - 0.001:
                raise ValueError(
                    "实领桩号存在未被有效领办覆盖的部分："
                    f"{roadway.format_interval(interval)}，请从路段领办清单重新取得"
                )
