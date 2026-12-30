#!/usr/bin/env python3
from pathlib import Path
import ast, hashlib, re, shutil, subprocess, sys

if len(sys.argv) != 2:
    raise SystemExit("Usage: patch-client-options.py PACKAGE_DIR")

package_dir = Path(sys.argv[1]).resolve()
backend_path = package_dir / "payload/xray-reseller/backend/main.py"
frontend_path = package_dir / "payload/xray-reseller/frontend/app.js"
manifest_path = package_dir / "SHA256SUMS.txt"
for path in (backend_path, frontend_path, manifest_path):
    if not path.is_file():
        raise SystemExit("Required package file is missing: " + str(path))

backend = backend_path.read_text(encoding="utf-8")
frontend = frontend_path.read_text(encoding="utf-8")

def rep(text, old, new, label):
    if old in text:
        return text.replace(old, new, 1)
    if new in text:
        return text
    raise SystemExit("Expected code block not found: " + label)

backend = rep(backend,
'''                inbound_remark TEXT NOT NULL,
                quota_gb INTEGER NOT NULL CHECK(quota_gb > 0),
                sub_id TEXT NOT NULL DEFAULT '',
''',
'''                inbound_remark TEXT NOT NULL,
                quota_gb INTEGER NOT NULL CHECK(quota_gb > 0),
                inbound_ids_json TEXT NOT NULL DEFAULT '[]',
                flow TEXT NOT NULL DEFAULT '',
                sub_id TEXT NOT NULL DEFAULT '',
''', "managed_clients schema")

backend = rep(backend,
'''        if "expiry_time" not in existing:
            con.execute("ALTER TABLE managed_clients ADD COLUMN expiry_time INTEGER NOT NULL DEFAULT 0")
        con.execute("INSERT OR IGNORE INTO settings(key,value) VALUES('quota_pool_gb','10000')")
''',
'''        if "expiry_time" not in existing:
            con.execute("ALTER TABLE managed_clients ADD COLUMN expiry_time INTEGER NOT NULL DEFAULT 0")
        if "inbound_ids_json" not in existing:
            con.execute("ALTER TABLE managed_clients ADD COLUMN inbound_ids_json TEXT NOT NULL DEFAULT '[]'")
            con.execute("UPDATE managed_clients SET inbound_ids_json='[' || inbound_id || ']'")
        if "flow" not in existing:
            con.execute("ALTER TABLE managed_clients ADD COLUMN flow TEXT NOT NULL DEFAULT ''")
        con.execute("INSERT OR IGNORE INTO settings(key,value) VALUES('quota_pool_gb','10000')")
''', "database migration")

backend = rep(backend,
'''            entry = by_email.setdefault(email, {
                "email": client["email"], "enable": client.get("enable", True),
                "subId": client.get("subId", ""), "expiryTime": int(client.get("expiryTime") or 0),
                "totalGB": int(client.get("totalGB") or 0), "traffic": {"up": 0, "down": 0},
                "lastOnline": 0
            })
            # Our panel creates each managed client on one inbound. Summing
''',
'''            entry = by_email.setdefault(email, {
                "email": client["email"], "enable": client.get("enable", True),
                "subId": client.get("subId", ""), "expiryTime": int(client.get("expiryTime") or 0),
                "totalGB": int(client.get("totalGB") or 0), "traffic": {"up": 0, "down": 0},
                "lastOnline": 0, "inbound_ids": [], "inbound_remarks": [],
                "flow": str(client.get("flow") or "")
            })
            remote_inbound_id = int(inbound.get("id") or 0)
            if remote_inbound_id > 0 and remote_inbound_id not in entry["inbound_ids"]:
                entry["inbound_ids"].append(remote_inbound_id)
                remote_remark = str(inbound.get("remark") or inbound.get("tag") or f"Inbound {remote_inbound_id}")
                entry["inbound_remarks"].append(remote_remark)
            if client.get("flow"):
                entry["flow"] = str(client.get("flow"))
            # Our panel creates each managed client on one inbound. Summing
''', "remote inbound membership")

backend = rep(backend,
'''            # Our panel creates each managed client on one inbound. Summing
            # counters also handles clients later attached to multiple inbounds.
            entry["traffic"]["up"] += int(stat.get("up") or 0)
            entry["traffic"]["down"] += int(stat.get("down") or 0)
''',
'''            # Multi-inbound clients share one cumulative traffic record.
            # The same counters may appear on each attached inbound; use max
            # to avoid counting the shared traffic multiple times.
            entry["traffic"]["up"] = max(entry["traffic"]["up"], int(stat.get("up") or 0))
            entry["traffic"]["down"] = max(entry["traffic"]["down"], int(stat.get("down") or 0))
''', "shared multi-inbound traffic aggregation")

backend = rep(backend,
'''                if remote_quota_gb != int(row["quota_gb"]):
                    _sync_logger.info(
                        "Synchronized remote quota for %s: %s GB -> %s GB",
                        row["email"], row["quota_gb"], remote_quota_gb
                    )

                con.execute(
                    "UPDATE managed_clients SET quota_gb=?, used_bytes=?, remote_enabled=?, sub_id=?, expiry_time=?, status=?, updated_at=? WHERE id=?",
                    (remote_quota_gb, used, int(enabled), sub_id, expiry, status, now_iso(), row["id"]),
                )
''',
'''                if remote_quota_gb != int(row["quota_gb"]):
                    _sync_logger.info(
                        "Synchronized remote quota for %s: %s GB -> %s GB",
                        row["email"], row["quota_gb"], remote_quota_gb
                    )

                remote_ids = item.get("inbound_ids") or [int(row["inbound_id"])]
                remote_ids = list(dict.fromkeys(int(value) for value in remote_ids if int(value) > 0))
                if not remote_ids:
                    remote_ids = [int(row["inbound_id"])]
                remote_remarks = item.get("inbound_remarks") or []
                inbound_remark = " / ".join(str(value) for value in remote_remarks if value) or row["inbound_remark"]
                remote_flow = str(item.get("flow") or "")

                con.execute(
                    "UPDATE managed_clients SET quota_gb=?, used_bytes=?, remote_enabled=?, sub_id=?, expiry_time=?, status=?, inbound_ids_json=?, inbound_remark=?, flow=?, updated_at=? WHERE id=?",
                    (remote_quota_gb, used, int(enabled), sub_id, expiry, status, json.dumps(remote_ids, separators=(",", ":")), inbound_remark, remote_flow, now_iso(), row["id"]),
                )
''', "managed-client synchronization")

backend = rep(backend,
'''                status = "expired" if expiry and expiry <= int(datetime.now(timezone.utc).timestamp() * 1000) else "active"
''',
'''                status = "expired" if expiry > 0 and expiry <= int(datetime.now(timezone.utc).timestamp() * 1000) else "active"
''', "delayed-start status handling")

