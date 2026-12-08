"""Minimalist ComfyUI Agent Skill Warehouse & Uploader Backend."""

from __future__ import annotations

import io
import json
import logging
import os
import posixpath
import re
import shutil
import threading
import time
import urllib.request
import zipfile
from typing import Callable

log = logging.getLogger("ComfyUI-LiveMonitor-Skills")

MAX_ACTIVE_PACKS = 5
MAX_BODY_BYTES = 10240
MAX_TOTAL_BYTES = 25600
MAX_DESC_CHARS = 1024
MAX_DESC_BYTES = 900
# Threshold above which SKILL.md is split into references/full-guide.md;
# 4500B active body ensures all 5 slots can be filled simultaneously (< 25.6KB total).
AUTO_SPLIT_TRIGGER_BYTES = 9400
AUTO_SPLIT_TARGET_BODY_BYTES = 4500
MAX_EXTRACT_BYTES = 200 * 1024 * 1024

RESERVED_NAMES = frozenset({"building", "comfy-cloud", "canvas-tabs"})
NAME_RE = re.compile(r"^[A-Za-z0-9._-]*[A-Za-z0-9_-][A-Za-z0-9._-]*$")
CTRL_RE = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]+")
INTERNAL_META_FILES = frozenset({".skill_meta.json", ".original_SKILL.md"})


def sanitize_skill_name(raw: str, fallback: str = "custom-skill") -> str:
    s = (raw or "").strip()
    s = re.sub(r"[^A-Za-z0-9._-]+", "-", s).strip(".-")
    if not s or not NAME_RE.match(s):
        s = fallback
    s = s[:64].rstrip(".")
    if s.lower() in RESERVED_NAMES:
        s = f"{s[:56]}-custom"
    return s


def sanitize_description(raw: str, fallback: str = "自定义上传的 ComfyUI 智能代理技能") -> str:
    s = CTRL_RE.sub(" ", (raw or "")).strip()
    s = re.sub(r"\s{2,}", " ", s)
    if not s:
        s = fallback
    if len(s) > MAX_DESC_CHARS:
        s = s[: MAX_DESC_CHARS - 1].rstrip() + "…"
    while len(s.encode("utf-8")) > MAX_DESC_BYTES and len(s) > 16:
        s = s[:-8].rstrip() + "…"
    return s


def parse_skill_markdown(text: str) -> tuple[dict, str]:
    text = (text or "").lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    meta: dict = {}
    body = text
    if text.startswith("---\n"):
        end = text.find("\n---\n", 4)
        if end != -1:
            fm_raw = text[4:end]
            body = text[end + 5 :]
            try:
                import yaml

                loaded = yaml.safe_load(fm_raw)
                if isinstance(loaded, dict):
                    meta = loaded
            except Exception:
                for line in fm_raw.splitlines():
                    if ":" in line and not line.startswith((" ", "\t")):
                        k, _, v = line.partition(":")
                        meta[k.strip()] = v.strip().strip("\"'")
    return meta, body.strip()


def render_skill_markdown(name: str, description: str, body: str) -> str:
    desc_json = json.dumps(description, ensure_ascii=False)
    return f"---\nname: {name}\ndescription: {desc_json}\n---\n\n{body.strip()}\n"


def _truncate_utf8_cleanly(text: str, max_bytes: int) -> str:
    raw = text.encode("utf-8")
    if len(raw) <= max_bytes:
        return text
    clipped = raw[:max_bytes].decode("utf-8", errors="ignore")
    last_nl = clipped.rfind("\n")
    if last_nl > max_bytes // 3:
        clipped = clipped[:last_nl]
    return clipped.rstrip()


def _normalize_rel_path(rel: str) -> str | None:
    p = (rel or "").replace("\\", "/").strip("/")
    if not p:
        return None
    norm = posixpath.normpath(p)
    if norm in (".", "..") or norm.startswith("../") or "/../" in f"/{norm}/" or ":" in norm:
        return None
    parts = [seg for seg in norm.split("/") if seg]
    if any(seg in ("__MACOSX", ".git", ".DS_Store") for seg in parts):
        return None
    return "/".join(parts)


def _count_attachments(folder: str) -> int:
    total = 0
    if not os.path.isdir(folder):
        return 0
    for root, _, files in os.walk(folder):
        for fn in files:
            rel = os.path.relpath(os.path.join(root, fn), folder).replace("\\", "/")
            if rel == "SKILL.md" or fn in INTERNAL_META_FILES:
                continue
            total += 1
    return total