backend = rep(backend,
'''class ClientCreate(BaseModel):
    label: str = Field(min_length=2, max_length=48, pattern=r"^[A-Za-z0-9_.-]+$")
    inbound_id: int = Field(gt=0)
    quota_gb: int = Field(ge=1, le=100000)
    expiry_at: str | None = Field(default=None, max_length=40)
''',
'''class ClientCreate(BaseModel):
    label: str = Field(min_length=2, max_length=48, pattern=r"^[A-Za-z0-9_.-]+$")
    inbound_ids: list[int] = Field(default_factory=list, max_length=32)
    inbound_id: int | None = Field(default=None, gt=0)  # legacy single-inbound clients
    quota_gb: int = Field(ge=1, le=100000)
    duration_days: int = Field(default=0, ge=0, le=36500)
    start_after_first_use: bool = False
    flow: str = Field(default="", max_length=80)
    expiry_at: str | None = Field(default=None, max_length=40)  # legacy absolute expiry


class ClientBulkCreate(BaseModel):
    prefix: str = Field(min_length=2, max_length=47, pattern=r"^[A-Za-z0-9_.-]+$")
    quantity: int = Field(ge=2, le=50)
    inbound_ids: list[int] = Field(default_factory=list, max_length=32)
    quota_gb: int = Field(ge=1, le=100000)
    duration_days: int = Field(default=0, ge=0, le=36500)
    start_after_first_use: bool = False
    flow: str = Field(default="", max_length=80)
''', "ClientCreate model")

backend = rep(backend,
'''    for row in rows:
        item = remote.get(row["email"].lower())
        out.append({
            "id": row["id"], "email": row["email"], "label": row["client_label"],
            "inbound_id": row["inbound_id"], "inbound_remark": row["inbound_remark"],
''',
'''    for row in rows:
        item = remote.get(row["email"].lower())
        try:
            inbound_ids = [int(value) for value in json.loads(row["inbound_ids_json"] or "[]") if int(value) > 0]
        except (TypeError, ValueError, json.JSONDecodeError):
            inbound_ids = []
        if not inbound_ids:
            inbound_ids = [int(row["inbound_id"])]
        out.append({
            "id": row["id"], "email": row["email"], "label": row["client_label"],
            "inbound_id": row["inbound_id"], "inbound_ids": inbound_ids,
            "inbound_remark": row["inbound_remark"], "flow": row["flow"],
''', "client list response")

start = backend.find('@app.post("/api/clients")')
end = backend.find('@app.patch("/api/clients/{client_id}/quota")', start)
if start < 0 or end < 0:
    raise SystemExit("Could not locate create-client endpoint.")
new_endpoint = '''@app.post("/api/clients")
async def create_client(payload: ClientCreate, user: dict[str, Any] = Depends(current_user)):
    if user["role"] != "reseller":
        raise HTTPException(403, "ساخت کاربر فقط از حساب نماینده انجام می‌شود.")
    await sync_managed_clients()
    license_status = await require_active_license()
    max_users = int(license_status["max_users"])

    inbound_ids = payload.inbound_ids or ([payload.inbound_id] if payload.inbound_id else [])
    if not inbound_ids or len(inbound_ids) > 32 or any(value <= 0 for value in inbound_ids):
        raise HTTPException(400, "حداقل یک و حداکثر ۳۲ Inbound معتبر انتخاب کنید.")
    if len(set(inbound_ids)) != len(inbound_ids):
        raise HTTPException(400, "یک Inbound را بیش از یک بار انتخاب نکنید.")

    inbounds = await remote_request("GET", "inbounds/list")
    if not isinstance(inbounds, list):
        raise HTTPException(502, "فهرست Inboundهای سرور اصلی معتبر نیست.")
    inbound_by_id = {
        int(item.get("id")): item
        for item in inbounds if isinstance(item, dict) and item.get("id") is not None
    }
    selected_items = [inbound_by_id.get(inbound_id) for inbound_id in inbound_ids]
    if any(item is None for item in selected_items):
        raise HTTPException(400, "یکی از Inboundهای انتخاب‌شده در سرور اصلی پیدا نشد.")

    with db() as con:
        allowed = get_allowed_inbound_ids(con, inbounds)
    if any(inbound_id not in allowed for inbound_id in inbound_ids):
        raise HTTPException(403, "یکی از Inboundهای انتخاب‌شده توسط مدیر کل برای نمایندگان مجاز نشده است.")

    flow = payload.flow.strip()
    allowed_flows = {"", "xtls-rprx-vision", "xtls-rprx-vision-udp443"}
    if flow not in allowed_flows:
        raise HTTPException(400, "مقدار Flow انتخاب‌شده پشتیبانی نمی‌شود.")
    if flow and any(str(item.get("protocol") or "").lower() != "vless" for item in selected_items):
        raise HTTPException(400, "Flow فقط برای Inboundهای VLESS قابل انتخاب است.")

    if payload.duration_days > 0 and payload.expiry_at:
        raise HTTPException(400, "مدت اعتبار را با تاریخ انقضای قدیمی هم‌زمان ارسال نکنید.")
    if payload.duration_days > 0:
        duration_ms = payload.duration_days * 86400000
        if payload.start_after_first_use:
            expiry_ms = -duration_ms
        else:
            expiry_ms = int(datetime.now(timezone.utc).timestamp() * 1000) + duration_ms
    else:
        expiry_ms = parse_expiry_ms(payload.expiry_at) if payload.expiry_at else 0

    sub_id = secrets.token_urlsafe(18).replace("-", "").replace("_", "")[:24]
    first_inbound_id = inbound_ids[0]
    inbound_remarks = [
        str(item.get("remark") or item.get("tag") or f"Inbound {inbound_id}")
        for inbound_id, item in zip(inbound_ids, selected_items)
    ]
    combined_remark = " / ".join(inbound_remarks)

    with db() as con:
        con.execute("BEGIN IMMEDIATE")
        installed_users = int(con.execute(
            "SELECT COUNT(*) FROM managed_clients WHERE status<>'missing'"
        ).fetchone()[0])
        if installed_users >= max_users:
            con.rollback()
            raise HTTPException(403, f"سقف لایسنس شما {max_users} کاربر است و اکنون {installed_users} کاربر ثبت‌شده دارید. برای ساخت کاربر جدید، ابتدا یک کاربر را حذف کنید یا ظرفیت لایسنس را افزایش دهید.")
        reseller = con.execute(
            "SELECT * FROM users WHERE id=? AND role='reseller' AND active=1",
            (user["id"],),
        ).fetchone()
        allocated = reseller_allocated(con, user["id"])
        if not reseller or allocated + payload.quota_gb > reseller["quota_gb"]:
            con.rollback()
            raise HTTPException(400, f"سهمیه کافی نیست. سهمیه آزاد شما {max((reseller['quota_gb'] if reseller else 0)-allocated,0)} گیگابایت است.")
        slug = re.sub(r"[^A-Za-z0-9_.-]", "_", payload.label).strip("._-") or "client"
        email = f"r{user['id']}_{slug[:32]}_{uuid.uuid4().hex[:6]}"
        cur = con.execute(
            "INSERT INTO managed_clients(reseller_id,email,client_label,inbound_id,inbound_remark,quota_gb,inbound_ids_json,flow,sub_id,expiry_time,status,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?, 'creating',?,?)",
            (
                user["id"], email, payload.label, first_inbound_id, combined_remark,
                payload.quota_gb, json.dumps(inbound_ids, separators=(",", ":")),
                flow, sub_id, expiry_ms, now_iso(), now_iso(),
            ),
        )
        local_id = cur.lastrowid
        con.commit()

    client_data = {
        "email": email, "subId": sub_id, "totalGB": payload.quota_gb * GB,
        "expiryTime": expiry_ms, "tgId": 0, "limitIp": 0, "limitHwid": 0,
        "enable": True,
        "comment": f"Created by Xray Reseller ({user['username']})",
    }
    if flow:
        client_data["flow"] = flow
    body = {"client": client_data, "inboundIds": inbound_ids}
    try:
        await remote_request("POST", "clients/add", json_body=body)
    except HTTPException as exc:
        # Do not free reserved quota on timeout: the remote operation may have completed.
        with db() as con:
            if exc.status_code in (400, 401, 403, 404, 409):
                con.execute("DELETE FROM managed_clients WHERE id=?", (local_id,))
            else:
                con.execute(
                    "UPDATE managed_clients SET status='needs_review',updated_at=? WHERE id=?",
                    (now_iso(), local_id),
                )
            con.commit()
        raise

    with db() as con:
        con.execute("UPDATE managed_clients SET status='active',updated_at=? WHERE id=?", (now_iso(), local_id))
        con.commit()
    add_audit(
        user["id"], "client_created", email,
        f"{payload.quota_gb} GB / inbounds {','.join(map(str, inbound_ids))}; duration={payload.duration_days}d; delayed_start={payload.start_after_first_use}; flow={flow or 'none'}",
    )
    return {
        "success": True, "message": "کاربر با موفقیت در سرور اصلی ایجاد شد.",
        "email": email, "quota_gb": payload.quota_gb, "inbound_ids": inbound_ids,
        "duration_days": payload.duration_days,
        "start_after_first_use": payload.start_after_first_use,
        "flow": flow, "subscription_url": get_subscription_url(sub_id),
    }


'''
bulk_endpoint = '''@app.post("/api/clients/bulk")
async def create_clients_bulk(payload: ClientBulkCreate, user: dict[str, Any] = Depends(current_user)):
    if user["role"] != "reseller":
        raise HTTPException(403, "ساخت کاربر فقط از حساب نماینده انجام می‌شود.")

    suffix_width = len(str(payload.quantity))
    created_users: list[dict[str, Any]] = []
    failure: dict[str, Any] | None = None

    # Reuse the normal, fully validated create flow for each generated label.
    # This preserves per-user license, quota, inbound and remote error checks.
    for index in range(1, payload.quantity + 1):
        label = f"{payload.prefix}{index:0{suffix_width}d}"
        try:
            result = await create_client(
                ClientCreate(
                    label=label,
                    inbound_ids=payload.inbound_ids,
                    quota_gb=payload.quota_gb,
                    duration_days=payload.duration_days,
                    start_after_first_use=payload.start_after_first_use,
                    flow=payload.flow,
                ),
                user,
            )
            created_users.append({
                "label": label,
                "email": result.get("email", ""),
                "subscription_url": result.get("subscription_url", ""),
            })
        except HTTPException as exc:
            failure = {
                "label": label,
                "status_code": exc.status_code,
                "message": str(exc.detail),
            }
            break

    return {
        "success": len(created_users) == payload.quantity,
        "requested": payload.quantity,
        "created": len(created_users),
        "failed_label": failure["label"] if failure else "",
        "error": failure["message"] if failure else "",
        "users": created_users,
    }


'''
backend = backend[:start] + new_endpoint + bulk_endpoint + backend[end:]

delete_anchor = backend.find('@app.get("/api/resellers")')
delete_route = backend.find('@app.delete("/api/clients/{client_id}")')
if delete_anchor < 0 or delete_route < 0 or delete_route >= delete_anchor:
    raise SystemExit("Could not locate the existing single-client delete route.")

bulk_delete_endpoint = '''@app.post("/api/clients/bulk-delete")
async def delete_clients_bulk(payload: dict[str, Any], user: dict[str, Any] = Depends(current_user)):
    raw_ids = payload.get("client_ids")
    if not isinstance(raw_ids, list) or not raw_ids:
        raise HTTPException(400, "حداقل یک کاربر برای حذف انتخاب کنید.")
    if len(raw_ids) > 50:
        raise HTTPException(400, "در هر عملیات حداکثر ۵۰ کاربر را می‌توانید حذف کنید.")

    client_ids: list[int] = []
    for value in raw_ids:
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise HTTPException(400, "فهرست شناسه کاربران نامعتبر است.")
        if value in client_ids:
            raise HTTPException(400, "شناسه کاربر تکراری در فهرست وجود دارد.")
        client_ids.append(value)

    deleted_ids: list[int] = []
    failures: list[dict[str, Any]] = []
    for client_id in client_ids:
        try:
            # Reuse the existing delete path: it confirms remote deletion
            # before removing the local record and releasing reserved quota.
            await delete_client(client_id, user)
            deleted_ids.append(client_id)
        except HTTPException as exc:
            failures.append({
                "client_id": client_id,
                "status_code": exc.status_code,
                "message": str(exc.detail),
            })
        except Exception:
            failures.append({
                "client_id": client_id,
                "status_code": 500,
                "message": "خطای غیرمنتظره در حذف این کاربر؛ اطلاعات آن برای بررسی حفظ شد.",
            })

    return {
        "success": len(deleted_ids) == len(client_ids),
        "requested": len(client_ids),
        "deleted": len(deleted_ids),
        "deleted_ids": deleted_ids,
        "failed": failures,
        "message": f"{len(deleted_ids)} کاربر از {len(client_ids)} کاربر با موفقیت حذف شد.",
    }


'''
backend = backend[:delete_anchor] + bulk_delete_endpoint + backend[delete_anchor:]

expiry_old = "  const expiry=c.expiry_time?esc(new Date(c.expiry_time).toLocaleString('fa-IR')):'بدون انقضا';"
expiry_new = "  const expiry=Number(c.expiry_time)<0?'شروع پس از اولین استفاده · '+Math.round(Math.abs(Number(c.expiry_time))/86400000)+' روز':c.expiry_time?esc(new Date(c.expiry_time).toLocaleString('fa-IR')):'بدون انقضا';"
frontend = rep(frontend, expiry_old, expiry_new, "delayed-start expiry display")

dollar = chr(36)
inbound_id_old = dollar + "{fmt(c.inbound_id)}"
inbound_id_new = dollar + "{(c.inbound_ids||[c.inbound_id]).map(fmt).join(', ')}"
if inbound_id_old in frontend:
    frontend = frontend.replace(inbound_id_old, inbound_id_new, 1)
elif inbound_id_new not in frontend:
    raise SystemExit("Could not find inbound ID display expression.")

start = frontend.find("function openCreateClient(inbounds){")
end = frontend.find("async function openShare(id){", start)
if start < 0 or end < 0:
    raise SystemExit("Could not find frontend create-client form.")