def _copy_attachments(src_dir: str, dst_dir: str) -> int:
    if os.path.exists(dst_dir):
        shutil.rmtree(dst_dir)
    os.makedirs(dst_dir, exist_ok=True)
    copied = 0
    for root, _, files in os.walk(src_dir):
        for fn in files:
            if fn in INTERNAL_META_FILES:
                continue
            src_fp = os.path.join(root, fn)
            rel = os.path.relpath(src_fp, src_dir)
            dst_fp = os.path.join(dst_dir, rel)
            os.makedirs(os.path.dirname(dst_fp), exist_ok=True)
            shutil.copy2(src_fp, dst_fp)
            if rel.replace("\\", "/") != "SKILL.md":
                copied += 1
    return copied


class SkillWarehouseManager:
    def __init__(
        self,
        warehouse_dir: str,
        agent_skills_dir: str,
        project_skills_dir: str,
        agent_dir: str | None = None,
        health_fetcher: Callable[[], dict | None] | None = None,
    ):
        self.warehouse_dir = warehouse_dir
        self.agent_skills_dir = agent_skills_dir
        self.project_skills_dir = project_skills_dir
        self.agent_dir = agent_dir or os.path.dirname(agent_skills_dir)
        self._health_fetcher = health_fetcher
        self._lock = threading.RLock()

    def _fetch_agent_health(self) -> dict | None:
        if self._health_fetcher is not None:
            return self._health_fetcher()
        aj_path = os.path.join(self.agent_dir, "agent.json")
        if not os.path.isfile(aj_path):
            return None
        try:
            with open(aj_path, "r", encoding="utf-8") as f:
                aj = json.load(f)
            port, tok = aj.get("port"), aj.get("token", "")
            if not port:
                return None
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/health",
                headers={"X-Comfy-Agent-Session": tok},
            )
            with urllib.request.urlopen(req, timeout=1.8) as r:
                data = json.loads(r.read().decode("utf-8", errors="ignore"))
                return data.get("skills", {}).get("files")
        except Exception:
            return None

    def _adopt_existing_active_skills_locked(self) -> None:
        os.makedirs(self.warehouse_dir, exist_ok=True)
        if not os.path.isdir(self.agent_skills_dir):
            return
        for entry in sorted(os.listdir(self.agent_skills_dir)):
            act_skill_dir = os.path.join(self.agent_skills_dir, entry)
            act_md = os.path.join(act_skill_dir, "SKILL.md")
            if not os.path.isfile(act_md):
                continue
            wh_skill_dir = os.path.join(self.warehouse_dir, entry)
            if os.path.isfile(os.path.join(wh_skill_dir, "SKILL.md")):
                continue
            os.makedirs(wh_skill_dir, exist_ok=True)
            proj_skill_dir = os.path.join(self.project_skills_dir, entry)
            if os.path.isdir(proj_skill_dir):
                _copy_attachments(proj_skill_dir, wh_skill_dir)
            else:
                _copy_attachments(act_skill_dir, wh_skill_dir)
            shutil.copy2(act_md, os.path.join(wh_skill_dir, "SKILL.md"))
            self._write_meta(wh_skill_dir, auto_split=False)

    def _read_meta(self, wh_skill_dir: str) -> dict:
        mp = os.path.join(wh_skill_dir, ".skill_meta.json")
        if os.path.isfile(mp):
            try:
                with open(mp, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {}

    def _write_meta(self, wh_skill_dir: str, **fields) -> None:
        cur = self._read_meta(wh_skill_dir)
        cur.update(fields)
        cur["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        with open(os.path.join(wh_skill_dir, ".skill_meta.json"), "w", encoding="utf-8") as f:
            json.dump(cur, f, ensure_ascii=False, indent=2)

    def _pack_byte_size_from_md(self, md_path: str) -> tuple[str, int, int]:
        with open(md_path, "r", encoding="utf-8", errors="ignore") as f:
            raw = f.read()
        meta, body = parse_skill_markdown(raw)
        desc = sanitize_description(str(meta.get("description") or ""))
        body_bytes = len(body.encode("utf-8"))
        pack_bytes = len(desc.encode("utf-8")) + body_bytes
        return desc, body_bytes, pack_bytes

    def _active_budget_locked(self, exclude_name: str | None = None) -> tuple[int, int]:
        if not os.path.isdir(self.agent_skills_dir):
            return 0, 0
        count = 0
        total_bytes = 0
        for entry in os.listdir(self.agent_skills_dir):
            if exclude_name and entry == exclude_name:
                continue
            md_p = os.path.join(self.agent_skills_dir, entry, "SKILL.md")
            if os.path.isfile(md_p):
                count += 1
                _, _, pb = self._pack_byte_size_from_md(md_p)
                total_bytes += pb
        return count, total_bytes

    def _prepare_warehouse_skill_locked(
        self,
        name: str,
        raw_md_text: str,
        extra_files: list[tuple[str, bytes]],
    ) -> dict:
        wh_skill_dir = os.path.join(self.warehouse_dir, name)
        if os.path.exists(wh_skill_dir):
            shutil.rmtree(wh_skill_dir)
        os.makedirs(wh_skill_dir, exist_ok=True)

        with open(os.path.join(wh_skill_dir, ".original_SKILL.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(raw_md_text)

        for rel_path, content in extra_files:
            if rel_path == "SKILL.md":
                continue
            dst_fp = os.path.join(wh_skill_dir, *rel_path.split("/"))
            os.makedirs(os.path.dirname(dst_fp), exist_ok=True)
            with open(dst_fp, "wb") as f:
                f.write(content)

        meta, orig_body = parse_skill_markdown(raw_md_text)
        first_heading = ""
        for ln in orig_body.splitlines():
            s = ln.strip().lstrip("#").strip()
            if s:
                first_heading = s
                break
        desc = sanitize_description(str(meta.get("description") or first_heading or f"{name} 技能"))

        proj_path_fwd = os.path.join(self.project_skills_dir, name).replace("\\", "/")
        auto_split = False
        has_attachments = len(extra_files) > 0

        orig_body_bytes = len(orig_body.encode("utf-8"))
        if orig_body_bytes > AUTO_SPLIT_TRIGGER_BYTES:
            auto_split = True
            has_attachments = True
            ref_dir = os.path.join(wh_skill_dir, "references")
            os.makedirs(ref_dir, exist_ok=True)
            with open(os.path.join(ref_dir, "full-guide.md"), "w", encoding="utf-8", newline="\n") as f:
                f.write(raw_md_text)

        header_lines = []
        if has_attachments:
            header_lines.append(
                f"> ComfyUI 本地资料目录：本技能附带的 `references/...` 与 `assets/...` 均位于沙盒工作区 "
                f"`skills/{name}/`（完整路径 `{proj_path_fwd}/`），可直接按需读取或预览。"
            )
        if auto_split:
            header_lines.append(
                f"> 自动拆分提示：原始说明超过 10KB，完整全文已保存在 `{proj_path_fwd}/references/full-guide.md`，执行复杂任务前请先读取该文件。"
            )
        header_block = ("\n".join(header_lines) + "\n\n") if header_lines else ""

        if auto_split:
            budget = max(1200, AUTO_SPLIT_TARGET_BODY_BYTES - len(header_block.encode("utf-8")))
            trimmed = _truncate_utf8_cleanly(orig_body, budget)
            final_body = f"{header_block}{trimmed}\n\n...(完整内容请读取 `skills/{name}/references/full-guide.md`)"
        elif header_block and proj_path_fwd not in orig_body.replace("\\", "/"):
            if orig_body.startswith("#"):
                first_nl = orig_body.find("\n")
                if first_nl != -1:
                    final_body = orig_body[: first_nl + 1] + "\n" + header_block + orig_body[first_nl + 1 :].lstrip("\n")
                else:
                    final_body = orig_body + "\n\n" + header_block
            else:
                final_body = header_block + orig_body
            if len(final_body.encode("utf-8")) > MAX_BODY_BYTES - 128:
                auto_split = True
                ref_dir = os.path.join(wh_skill_dir, "references")
                os.makedirs(ref_dir, exist_ok=True)
                with open(os.path.join(ref_dir, "full-guide.md"), "w", encoding="utf-8", newline="\n") as f:
                    f.write(raw_md_text)
                budget = max(1200, AUTO_SPLIT_TARGET_BODY_BYTES - len(header_block.encode("utf-8")))
                final_body = f"{header_block}{_truncate_utf8_cleanly(orig_body, budget)}\n\n...(完整内容请读取 `skills/{name}/references/full-guide.md`)"
        else:
            final_body = orig_body

        active_md = render_skill_markdown(name, desc, final_body)
        with open(os.path.join(wh_skill_dir, "SKILL.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(active_md)

        self._write_meta(
            wh_skill_dir,
            auto_split=auto_split,
            original_bytes=len(raw_md_text.encode("utf-8")),
        )
        return {
            "name": name,
            "description": desc,
            "auto_split": auto_split,
            "pack_bytes": len(desc.encode("utf-8")) + len(final_body.encode("utf-8")),
        }

    def _activate_from_warehouse_locked(self, name: str) -> None:
        wh_skill_dir = os.path.join(self.warehouse_dir, name)
        wh_md = os.path.join(wh_skill_dir, "SKILL.md")
        if not os.path.isfile(wh_md):
            raise ValueError(f"仓库中未找到技能 {name}")

        _, body_bytes, pack_bytes = self._pack_byte_size_from_md(wh_md)
        if body_bytes > MAX_BODY_BYTES:
            raise ValueError(f"技能 {name} 的 SKILL.md 正文超过 {MAX_BODY_BYTES} 字节限制")

        cur_count, cur_bytes = self._active_budget_locked(exclude_name=name)
        if cur_count >= MAX_ACTIVE_PACKS:
            raise ValueError(f"当前已满 {MAX_ACTIVE_PACKS}/{MAX_ACTIVE_PACKS} 个激活槽位，请先停用一个旧技能再开启")
        if cur_bytes + pack_bytes > MAX_TOTAL_BYTES:
            raise ValueError(
                f"开启后激活技能总大小将达 {(cur_bytes + pack_bytes) / 1024:.1f} KB，超出 ComfyUI 25.0 KB 上限，请先停用其他技能"
            )

        # Sync full attachments to AppContainer pre-authorized project/skills/<name>
        proj_skill_dir = os.path.join(self.project_skills_dir, name)
        _copy_attachments(wh_skill_dir, proj_skill_dir)

        # Write active SKILL.md into user/__agent/skills/<name>/SKILL.md
        act_skill_dir = os.path.join(self.agent_skills_dir, name)
        if os.path.exists(act_skill_dir):
            shutil.rmtree(act_skill_dir)
        os.makedirs(act_skill_dir, exist_ok=True)
        shutil.copy2(wh_md, os.path.join(act_skill_dir, "SKILL.md"))

    def _deactivate_locked(self, name: str) -> None:
        for base in (self.agent_skills_dir, self.project_skills_dir):
            p = os.path.join(base, name)
            if os.path.exists(p):
                shutil.rmtree(p)

    def import_file_entries(self, entries: list[tuple[str, bytes]]) -> dict:
        cleaned: list[tuple[str, bytes]] = []
        total_sz = 0
        for raw_rel, data in entries:
            norm = _normalize_rel_path(raw_rel)
            if not norm:
                continue
            total_sz += len(data)
            if total_sz > MAX_EXTRACT_BYTES:
                raise ValueError("上传包解压后总大小超过 200 MB 安全上限")
            cleaned.append((norm, data))

        if not cleaned:
            raise ValueError("未检测到有效文件")

        # Locate all SKILL.md roots inside the uploaded tree
        skill_roots: list[str] = []
        for rel, _ in cleaned:
            base = posixpath.basename(rel)
            if base.lower() == "skill.md":
                parent = posixpath.dirname(rel)
                if parent not in skill_roots:
                    skill_roots.append(parent)

        packages: list[tuple[str, str, list[tuple[str, bytes]]]] = []
        if skill_roots:
            # Sort longest prefix first so nested skills don't get swallowed by parent
            for root in sorted(skill_roots, key=len, reverse=True):
                prefix = f"{root}/" if root else ""
                md_text = ""
                extras: list[tuple[str, bytes]] = []
                for rel, data in cleaned:
                    if root == "" or rel.startswith(prefix):
                        sub = rel[len(prefix) :] if prefix else rel
                        if sub.lower() == "skill.md":
                            md_text = data.decode("utf-8", errors="replace")
                        else:
                            extras.append((sub, data))
                hint = posixpath.basename(root) if root else "uploaded-skill"
                packages.append((hint, md_text, extras))
        else:
            # Fallback: single standalone .md file uploaded directly
            md_candidates = [(rel, data) for rel, data in cleaned if rel.lower().endswith(".md")]
            if len(md_candidates) == 1 and len(cleaned) == 1:
                rel, data = md_candidates[0]
                stem = os.path.splitext(posixpath.basename(rel))[0]
                packages.append((stem, data.decode("utf-8", errors="replace"), []))
            else:
                raise ValueError("上传的文件夹或压缩包中未找到 SKILL.md 文件")

        imported = []
        with self._lock:
            self._adopt_existing_active_skills_locked()
            for hint_name, md_text, extras in sorted(packages, key=lambda x: x[0]):
                meta, _ = parse_skill_markdown(md_text)
                raw_name = str(meta.get("name") or hint_name)
                safe_name = sanitize_skill_name(raw_name, fallback=sanitize_skill_name(hint_name))
                info = self._prepare_warehouse_skill_locked(safe_name, md_text, extras)
                try:
                    self._activate_from_warehouse_locked(safe_name)
                    info["enabled"] = True
                    info["stored_inactive"] = False
                except ValueError as cap_err:
                    info["enabled"] = False
                    info["stored_inactive"] = True
                    info["inactive_reason"] = str(cap_err)
                imported.append(info)

        return {"imported": imported, "state": self.list_skills()}

    def import_zip_bytes(self, raw_bytes: bytes, filename: str = "upload.zip") -> dict:
        try:
            zf = zipfile.ZipFile(io.BytesIO(raw_bytes))
        except zipfile.BadZipFile as exc:
            raise ValueError(f"{filename} 不是有效的 .zip 压缩包") from exc

        entries: list[tuple[str, bytes]] = []
        total = 0
        with zf:
            for zi in zf.infolist():
                if zi.is_dir():
                    continue
                total += zi.file_size
                if total > MAX_EXTRACT_BYTES:
                    raise ValueError("压缩包内容超过 200 MB 安全上限")
                entries.append((zi.filename, zf.read(zi)))
        return self.import_file_entries(entries)

    def toggle_skill(self, name: str, enabled: bool) -> dict:
        safe = sanitize_skill_name(name, fallback="")
        if not safe:
            raise ValueError("无效的技能名称")
        with self._lock:
            self._adopt_existing_active_skills_locked()
            wh_skill_dir = os.path.join(self.warehouse_dir, safe)
            if not os.path.isdir(wh_skill_dir):
                raise ValueError(f"未找到技能：{safe}")
            if enabled:
                self._activate_from_warehouse_locked(safe)
            else:
                self._deactivate_locked(safe)
            return self.list_skills()

    def delete_skill(self, name: str) -> dict:
        safe = sanitize_skill_name(name, fallback="")
        if not safe:
            raise ValueError("无效的技能名称")
        with self._lock:
            self._deactivate_locked(safe)
            wh_skill_dir = os.path.join(self.warehouse_dir, safe)
            if os.path.exists(wh_skill_dir):
                shutil.rmtree(wh_skill_dir)
            return self.list_skills()

    def list_skills(self) -> dict:
        with self._lock:
            self._adopt_existing_active_skills_locked()
            health = self._fetch_agent_health()
            loaded_set = set(health.get("loaded", [])) if isinstance(health, dict) else None
            skipped_list = health.get("skipped", []) if isinstance(health, dict) else []
            skipped_map = {}
            for item in skipped_list:
                if isinstance(item, dict) and item.get("name"):
                    skipped_map[item["name"]] = item.get("reason") or "skipped"
                elif isinstance(item, str):
                    skipped_map[item] = "skipped"

            skills = []
            active_count = 0
            active_bytes = 0

            if os.path.isdir(self.warehouse_dir):
                for entry in sorted(os.listdir(self.warehouse_dir)):
                    wh_skill_dir = os.path.join(self.warehouse_dir, entry)
                    wh_md = os.path.join(wh_skill_dir, "SKILL.md")
                    if not os.path.isfile(wh_md):
                        continue
                    act_md = os.path.join(self.agent_skills_dir, entry, "SKILL.md")
                    enabled = os.path.isfile(act_md)
                    desc, body_bytes, pack_bytes = self._pack_byte_size_from_md(act_md if enabled else wh_md)
                    if enabled:
                        active_count += 1
                        active_bytes += pack_bytes
                    meta_info = self._read_meta(wh_skill_dir)
                    agent_loaded = (entry in loaded_set) if (enabled and loaded_set is not None) else enabled
                    skills.append(
                        {
                            "name": entry,
                            "description": desc,
                            "enabled": enabled,
                            "agent_loaded": agent_loaded,
                            "agent_online": loaded_set is not None,
                            "skip_reason": skipped_map.get(entry),
                            "pack_bytes": pack_bytes,
                            "body_bytes": body_bytes,
                            "attachment_count": _count_attachments(wh_skill_dir),
                            "auto_split": bool(meta_info.get("auto_split", False)),
                            "updated_at": meta_info.get("updated_at", ""),
                        }
                    )

            skills.sort(key=lambda s: (not s["enabled"], s["name"].lower()))
            return {
                "skills": skills,
                "active_count": active_count,
                "max_active_packs": MAX_ACTIVE_PACKS,
                "active_bytes": active_bytes,
                "max_total_bytes": MAX_TOTAL_BYTES,
                "agent_online": loaded_set is not None,
            }


_default_manager: SkillWarehouseManager | None = None


def get_default_skill_manager() -> SkillWarehouseManager:
    global _default_manager
    if _default_manager is None:
        import folder_paths

        agent_dir = folder_paths.get_system_user_directory("agent")
        wh_dir = folder_paths.get_system_user_directory("skill_warehouse")
        _default_manager = SkillWarehouseManager(
            warehouse_dir=wh_dir,
            agent_skills_dir=os.path.join(agent_dir, "skills"),
            project_skills_dir=os.path.join(agent_dir, "project", "skills"),
            agent_dir=agent_dir,
        )
    return _default_manager


def register_skill_routes(routes) -> None:
    from aiohttp import web

    @routes.get("/livemonitor/skills")
    async def _api_list_skills(_request):
        try:
            return web.json_response({"ok": True, **get_default_skill_manager().list_skills()})
        except Exception as exc:
            log.exception("Failed to list skills")
            return web.json_response({"ok": False, "error": str(exc)}, status=500)

    @routes.post("/livemonitor/skills/upload")
    async def _api_upload_skills(request):
        try:
            reader = await request.multipart()
            rel_paths: list[str] = []
            files_raw: list[tuple[str, bytes]] = []
            while True:
                part = await reader.next()
                if part is None:
                    break
                if part.name == "paths":
                    val = (await part.text()).strip()
                    rel_paths.append(val)
                elif part.name == "files":
                    fn = part.filename or "SKILL.md"
                    buf = bytearray()
                    while True:
                        chunk = await part.read_chunk(65536)
                        if not chunk:
                            break
                        buf.extend(chunk)
                        if len(buf) > MAX_EXTRACT_BYTES:
                            return web.json_response({"ok": False, "error": "单个文件超出 200 MB 上限"}, status=400)
                    files_raw.append((fn, bytes(buf)))

            if not files_raw:
                return web.json_response({"ok": False, "error": "请选择要上传的文件夹、.zip 或 SKILL.md"}, status=400)

            mgr = get_default_skill_manager()
            all_imported: list[dict] = []
            non_zip_entries: list[tuple[str, bytes]] = []

            for idx, (fn, data) in enumerate(files_raw):
                rel = rel_paths[idx] if idx < len(rel_paths) and rel_paths[idx] else fn
                if fn.lower().endswith(".zip") and len(files_raw) == 1:
                    res = mgr.import_zip_bytes(data, fn)
                    return web.json_response({"ok": True, **res})
                elif fn.lower().endswith(".zip"):
                    res = mgr.import_zip_bytes(data, fn)
                    all_imported.extend(res["imported"])
                else:
                    non_zip_entries.append((rel, data))

            if non_zip_entries:
                res = mgr.import_file_entries(non_zip_entries)
                all_imported.extend(res["imported"])

            return web.json_response({"ok": True, "imported": all_imported, "state": mgr.list_skills()})
        except ValueError as exc:
            return web.json_response({"ok": False, "error": str(exc)}, status=400)
        except Exception as exc:
            log.exception("Failed to upload skills")
            return web.json_response({"ok": False, "error": f"上传解析失败：{exc}"}, status=500)

    @routes.post("/livemonitor/skills/toggle")
    async def _api_toggle_skill(request):
        try:
            body = await request.json()
            name = str(body.get("name") or "").strip()
            enabled = bool(body.get("enabled", True))
            state = get_default_skill_manager().toggle_skill(name, enabled)
            return web.json_response({"ok": True, "state": state})
        except ValueError as exc:
            return web.json_response({"ok": False, "error": str(exc)}, status=400)
        except Exception as exc:
            log.exception("Failed to toggle skill")
            return web.json_response({"ok": False, "error": str(exc)}, status=500)

    @routes.delete("/livemonitor/skills/{name}")
    async def _api_delete_skill(request):
        try:
            name = request.match_info.get("name", "")
            state = get_default_skill_manager().delete_skill(name)
            return web.json_response({"ok": True, "state": state})
        except ValueError as exc:
            return web.json_response({"ok": False, "error": str(exc)}, status=400)
        except Exception as exc:
            log.exception("Failed to delete skill")
            return web.json_response({"ok": False, "error": str(exc)}, status=500)