new_form = r'''function openCreateClient(inbounds){
  if(!inbounds.length){toast('در حال حاضر هیچ Inbound مجازی برای شما فعال نشده است.','error');return;}
  const defaultInbound=inbounds.find(i=>String(i.remark).toLowerCase()==='in-2052-tcp')||inbounds[0];
  const options=inbounds.map(i=>'<label style="display:flex;align-items:center;gap:9px;padding:7px 4px;font-size:13px;border-bottom:1px solid #edf1f6"><input type="checkbox" name="inbound_ids" value="'+i.id+'" '+(defaultInbound&&i.id===defaultInbound.id?'checked':'')+' /><span><b>'+esc(i.remark)+'</b><span class="mini"> · '+esc(i.protocol)+' · '+esc(i.port)+' · ID '+fmt(i.id)+'</span></span></label>').join('');
  const back=document.createElement('div');back.className='modal-back';
  back.innerHTML='<form class="modal" id="create-client-form">'+
    '<h3>ساخت تکی یا بالک کاربران Xray</h3>'+
    '<div class="notice">برای ساخت یک کاربر تعداد را ۱ بگذارید. برای بالک، پیشوند و تعداد را وارد کنید؛ نام‌ها به‌صورت خودکار شماره‌گذاری می‌شوند. تنظیمات برای همه کاربران یکسان است. حجم سهمیه برای هر کاربر جداگانه محاسبه می‌شود.</div>'+
    '<div class="form-grid" style="margin-top:12px">'+
    '<div class="field"><label>پیشوند شناسه کاربر</label><input name="label" required minlength="2" maxlength="48" pattern="[A-Za-z0-9_.-]+" placeholder="customer" /></div>'+
    '<div class="field"><label>تعداد کاربران</label><input name="quantity" type="number" min="1" max="50" step="1" value="1" required /><span class="mini">حداکثر ۵۰ کاربر در هر عملیات؛ نمونه: customer01، customer02</span></div></div>'+
    '<div class="field" style="margin-top:12px"><label>Inboundها (امکان انتخاب هم‌زمان چند مورد)</label><div style="border:1px solid #dce3ed;border-radius:9px;padding:8px;max-height:190px;overflow:auto">'+options+'</div></div>'+
    '<div class="form-grid" style="margin-top:12px">'+
    '<div class="field"><label>حجم سرویس (GB)</label><input name="quota_gb" type="number" min="1" max="100000" step="1" required value="5" /></div>'+
    '<div class="field"><label>Duration (days)</label><input name="duration_days" type="number" min="0" max="36500" step="1" value="0" /><span class="mini">۰ یعنی بدون محدودیت زمانی</span></div></div>'+
    '<label style="display:flex;align-items:center;gap:10px;margin-top:12px;font-size:13px"><input type="checkbox" name="start_after_first_use" checked /> Start After First Use (شروع اعتبار پس از اولین استفاده)</label>'+
    '<div class="field" style="margin-top:14px"><label>Flow</label><select name="flow"><option value="">None</option><option value="xtls-rprx-vision">xtls-rprx-vision</option><option value="xtls-rprx-vision-udp443">xtls-rprx-vision-udp443</option></select><span class="mini">Flow فقط برای Inboundهای VLESS قابل استفاده است.</span></div>'+
    '<p class="hint">اگر Start After First Use فعال باشد، مدت اعتبار پس از اولین ترافیک واقعی شروع می‌شود. در غیر این صورت، از زمان ساخت کاربر محاسبه می‌شود.</p>'+
    '<div class="modal-foot"><button class="btn btn-primary" type="submit">ساخت کاربر در سرور</button><button class="btn btn-ghost" type="button" id="cancel-modal">انصراف</button></div><div id="modal-message"></div></form>';
  document.body.appendChild(back);
  let bulkRunning=false;
  const cancelModal=back.querySelector('#cancel-modal');
  cancelModal.onclick=()=>{if(!bulkRunning)back.remove();};
  back.addEventListener('click',e=>{if(e.target===back&&!bulkRunning)back.remove();});
  const form=back.querySelector('#create-client-form');
  const flowSelect=form.elements.flow;
  const inboundChecks=[...form.querySelectorAll('input[name="inbound_ids"]')];
  const refreshFlowAvailability=()=>{
    const selected=inboundChecks.filter(check=>check.checked);
    const allVless=selected.length>0&&selected.every(check=>{
      const inbound=inbounds.find(item=>Number(item.id)===Number(check.value));
      return String(inbound?.protocol||'').toLowerCase()==='vless';
    });
    flowSelect.disabled=!allVless;
    if(!allVless)flowSelect.value='';
  };
  inboundChecks.forEach(check=>check.addEventListener('change',refreshFlowAvailability));
  refreshFlowAvailability();
  form.addEventListener('submit',async e=>{
    e.preventDefault();
    const f=new FormData(form);
    const inboundIds=[...form.querySelectorAll('input[name="inbound_ids"]:checked')].map(x=>Number(x.value));
    if(!inboundIds.length){back.querySelector('#modal-message').innerHTML='<div class="notice error">حداقل یک Inbound انتخاب کنید.</div>';return;}
    const baseLabel=String(f.get('label')||'').trim();
    const quantity=Number(f.get('quantity')||1);
    const durationDays=Number(f.get('duration_days')||0), quotaGb=Number(f.get('quota_gb'));
    if(!/^[A-Za-z0-9_.-]{2,48}$/.test(baseLabel)){back.querySelector('#modal-message').innerHTML='<div class="notice error">پیشوند باید ۲ تا ۴۸ کاراکتر و فقط شامل حروف انگلیسی، عدد، نقطه، خط تیره یا زیرخط باشد.</div>';return;}
    if(!Number.isInteger(quantity)||quantity<1||quantity>50){back.querySelector('#modal-message').innerHTML='<div class="notice error">تعداد کاربران باید عدد صحیح بین ۱ تا ۵۰ باشد.</div>';return;}
    const suffixWidth=String(quantity).length;
    if(quantity>1&&baseLabel.length+suffixWidth>48){back.querySelector('#modal-message').innerHTML='<div class="notice error">پیشوند برای این تعداد طولانی است؛ چند کاراکتر کوتاه‌تر وارد کنید.</div>';return;}
    if(!Number.isInteger(durationDays)||durationDays<0||durationDays>36500){back.querySelector('#modal-message').innerHTML='<div class="notice error">مدت اعتبار باید عدد صحیح بین ۰ تا ۳۶۵۰۰ روز باشد.</div>';return;}
    if(!Number.isInteger(quotaGb)||quotaGb<1||quotaGb>100000){back.querySelector('#modal-message').innerHTML='<div class="notice error">حجم باید عدد صحیح بین ۱ تا ۱۰۰۰۰۰ گیگابایت باشد.</div>';return;}
    const payload={inbound_ids:inboundIds,quota_gb:quotaGb,duration_days:durationDays,start_after_first_use:f.get('start_after_first_use')==='on',flow:f.get('flow')||''};
    const btn=form.querySelector('[type=submit]');
    const message=back.querySelector('#modal-message');
    btn.disabled=true;cancelModal.disabled=true;bulkRunning=true;btn.textContent=quantity>1?'در حال ساخت بالک...':'در حال ساخت...';
    try{
      let result;
      if(quantity===1){
        result=await api('/api/clients',{method:'POST',body:{...payload,label:baseLabel}});
        back.remove();clientsPage();
        toast(result.subscription_url?'کاربر ساخته شد؛ لینک اشتراک آماده است.':'کاربر ساخته شد.');
      }else{
        result=await api('/api/clients/bulk',{method:'POST',body:{...payload,prefix:baseLabel,quantity}});
        back.remove();clientsPage();
        if(result.success){
          toast(String(result.created)+' کاربر با موفقیت ساخته شد.');
        }else{
          toast(String(result.created)+' کاربر از '+String(result.requested)+' کاربر ساخته شد. توقف در '+String(result.failed_label||'کاربر بعدی')+': '+String(result.error||'خطای نامشخص'),'error');
        }
      }
    }catch(err){
      bulkRunning=false;
      cancelModal.disabled=false;
      message.innerHTML='<div class="notice error">'+esc(err.message)+'</div>';
      btn.disabled=false;btn.textContent='تلاش دوباره';
    }
  });
}
'''
frontend = frontend[:start] + new_form + frontend[end:]

# Add multi-select controls to the managed-client table.
frontend = rep(
    frontend,
    '<thead><tr><th>شناسه کاربر</th>',
    '<thead><tr><th><input type="checkbox" id="select-all-clients" aria-label="انتخاب همه کاربران" /></th><th>شناسه کاربر</th>',
    "client table select-all checkbox"
)
frontend = rep(
    frontend,
    '<div class="actions" style="margin:0"><button class="btn btn-ghost" id="refresh-clients">همگام‌سازی کامل اطلاعات</button>${!isAdmin?\'<button class="btn btn-primary" id="new-client">+ ساخت کاربر</button>\':\'\'}</div></div>',
    '<div class="actions" style="margin:0"><button class="btn btn-danger" id="bulk-delete-clients" hidden disabled>حذف انتخاب‌شده‌ها (۰)</button><button class="btn btn-ghost" id="refresh-clients">همگام‌سازی کامل اطلاعات</button>${!isAdmin?\'<button class="btn btn-primary" id="new-client">+ ساخت کاربر</button>\':\'\'}</div></div>',
    "bulk-delete toolbar button"
)
frontend = rep(
    frontend,
    '<tr><td colspan="${isAdmin?10:9}" class="empty">',
    '<tr><td colspan="${isAdmin?11:10}" class="empty">',
    "client table empty-state colspan"
)

old_row_prefix = r'''  return `<tr><td><b>${esc(c.label)}</b><br/><span class="mini">${esc(c.email)}</span></td>${isAdmin?`<td>${esc(c.reseller_name||'')}</td>`:''}<td>${esc(c.inbound_remark)}<br/><span class="mini">ID ${(c.inbound_ids||[c.inbound_id]).map(fmt).join(', ')}</span></td>'''
new_row_prefix = r'''  return `<tr><td><input type="checkbox" data-client-select="${c.id}" aria-label="انتخاب ${esc(c.label)}" /></td><td><b>${esc(c.label)}</b><br/><span class="mini">${esc(c.email)}</span></td>${isAdmin?`<td>${esc(c.reseller_name||'')}</td>`:''}<td>${esc(c.inbound_remark)}<br/><span class="mini">ID ${(c.inbound_ids||[c.inbound_id]).map(fmt).join(', ')}</span></td>'''
frontend = rep(frontend, old_row_prefix, new_row_prefix, "client row selection checkbox")

frontend = rep(
    frontend,
    '''  scope.querySelectorAll('[data-share]').forEach(b=>b.addEventListener('click',()=>openShare(Number(b.dataset.share))));
}''',
    '''  scope.querySelectorAll('[data-share]').forEach(b=>b.addEventListener('click',()=>openShare(Number(b.dataset.share))));
  scope.querySelector('#select-all-clients')?.addEventListener('change',e=>{
    scope.querySelectorAll('[data-client-select]').forEach(box=>{box.checked=e.target.checked;});
    updateClientSelectionUI();
  });
  scope.querySelectorAll('[data-client-select]').forEach(box=>box.addEventListener('change',updateClientSelectionUI));
  scope.querySelector('#bulk-delete-clients')?.addEventListener('click',removeSelectedClients);
  updateClientSelectionUI();
}

function updateClientSelectionUI(){
  const scope=document.getElementById('page-content');
  if(!scope)return;
  const boxes=[...scope.querySelectorAll('[data-client-select]')];
  const selected=boxes.filter(box=>box.checked);
  const button=scope.querySelector('#bulk-delete-clients');
  const selectAll=scope.querySelector('#select-all-clients');
  if(button){
    button.hidden=selected.length===0;
    button.disabled=selected.length===0;
    button.textContent='حذف انتخاب‌شده‌ها ('+selected.length+')';
  }
  if(selectAll){
    selectAll.checked=boxes.length>0&&selected.length===boxes.length;
    selectAll.indeterminate=selected.length>0&&selected.length<boxes.length;
  }
}

async function removeSelectedClients(){
  const scope=document.getElementById('page-content');
  if(!scope)return;
  const ids=[...scope.querySelectorAll('[data-client-select]:checked')].map(box=>Number(box.dataset.clientSelect)).filter(Number.isInteger);
  if(!ids.length)return;
  if(ids.length>50){toast('در هر نوبت حداکثر ۵۰ کاربر را می‌توانید حذف کنید.','error');return;}
  if(!confirm('تعداد '+ids.length+' کاربر انتخاب شده است. این کاربران از پنل اصلی سنایی حذف می‌شوند و سهمیه رزروشده فقط پس از تأیید حذف آزاد خواهد شد. این عملیات قابل بازگشت نیست. ادامه می‌دهید؟'))return;
  const button=scope.querySelector('#bulk-delete-clients');
  if(button){button.disabled=true;button.textContent='در حال حذف '+ids.length+' کاربر...';}
  try{
    const result=await api('/api/clients/bulk-delete',{method:'POST',body:{client_ids:ids}});
    await clientsPage();
    if(result.failed&&result.failed.length){
      const details=result.failed.slice(0,3).map(item=>'#'+item.client_id+': '+item.message).join(' | ');
      toast(result.deleted+' کاربر حذف شد؛ '+result.failed.length+' کاربر حذف نشد. '+details,'error');
    }else{
      toast(result.message||result.deleted+' کاربر حذف شد.');
    }
  }catch(err){
    toast(err.message,'error');
    updateClientSelectionUI();
  }
}''',
    "bulk-selection and bulk-delete actions"
)


# Secure SQLite backup and restore, restricted to the global administrator.
backend = rep(
    backend,
'''@app.middleware("http")
async def disable_api_response_cache(request: Request, call_next):
    """Prevent browsers/proxies from caching mutable API status responses."""
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response
''',
'''_database_restore_active = False
_database_api_active_requests = 0
_database_api_condition = asyncio.Condition()
_database_restore_lock = asyncio.Lock()


@app.middleware("http")
async def disable_api_response_cache(request: Request, call_next):
    global _database_api_active_requests
    is_api = request.url.path.startswith("/api/")
    is_restore = request.url.path == "/api/admin/database/restore"
    if not is_api or is_restore:
        return await call_next(request)
    async with _database_api_condition:
        if _database_restore_active:
            return Response(
                content=json.dumps({"detail": "بازیابی دیتابیس در حال انجام است؛ چند لحظه بعد دوباره تلاش کنید."}),
                status_code=503,
                media_type="application/json",
                headers={
                    "Retry-After": "3", "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
                    "Pragma": "no-cache", "Expires": "0",
                },
            )
        _database_api_active_requests += 1
    try:
        response = await call_next(request)
        if is_api:
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
        return response
    finally:
        async with _database_api_condition:
            _database_api_active_requests = max(0, _database_api_active_requests - 1)
            _database_api_condition.notify_all()
''', "database restore request gate")

database_backend = r"""
_DATABASE_BACKUP_DIR = DATA_DIR / "backups"
_DATABASE_BACKUP_RETENTION = 20
_DATABASE_RESTORE_MAX_BYTES = 64 * 1024 * 1024
_DATABASE_BACKUP_NAME_RE = re.compile(
    r"^xray_reseller_(?:manual|before_restore)_\d{8}_\d{6}_[0-9a-f]{8}\.db$"
)


def _prune_database_backups() -> None:
    try:
        files = sorted(
            _DATABASE_BACKUP_DIR.glob("xray_reseller_*.db"),
            key=lambda item: item.stat().st_mtime,
            reverse=True,
        )
        for old_file in files[_DATABASE_BACKUP_RETENTION:]:
            try:
                old_file.unlink()
            except OSError:
                logging.getLogger("xray-reseller.database").warning(
                    "Could not remove expired database backup %s", old_file.name
                )
    except OSError:
        logging.getLogger("xray-reseller.database").warning("Could not prune database backups")


def _create_database_backup(kind: str) -> Path:
    if kind not in {"manual", "before_restore"}:
        raise ValueError("Invalid database backup type.")
    if not DB_PATH.is_file():
        raise FileNotFoundError("Reseller database file was not found.")
    _DATABASE_BACKUP_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        os.chmod(_DATABASE_BACKUP_DIR, 0o700)
    except OSError:
        pass

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"xray_reseller_{kind}_{stamp}_{uuid.uuid4().hex[:8]}.db"
    backup_path = _DATABASE_BACKUP_DIR / filename
    source = sqlite3.connect(str(DB_PATH), timeout=30, check_same_thread=False)
    destination = sqlite3.connect(str(backup_path), timeout=30, check_same_thread=False)
    try:
        source.execute("PRAGMA busy_timeout=30000")
        source.backup(destination, pages=256, sleep=0.05)
        integrity = destination.execute("PRAGMA integrity_check").fetchone()
        if not integrity or integrity[0] != "ok":
            raise RuntimeError("The generated database backup did not pass SQLite integrity_check.")
        destination.commit()
    except Exception:
        try:
            backup_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    finally:
        destination.close()
        source.close()

    os.chmod(backup_path, 0o600)
    _prune_database_backups()
    return backup_path


def _validate_database_backup(path: Path) -> None:
    if not path.is_file() or path.stat().st_size < 100:
        raise ValueError("فایل انتخاب‌شده خالی یا ناقص است.")
    with path.open("rb") as handle:
        if handle.read(16) != b"SQLite format 3\x00":
            raise ValueError("فایل انتخاب‌شده یک دیتابیس SQLite معتبر نیست.")

    connection = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=15)
    try:
        integrity = connection.execute("PRAGMA integrity_check").fetchone()
        if not integrity or integrity[0] != "ok":
            raise ValueError("بررسی سلامت دیتابیس ناموفق بود؛ فایل قابل بازیابی نیست.")

        tables = {
            row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        required_columns = {
            "users": {
                "id", "username", "display_name", "password_hash",
                "role", "quota_gb", "active", "created_at",
            },
            "sessions": {"token_hash", "user_id", "expires_at"},
            "settings": {"key", "value"},
            "managed_clients": {
                "id", "reseller_id", "email", "client_label", "inbound_id",
                "inbound_remark", "quota_gb", "used_bytes", "remote_enabled",
                "status", "created_at", "updated_at",
            },
            "audit_log": {"id", "actor_id", "action", "target", "details", "created_at"},
            "auth_throttle": {"scope_hash", "window_started", "attempts", "blocked_until"},
            "usage_daily": {"id", "client_id", "reseller_id", "day", "used_bytes", "quota_gb"},
            "qos_inbound_limits": {
                "inbound_id", "port", "download_mbps", "upload_mbps", "active", "updated_at",
            },
        }
        for table, expected in required_columns.items():
            if table not in tables:
                raise ValueError(f"جدول اصلی {table} در فایل پشتیبان وجود ندارد.")
            actual = {
                row[1] for row in connection.execute(f"PRAGMA table_info({table})").fetchall()
            }
            missing = expected - actual
            if missing:
                raise ValueError(f"ساختار جدول {table} ناقص است: {', '.join(sorted(missing))}")

        admin = connection.execute(
            "SELECT id FROM users WHERE role='admin' AND active=1 LIMIT 1"
        ).fetchone()
        if not admin:
            raise ValueError("فایل پشتیبان حساب مدیر کل فعال ندارد و برای بازیابی امن پذیرفته نمی‌شود.")
    finally:
        connection.close()


def _restore_database_file(source_path: Path) -> None:
    source = sqlite3.connect(str(source_path), timeout=30, check_same_thread=False)
    destination = sqlite3.connect(str(DB_PATH), timeout=30, check_same_thread=False)
    try:
        destination.execute("PRAGMA busy_timeout=30000")
        source.backup(destination, pages=256, sleep=0.05)
        destination.commit()
        integrity = destination.execute("PRAGMA integrity_check").fetchone()
        if not integrity or integrity[0] != "ok":
            raise RuntimeError("Restored database failed SQLite integrity_check.")
    finally:
        destination.close()
        source.close()


@app.get("/api/admin/database/backups")
def list_database_backups(user: dict[str, Any] = Depends(admin_user)):
    items = []
    if _DATABASE_BACKUP_DIR.is_dir():
        for path in sorted(
            _DATABASE_BACKUP_DIR.glob("xray_reseller_*.db"),
            key=lambda item: item.stat().st_mtime,
            reverse=True,
        )[:_DATABASE_BACKUP_RETENTION]:
            if not _DATABASE_BACKUP_NAME_RE.fullmatch(path.name):
                continue
            stat = path.stat()
            items.append({
                "filename": path.name,
                "size_bytes": stat.st_size,
                "created_at": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
                "kind": "before_restore" if "_before_restore_" in path.name else "manual",
            })
    return {"backups": items, "retention": _DATABASE_BACKUP_RETENTION}


@app.get("/api/admin/database/backup")
def download_database_backup(user: dict[str, Any] = Depends(admin_user)):
    try:
        path = _create_database_backup("manual")
    except Exception as exc:
        logging.getLogger("xray-reseller.database").exception("Database backup failed")
        raise HTTPException(500, f"ساخت نسخه پشتیبان ناموفق بود: {exc}")
    return FileResponse(
        str(path),
        media_type="application/vnd.sqlite3",
        filename=path.name,
        headers={"Cache-Control": "no-store"},
    )


@app.get("/api/admin/database/backups/{filename}")
def download_saved_database_backup(filename: str, user: dict[str, Any] = Depends(admin_user)):
    if not _DATABASE_BACKUP_NAME_RE.fullmatch(filename):
        raise HTTPException(404, "نسخه پشتیبان موردنظر پیدا نشد.")
    path = (_DATABASE_BACKUP_DIR / filename).resolve()
    if path.parent != _DATABASE_BACKUP_DIR.resolve() or not path.is_file():
        raise HTTPException(404, "نسخه پشتیبان موردنظر پیدا نشد.")
    return FileResponse(
        str(path),
        media_type="application/vnd.sqlite3",
        filename=path.name,
        headers={"Cache-Control": "no-store"},
    )


@app.post("/api/admin/database/restore")
async def restore_database(
    request: Request,
    response: Response,
    user: dict[str, Any] = Depends(admin_user),
):
    global _database_restore_active, _managed_clients_sync_task

    async with _database_restore_lock:
        # Re-check the exact session after waiting for another restore operation.
        # A previous restore invalidates every session; a queued restore must not
        # continue merely because the same admin account still exists.
        session_token = request.cookies.get(SESSION_COOKIE)
        if not session_token:
            raise HTTPException(401, "نشست مدیر کل معتبر نیست؛ دوباره وارد شوید.")
        session_hash = hashlib.sha256(session_token.encode()).hexdigest()
        auth_con = db()
        try:
            still_admin = auth_con.execute(
                "SELECT u.id FROM sessions s JOIN users u ON u.id=s.user_id "
                "WHERE s.token_hash=? AND s.user_id=? AND s.expires_at>? "
                "AND u.role='admin' AND u.active=1",
                (session_hash, user["id"], now_iso()),
            ).fetchone()
        finally:
            auth_con.close()
        if not still_admin:
            raise HTTPException(401, "نشست مدیر کل منقضی یا باطل شده است؛ دوباره وارد شوید.")

        async with _database_api_condition:
            _database_restore_active = True
            while _database_api_active_requests:
                await _database_api_condition.wait()

        upload_path: Path | None = None
        emergency_backup: Path | None = None
        was_sync_running = False
        try:
            sync_task = _managed_clients_sync_task
            was_sync_running = sync_task is not None and not sync_task.done()
            if was_sync_running:
                sync_task.cancel()
                try:
                    await sync_task
                except asyncio.CancelledError:
                    pass
                _managed_clients_sync_task = None

            content_length = request.headers.get("content-length")
            if content_length:
                try:
                    if int(content_length) > _DATABASE_RESTORE_MAX_BYTES:
                        raise HTTPException(413, "حداکثر حجم فایل پشتیبان ۶۴ مگابایت است.")
                except ValueError:
                    raise HTTPException(400, "اندازه فایل ارسالی معتبر نیست.")

            _DATABASE_BACKUP_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
            upload_path = _DATABASE_BACKUP_DIR / f".restore_{uuid.uuid4().hex}.upload"
            total_bytes = 0
            with upload_path.open("wb") as handle:
                os.chmod(upload_path, 0o600)
                async for chunk in request.stream():
                    if not chunk:
                        continue
                    total_bytes += len(chunk)
                    if total_bytes > _DATABASE_RESTORE_MAX_BYTES:
                        raise HTTPException(413, "حداکثر حجم فایل پشتیبان ۶۴ مگابایت است.")
                    handle.write(chunk)

            if total_bytes == 0:
                raise HTTPException(400, "فایل پشتیبان ارسال نشده است.")
            try:
                _validate_database_backup(upload_path)
            except ValueError as exc:
                raise HTTPException(400, str(exc))

            # Keep a complete server-side snapshot before replacing any live data.
            emergency_backup = _create_database_backup("before_restore")
            try:
                _restore_database_file(upload_path)
                init_db()
                audit_con = db()
                try:
                    # Restored sessions may belong to old browsers or revoked users.
                    # Force every account to authenticate again after a restore.
                    audit_con.execute("DELETE FROM sessions")
                    actor = audit_con.execute(
                        "SELECT id FROM users WHERE id=? AND role='admin' AND active=1",
                        (user["id"],),
                    ).fetchone()
                    actor_id = int(actor["id"]) if actor else None
                    audit_con.execute(
                        "INSERT INTO audit_log(actor_id,action,target,details,created_at) VALUES(?,?,?,?,?)",
                        (
                            actor_id, "database_restored", "reseller_database",
                            f"Automatic pre-restore backup: {emergency_backup.name}",
                            now_iso(),
                        ),
                    )
                    audit_con.commit()
                finally:
                    audit_con.close()
            except Exception as exc:
                try:
                    _restore_database_file(emergency_backup)
                    init_db()
                except Exception as recovery_error:
                    logging.getLogger("xray-reseller.database").exception(
                        "Emergency database recovery failed"
                    )
                    raise HTTPException(
                        500,
                        "بازیابی ناموفق بود و بازگردانی خودکار نیز خطا داد. نسخه اضطراری روی سرور محفوظ است: "
                        + emergency_backup.name,
                    ) from recovery_error
                raise HTTPException(
                    500,
                    "بازیابی انجام نشد؛ دیتابیس قبلی از نسخه اضطراری بازیابی شد: "
                    + emergency_backup.name,
                ) from exc

            response.delete_cookie(SESSION_COOKIE, path="/")
            _prune_database_backups()
            return {
                "success": True,
                "message": "دیتابیس با موفقیت بازیابی شد. برای ادامه، با اطلاعات حساب موجود در فایل پشتیبان دوباره وارد شوید.",
                "automatic_backup": emergency_backup.name,
            }
        finally:
            if upload_path is not None:
                try:
                    upload_path.unlink(missing_ok=True)
                except OSError:
                    pass
            if was_sync_running and (
                _managed_clients_sync_task is None or _managed_clients_sync_task.done()
            ):
                _managed_clients_sync_task = asyncio.create_task(
                    _managed_clients_sync_loop(),
                    name="managed-client-periodic-sync",
                )
            async with _database_api_condition:
                _database_restore_active = False
                _database_api_condition.notify_all()


"""
health_anchor = '@app.get("/api/health")'
if health_anchor not in backend:
    if "def _create_database_backup(kind: str)" not in backend:
        raise SystemExit("Could not locate the backend health route for database backup insertion.")
else:
    if "def _create_database_backup(kind: str)" not in backend:
        backend = backend.replace(health_anchor, database_backend + "\n\n" + health_anchor, 1)

# Add a dedicated, administrator-only navigation entry.
frontend = rep(
    frontend,
    "['qos','محدودیت سرعت','⇅'],['settings','تنظیمات','⚙'],['audit','گزارش فعالیت','≡']",
    "['qos','محدودیت سرعت','⇅'],['settings','تنظیمات','⚙'],['database','پشتیبان و بازیابی','▣'],['audit','گزارش فعالیت','≡']",
    "database backup navigation item",
)
frontend = rep(
    frontend,
    "!['resellers','inbound-policy','server','qos','audit'].includes(key)",
    "!['resellers','inbound-policy','server','qos','database','audit'].includes(key)",
    "administrator-only database navigation",
)
frontend = rep(
    frontend,
    "if(page==='settings') return await settingsPage();",
    "if(page==='settings') return await settingsPage();\n    if(page==='database') return await databasePage();",
    "database page route",
)

old_db_card = '''    <section class="panel danger-zone" style="margin-top:16px"><div class="section-head"><h2>دیتابیس محلی</h2><span class="status">SQLite</span></div><p class="muted">اطلاعات حساب‌ها، سهمیه‌ها و نگاشت کاربران در فایل data/xray_reseller.db داخل پوشه پروژه نگهداری می‌شود. برای پشتیبان‌گیری، برنامه را ببند و از این فایل یک کپی تهیه کن.</p></section>
'''
frontend = rep(frontend, old_db_card, "", "remove outdated manual database copy instructions")

database_page_js = r"""
async function databasePage(){
  const data=await api('/api/admin/database/backups');
  const backups=data.backups||[];
  const rows=backups.length?backups.map(item=>{
    const created=new Date(item.created_at).toLocaleString('fa-IR');
    const size=item.size_bytes<1024*1024
      ?(item.size_bytes/1024).toFixed(1)+' KB'
      :(item.size_bytes/(1024*1024)).toFixed(2)+' MB';
    const kind=item.kind==='before_restore'?'خودکار قبل از بازیابی':'دستی';
    return '<tr><td><b>'+esc(kind)+'</b></td><td>'+esc(created)+'</td><td>'+esc(size)+'</td><td><button class="btn btn-ghost small-btn" data-db-backup-download="'+esc(item.filename)+'">دانلود</button></td></tr>';
  }).join(''):'<tr><td colspan="4" class="empty">هنوز نسخه پشتیبانی ساخته نشده است.</td></tr>';

  setPage('پشتیبان‌گیری و بازیابی دیتابیس',
    '<section class="panel">'+
      '<div class="section-head"><h2>ساخت نسخه پشتیبان</h2><span class="status">SQLite</span></div>'+
      '<p class="muted">از دیتابیس زنده پنل یک Snapshot سازگار گرفته و فایل آن برای دانلود آماده می‌شود. یک نسخه امن نیز روی سرور نگهداری می‌شود.</p>'+
      '<div class="actions"><button class="btn btn-primary" id="create-db-backup">ایجاد و دانلود نسخه پشتیبان</button><button class="btn btn-ghost" id="refresh-db-backups">به‌روزرسانی فهرست</button></div>'+
      '<p class="hint">۲۰ نسخه آخر روی سرور نگهداری می‌شوند. نسخه‌های قدیمی‌تر به‌صورت خودکار پاک خواهند شد.</p>'+
    '</section>'+
    '<section class="panel" style="margin-top:16px">'+
      '<div class="section-head"><h2>بازیابی از فایل پشتیبان</h2></div>'+
      '<div class="notice error">هشدار: بازیابی، اطلاعات فعلی حساب‌ها، نمایندگان، سهمیه‌ها، کاربران و گزارش‌ها را با اطلاعات داخل فایل جایگزین می‌کند. پیش از بازیابی، سرور به‌طور خودکار از دیتابیس فعلی نسخه اضطراری می‌سازد. پس از بازیابی همه نشست‌ها باطل می‌شوند و باید دوباره وارد شوید.</div>'+
      '<form id="restore-db-form" style="margin-top:14px">'+
        '<div class="field"><label>فایل پشتیبان دیتابیس (.db)</label><input name="backup_file" type="file" accept=".db,.sqlite,.sqlite3,application/octet-stream" required /></div>'+
        '<div class="actions"><button class="btn btn-danger" type="submit">بازیابی دیتابیس</button></div>'+
        '<div id="restore-db-message"></div>'+
      '</form>'+
    '</section>'+
    '<section class="panel" style="margin-top:16px">'+
      '<div class="section-head"><h2>نسخه‌های پشتیبان ذخیره‌شده روی سرور</h2><span class="muted">'+fmt(backups.length)+' نسخه</span></div>'+
      '<div class="table-wrap"><table><thead><tr><th>نوع</th><th>زمان ساخت</th><th>حجم</th><th>عملیات</th></tr></thead><tbody>'+rows+'</tbody></table></div>'+
    '</section>'
  );

  async function downloadFile(url,fallbackName){
    const response=await fetch(url,{credentials:'same-origin',cache:'no-store'});
    if(!response.ok){
      let payload={};
      try{payload=await response.json();}catch{}
      throw new Error(payload.detail||('خطای HTTP '+response.status));
    }
    const blob=await response.blob();
    const objectUrl=URL.createObjectURL(blob);
    const disposition=response.headers.get('content-disposition')||'';
    const filenameMatch=disposition.match(/filename="?([^";]+)"?/i);
    const downloadName=filenameMatch?filenameMatch[1]:(fallbackName||'xray_reseller_backup.db');
    const link=document.createElement('a');
    link.href=objectUrl;link.download=downloadName;
    document.body.appendChild(link);link.click();link.remove();
    setTimeout(()=>URL.revokeObjectURL(objectUrl),30000);
  }

  document.getElementById('create-db-backup').addEventListener('click',async e=>{
    const button=e.currentTarget;
    button.disabled=true;button.textContent='در حال ساخت نسخه پشتیبان...';
    try{
      await downloadFile('/api/admin/database/backup','xray_reseller_backup.db');
      toast('نسخه پشتیبان ساخته و دانلود شد.');
      await databasePage();
    }catch(err){
      toast(err.message,'error');button.disabled=false;button.textContent='ایجاد و دانلود نسخه پشتیبان';
    }
  });
  document.getElementById('refresh-db-backups').addEventListener('click',databasePage);
  document.querySelectorAll('[data-db-backup-download]').forEach(button=>{
    button.addEventListener('click',async()=>{
      button.disabled=true;
      try{
        const filename=button.dataset.dbBackupDownload;
        await downloadFile('/api/admin/database/backups/'+encodeURIComponent(filename),filename);
      }catch(err){toast(err.message,'error');}
      finally{button.disabled=false;}
    });
  });
  document.getElementById('restore-db-form').addEventListener('submit',async e=>{
    e.preventDefault();
    const form=e.currentTarget;
    const file=form.elements.backup_file.files[0];
    const message=document.getElementById('restore-db-message');
    if(!file){message.innerHTML='<div class="notice error">ابتدا فایل پشتیبان را انتخاب کنید.</div>';return;}
    if(file.size>64*1024*1024){message.innerHTML='<div class="notice error">حداکثر حجم فایل پشتیبان ۶۴ مگابایت است.</div>';return;}
    if(!confirm('تمام اطلاعات فعلی پنل با اطلاعات فایل پشتیبان جایگزین می‌شود. قبل از آن یک نسخه اضطراری ساخته خواهد شد. آیا ادامه می‌دهید؟'))return;
    if(prompt('برای تأیید نهایی، عبارت RESTORE را وارد کنید:')!=='RESTORE'){
      toast('بازیابی لغو شد.');return;
    }
    const button=form.querySelector('[type=submit]');
    button.disabled=true;button.textContent='در حال اعتبارسنجی و بازیابی...';
    message.innerHTML='<div class="notice">در حال بررسی فایل؛ در این مدت درخواست‌های پنل موقتاً متوقف می‌شوند.</div>';
    try{
      const response=await fetch('/api/admin/database/restore',{
        method:'POST',credentials:'same-origin',cache:'no-store',
        headers:{'Content-Type':'application/octet-stream'},body:file
      });
      let result={};
      try{result=await response.json();}catch{}
      if(!response.ok)throw new Error(result.detail||('خطای HTTP '+response.status));
      toast('دیتابیس بازیابی شد. اکنون با حساب داخل فایل پشتیبان دوباره وارد شوید.');
      currentUser=null;
      showLogin();
    }catch(err){
      message.innerHTML='<div class="notice error">'+esc(err.message)+'</div>';
      button.disabled=false;button.textContent='بازیابی دیتابیس';
    }
  });
}
"""
frontend = rep(
    frontend,
    "async function auditPage()",
    database_page_js + "\nasync function auditPage()",
    "database backup and restore page",
)


ast.parse(backend, filename=str(backend_path))
backend_path.write_text(backend, encoding="utf-8")
frontend_path.write_text(frontend, encoding="utf-8")
manifest = manifest_path.read_text(encoding="utf-8")
for path in (backend_path, frontend_path):
    rel = "./" + path.relative_to(package_dir).as_posix()
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    pattern = rf"^[0-9a-f]{{64}}  {re.escape(rel)}$"
    manifest, count = re.subn(pattern, f"{digest}  {rel}", manifest, flags=re.MULTILINE)
    if count != 1:
        raise SystemExit(f"Expected exactly one checksum entry for {rel}, found {count}.")
manifest_path.write_text(manifest, encoding="utf-8")
# Verify the package manifest after patching its source-file digests.
subprocess.run(
    ["sha256sum", "--check", "SHA256SUMS.txt"],
    cwd=package_dir,
    check=True,
)
node = shutil.which("node")
if node:
    subprocess.run([node, "--check", str(frontend_path)], check=True)
print("Bulk user creation, multi-inbound, duration, Flow, bulk deletion, and database backup/restore patched; package checksums re-verified.")
