"""Smart Multi-Ref (1..4 Multi-View Images & 0..3 Videos), Duration Chainer & NVIDIA DLSS Sync Nodes."""

from __future__ import annotations

import math
import re
import sys
from typing import Any

import comfy.utils
import torch

_MISSING = object()


def _get_minimax_helpers():
    """Lazily resolve pack_i2v_group, pack_r2v_group, and frame alignment from MiniMaxH3_Director."""
    for mod_name, mod in list(sys.modules.items()):
        if mod_name.endswith(".director.external_groups") and hasattr(mod, "pack_i2v_group"):
            pkg = mod_name.rsplit(".director.external_groups", 1)[0]
            fl2v_mod = __import__(f"{pkg}.director.fl2v_timeline", fromlist=["_duration_to_minimax_frames"])
            align_mod = __import__(f"{pkg}.director.frame_align", fromlist=["minimax_align_frame_count"])
            return (
                mod.pack_i2v_group,
                mod.pack_r2v_group,
                fl2v_mod._duration_to_minimax_frames,
                align_mod.minimax_align_frame_count,
            )
    import importlib.util
    import os

    custom_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    mmx_init = os.path.join(custom_root, "ComfyUI_MiniMaxH3_Director", "__init__.py")
    spec = importlib.util.spec_from_file_location("ComfyUI_MiniMaxH3_Director", mmx_init)
    mmx_pkg = importlib.util.module_from_spec(spec)
    sys.modules["ComfyUI_MiniMaxH3_Director"] = mmx_pkg
    spec.loader.exec_module(mmx_pkg)
    from ComfyUI_MiniMaxH3_Director.director.external_groups import pack_i2v_group, pack_r2v_group
    from ComfyUI_MiniMaxH3_Director.director.fl2v_timeline import _duration_to_minimax_frames
    from ComfyUI_MiniMaxH3_Director.director.frame_align import minimax_align_frame_count

    return pack_i2v_group, pack_r2v_group, _duration_to_minimax_frames, minimax_align_frame_count


def _split_exact_minimax_frames(total_sec: float, max_seg_sec: float, fps: float = 24.0) -> list[int]:
    """Split target total seconds into balanced 17k+5 frame counts whose sum matches target_sec within ±0.35s."""
    rate = max(1.0, float(fps or 24.0))
    target_f = max(22, int(round(max(1.5, float(total_sec)) * rate)))
    max_raw_f = max(39, int(round(max(3.0, float(max_seg_sec)) * rate)))
    max_k = max(2, min(9, int(round((max_raw_f - 5) / 17.0))))
    max_seg_aligned_f = 17 * max_k + 5

    if target_f <= max_seg_aligned_f + 6:
        num_segs = 1
    else:
        num_segs = max(1, int(math.ceil((target_f - 6) / float(max_seg_aligned_f))))

    total_k = int(round((target_f - 5 * num_segs) / 17.0))
    total_k = max(2 * num_segs, min(max_k * num_segs, total_k))
    q, rem = divmod(total_k, num_segs)
    return [17 * (q + (1 if i < rem else 0)) + 5 for i in range(num_segs)]


def _resize_video_to_hw(frames: torch.Tensor, target_h: int, target_w: int) -> torch.Tensor:
    if int(frames.shape[1]) == int(target_h) and int(frames.shape[2]) == int(target_w):
        return frames
    nchw = frames[..., :3].movedim(-1, 1).contiguous()
    resized = comfy.utils.common_upscale(nchw, int(target_w), int(target_h), "bilinear", "center")
    return resized.movedim(1, -1).contiguous()


def _pingpong_slice_frames(frames: torch.Tensor, start_f: int, count: int) -> torch.Tensor:
    """Slice [start_f : start_f + count] from frames; smoothly ping-pong if shorter than needed."""
    n = int(frames.shape[0])
    if n <= 1:
        return frames[:1].repeat(count, 1, 1, 1)
    if start_f + count <= n:
        return frames[start_f : start_f + count]
    cycle = 2 * (n - 1)
    idx = []
    for t in range(start_f, start_f + count):
        pos = t % cycle
        idx.append(pos if pos < n else cycle - pos)
    idx_t = torch.tensor(idx, dtype=torch.long, device=frames.device)
    return frames.index_select(0, idx_t)


def _slice_or_loop_audio(audio: dict[str, Any] | None, start_sec: float, dur_sec: float) -> dict[str, Any] | None:
    if audio is None or not isinstance(audio, dict) or "waveform" not in audio:
        return None
    wf: torch.Tensor = audio["waveform"]
    sr = int(audio.get("sample_rate") or 44100)
    if wf.ndim == 2:
        wf = wf.unsqueeze(0)
    total_samples = int(wf.shape[-1])
    need_samples = max(int(round(dur_sec * sr)), int(0.25 * sr))
    start_sample = max(0, int(round(start_sec * sr)))
    if total_samples <= 0:
        return {"waveform": torch.zeros((1, 2, need_samples), dtype=torch.float32), "sample_rate": sr}
    if start_sample + need_samples > total_samples:
        repeats = math.ceil((start_sample + need_samples) / total_samples)
        wf = wf.repeat(1, 1, max(1, repeats))
    sliced = wf[..., start_sample : start_sample + need_samples].contiguous()
    return {"waveform": sliced, "sample_rate": sr}


def _clean_unbound_media_tags(text: str, *, max_pic: int, max_vid: int, has_audio: bool) -> str:
    """Cleanly normalize <Picture K>, <Video K>, <Audio K> tags and auto-bind multi-angle <Picture 1..N>."""
    out = str(text or "")

    def _sub_pic(m):
        idx = int(m.group(1))
        return m.group(0) if idx <= max_pic else ("图中主体" if max_pic <= 0 else "<Picture 1>")

    out = re.sub(r"<Picture\s*(\d+)>", _sub_pic, out, flags=re.IGNORECASE)

    # Auto-expand <Picture 1> to <Picture 1>、<Picture 2>... when user uploaded 2..9 multi-angle photos
    if max_pic >= 2 and not re.search(r"<Picture\s*[2-9]>", out, flags=re.IGNORECASE):
        all_pics = "、".join(f"<Picture {i}>" for i in range(1, max_pic + 1))
        out = re.sub(r"<Picture\s*1>", all_pics, out, count=1, flags=re.IGNORECASE)

    if max_vid <= 0:
        out = re.sub(r"[，,、\s]*(?:精准)?(?:模仿|复刻|参考|跟随|与)\s*<Video\s*\d+>[^，。；\n]*", "", out, flags=re.IGNORECASE)
        out = re.sub(r"<Video\s*\d+>", "自然动作", out, flags=re.IGNORECASE)
    else:
        out = re.sub(
            r"<Video\s*(\d+)>",
            lambda m: m.group(0) if int(m.group(1)) <= max_vid else "<Video 1>",
            out,
            flags=re.IGNORECASE,
        )

    if not has_audio:
        out = re.sub(r"<Audio\s*\d+>\s*(?:的)?(?:音乐节拍|节拍|节奏)?", "音乐节拍", out, flags=re.IGNORECASE)
        out = re.sub(r"\s{2,}", " ", out)

    return out.strip()


class MultiImageSelector4:
    """Lazily selects 1..4 reference images for Qwen-Image-2.1 (e.g. person + top + bottom + scene)."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "active_image_count": (
                    "INT",
                    {
                        "default": 1,
                        "min": 1,
                        "max": 4,
                        "step": 1,
                        "tooltip": "选择启用前几张图片（1=仅原图；2=原图+参考图2；3=启用前3张；4=全部4张），未启用的图片自动跳过不占显存！",
                    },
                ),
            },
            "optional": {
                "image_1": ("IMAGE", {"lazy": True}),
                "image_2": ("IMAGE", {"lazy": True}),
                "image_3": ("IMAGE", {"lazy": True}),
                "image_4": ("IMAGE", {"lazy": True}),
            },
        }

    RETURN_TYPES = ("IMAGE", "IMAGE", "IMAGE", "IMAGE")
    RETURN_NAMES = ("image_1", "image_2", "image_3", "image_4")
    FUNCTION = "select_images"
    CATEGORY = "QwenImage/Multi-Ref"

    def check_lazy_status(
        self,
        active_image_count: int = 1,
        image_1=_MISSING,
        image_2=_MISSING,
        image_3=_MISSING,
        image_4=_MISSING,
    ):
        cnt = max(1, min(4, int(active_image_count)))
        slots = [("image_1", image_1), ("image_2", image_2), ("image_3", image_3), ("image_4", image_4)]
        needed = []
        for name, val in slots[:cnt]:
            if val is None:
                needed.append(name)
        return needed

    def select_images(
        self,
        active_image_count: int = 1,
        image_1=_MISSING,
        image_2=_MISSING,
        image_3=_MISSING,
        image_4=_MISSING,
    ):
        cnt = max(1, min(4, int(active_image_count)))
        raw = [image_1, image_2, image_3, image_4]
        out = []
        for i in range(4):
            val = raw[i]
            if i < cnt and val is not _MISSING and val is not None:
                out.append(val)
            else:
                out.append(None)
        return tuple(out)


class MiniMaxH3AutoDurationI2V:
    """1..4 Keyframe Chainer (Single I2V / Start-End FL2V / 3-4 Keyframe One-Take) + Arbitrary Duration."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "prompt": ("STRING", {"multiline": True, "default": ""}),
                "target_total_sec": (
                    "FLOAT",
                    {
                        "default": 5.2,
                        "min": 1.5,
                        "max": 120.0,
                        "step": 0.5,
                        "tooltip": "想要生成的最终视频总秒数（如 5.2 / 10.0 / 15.0 / 30.0 秒），自动无损拆段无缝拼接！",
                    },
                ),
                "max_seg_sec": (
                    "FLOAT",
                    {
                        "default": 5.9,
                        "min": 3.0,
                        "max": 6.6,
                        "step": 0.1,
                    },
                ),
            },
            "optional": {
                "image_list": ("MMX_IMAGE_LIST",),
                "seg2_prompt": ("STRING", {"multiline": True, "default": ""}),
                "seg3_prompt": ("STRING", {"multiline": True, "default": ""}),
            },
        }

    RETURN_TYPES = ("MMX_DIR_GROUP",)
    RETURN_NAMES = ("groups",)
    FUNCTION = "build_groups"
    CATEGORY = "MiniMaxH3/Duration Chainer"

    def build_groups(
        self,
        prompt: str,
        target_total_sec: float = 5.2,
        max_seg_sec: float = 5.9,
        image_list=None,
        seg2_prompt: str = "",
        seg3_prompt: str = "",
    ):
        pack_i2v_group, _, _, _ = _get_minimax_helpers()
        fps = 24.0
        p1 = (prompt or "").strip()
        p2 = (seg2_prompt or "").strip() or p1
        p3 = (seg3_prompt or "").strip() or p2
        prompts = [p1, p2, p3]

        kfs = [im for im in (image_list or [])[:9] if isinstance(im, torch.Tensor) and im.numel() > 0]

        groups = []
        if len(kfs) <= 1:
            f_first = kfs[0] if len(kfs) == 1 else None
            fc_list = _split_exact_minimax_frames(target_total_sec, max_seg_sec, fps=fps)
            for idx, fc in enumerate(fc_list):
                seg_p = prompts[min(idx, len(prompts) - 1)]
                this_first = f_first if idx == 0 else None
                g = pack_i2v_group(
                    prompt=seg_p,
                    duration_sec=fc / fps,
                    first_frame=this_first,
                    last_frame=None,
                )
                g["continuity_from_prev"] = (this_first is None) and (idx > 0)
                groups.append(g)
        else:
            # 2, 3, or 4 keyframes: K_0 -> K_1 [-> K_2 -> K_3]
            # Each transition shares exact boundary keyframe K_t (end of t-1 == start of t),
            # keeping continuity_from_prev=False so Stage 2 3D Refine sharpens every segment!
            num_trans = len(kfs) - 1
            per_trans_sec = min(6.58, max(1.8, float(target_total_sec) / num_trans))
            for t_idx in range(num_trans):
                start_kf = kfs[t_idx]
                end_kf = kfs[t_idx + 1]
                trans_p = prompts[min(t_idx, len(prompts) - 1)]
                fc = _split_exact_minimax_frames(per_trans_sec, 6.6, fps=fps)[0]
                g = pack_i2v_group(
                    prompt=trans_p,
                    duration_sec=fc / fps,
                    first_frame=start_kf,
                    last_frame=end_kf,
                )
                g["continuity_from_prev"] = False
                groups.append(g)

        return (groups,)


class MiniMaxH3AutoDurationR2V:
    """0..4 Multi-Angle Character Images (<Picture 1..4>) + 0..3 Reference Videos (<Video 1..3>) + Auto Duration Chainer."""

    MULTI_VIDEO_MODES = ["多段视频按顺序接力串联", "同屏多路参考 (<Video 1~3>)"]
    DURATION_MODES = ["自动跑满整条参考视频全长", "指定目标总秒数"]

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "prompt": ("STRING", {"multiline": True, "default": ""}),
                "multi_video_mode": (cls.MULTI_VIDEO_MODES, {"default": "多段视频按顺序接力串联"}),
                "duration_mode": (cls.DURATION_MODES, {"default": "自动跑满整条参考视频全长"}),
                "target_total_sec": (
                    "FLOAT",
                    {
                        "default": 6.0,
                        "min": 1.5,
                        "max": 120.0,
                        "step": 0.5,
                        "tooltip": "当选择「指定目标总秒数」或「视频上传卡选 0 段（纯人物三维照片生视频）」时的最终视频总秒数！",
                    },
                ),
                "max_seg_sec": (
                    "FLOAT",
                    {
                        "default": 5.9,
                        "min": 3.0,
                        "max": 6.6,
                        "step": 0.1,
                    },
                ),
                "ref_image_size": (["max", "1536", "1280", "1024", "match"], {"default": "max"}),
            },
            "optional": {
                "image_list": ("MMX_IMAGE_LIST",),
                "video_list": ("MMX_VIDEO_LIST",),
                "ref_video_1": ("IMAGE",),
                "ref_audio_0": ("AUDIO",),
                "seg2_prompt": ("STRING", {"multiline": True, "default": ""}),
                "seg3_prompt": ("STRING", {"multiline": True, "default": ""}),
            },
        }

    RETURN_TYPES = ("MMX_DIR_GROUP", "AUDIO")
    RETURN_NAMES = ("groups", "synced_audio")
    FUNCTION = "build_r2v_groups"
    CATEGORY = "MiniMaxH3/Duration Chainer"

    def build_r2v_groups(
        self,
        prompt: str,
        multi_video_mode: str = "多段视频按顺序接力串联",
        duration_mode: str = "自动跑满整条参考视频全长",
        target_total_sec: float = 6.0,
        max_seg_sec: float = 5.9,
        ref_image_size: str = "max",
        image_list=None,
        video_list=None,
        ref_video_1: torch.Tensor | None = None,
        ref_audio_0: dict[str, Any] | None = None,
        seg2_prompt: str = "",
        seg3_prompt: str = "",
    ):
        _, pack_r2v_group, _, _ = _get_minimax_helpers()
        fps = 24.0

        picked_imgs = [im for im in (image_list or [])[:9] if isinstance(im, torch.Tensor) and int(im.shape[0]) > 0]
        if video_list is not None and isinstance(video_list, (list, tuple)):
            picked_vids = [vd for vd in video_list[:3] if isinstance(vd, torch.Tensor) and int(vd.shape[0]) > 0]
        elif isinstance(ref_video_1, torch.Tensor) and int(ref_video_1.shape[0]) > 0:
            picked_vids = [ref_video_1]
        else:
            picked_vids = []
        r_imgs = {idx: im for idx, im in enumerate(picked_imgs)}

        is_seq_video = multi_video_mode == "多段视频按顺序接力串联"
        concat_vid = None
        if picked_vids and is_seq_video:
            h0, w0 = int(picked_vids[0].shape[1]), int(picked_vids[0].shape[2])
            aligned = [picked_vids[0][..., :3]] + [_resize_video_to_hw(v, h0, w0) for v in picked_vids[1:]]
            concat_vid = torch.cat(aligned, dim=0) if len(aligned) > 1 else aligned[0]

        max_vid_tag = (1 if is_seq_video else len(picked_vids)) if picked_vids else 0
        has_aud = ref_audio_0 is not None and isinstance(ref_audio_0, dict) and "waveform" in ref_audio_0

        # IMPORTANT: Do NOT inject BGM/vocals into MiniMaxH3 ref_audios (<Audio 1>)!
        # Feeding vocal music into ref_audios triggers voice-cloning / AI prompt reading AND pulls visual identity
        # toward vocal gender on beat drops (e.g. f=46). Instead, keep ref_audios={} for pure visual identity lock
        # and mux the 100% lossless original video/BGM soundtrack directly onto synced_audio -> CreateVideo!
        p1 = _clean_unbound_media_tags(prompt, max_pic=len(picked_imgs), max_vid=max_vid_tag, has_audio=False)
        p2_raw = (seg2_prompt or "").strip()
        p3_raw = (seg3_prompt or "").strip()
        p2 = _clean_unbound_media_tags(p2_raw, max_pic=len(picked_imgs), max_vid=max_vid_tag, has_audio=False) if p2_raw else p1
        p3 = _clean_unbound_media_tags(p3_raw, max_pic=len(picked_imgs), max_vid=max_vid_tag, has_audio=False) if p3_raw else p2
        if not p1:
            p1 = p2 = p3 = "真实电影级高清实拍画面，人物动作自然舒展，五官清晰稳定。"

        if duration_mode == "自动跑满整条参考视频全长" and picked_vids:
            if concat_vid is not None:
                total_s = max(1.5, float(concat_vid.shape[0]) / fps)
            else:
                total_s = max(1.5, max(float(v.shape[0]) for v in picked_vids) / fps)
        else:
            total_s = max(1.5, float(target_total_sec))

        fc_list = _split_exact_minimax_frames(total_s, max_seg_sec, fps=fps)

        groups = []
        cursor_f = 0
        for idx, fc in enumerate(fc_list):
            seg_p = p1 if idx == 0 else (p2 if idx == 1 else p3)
            seg_dur_exact = fc / fps

            r_vids = {}
            if picked_vids:
                if concat_vid is not None:
                    r_vids[0] = _pingpong_slice_frames(concat_vid, cursor_f, fc)
                else:
                    for v_idx, vd in enumerate(picked_vids):
                        r_vids[v_idx] = _pingpong_slice_frames(vd, cursor_f, fc)

            r_auds = {}
            if has_aud:
                sliced_a = _slice_or_loop_audio(ref_audio_0, cursor_f / fps, seg_dur_exact)
                if sliced_a is not None:
                    r_auds[0] = sliced_a

            g = pack_r2v_group(
                prompt=seg_p,
                duration_sec=seg_dur_exact,
                ref_image_size=ref_image_size,
                ref_images=r_imgs,
                ref_videos=r_vids,
                ref_video_audios={},
                ref_audios={},
            )
            g["continuity_from_prev"] = idx > 0
            groups.append(g)
            cursor_f += fc

        total_exact_sec = max(0.5, cursor_f / fps)
        if has_aud:
            synced_full_audio = _slice_or_loop_audio(ref_audio_0, 0.0, total_exact_sec)
        else:
            synced_full_audio = {
                "waveform": torch.zeros((1, 2, int(round(total_exact_sec * 44100))), dtype=torch.float32),
                "sample_rate": 44100,
            }

        return (groups, synced_full_audio)


class RTXVideoAISwitch:
    """Single 1-click lazy switch for 8视频超清: chooses raw video (instant RTX hardware) vs AI-restored video (images+fps+audio)."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "raw_images": ("IMAGE",),
                "raw_fps": ("FLOAT", {"forceInput": True}),
                "enable_ai_restore": (
                    "BOOLEAN",
                    {
                        "default": False,
                        "tooltip": "默认关闭=纯英伟达 RTX 5080 硬件秒级无损超清（零改脸、极速出片）；开启=先调用 AI 视频大模型重绘修复极度模糊老片，再送入 RTX 4K + DLSS 补帧。",
                    },
                ),
            },
            "optional": {
                "raw_audio": ("AUDIO",),
                "ai_images": ("IMAGE", {"lazy": True}),
                "ai_fps": ("FLOAT", {"forceInput": True, "lazy": True}),
                "ai_audio": ("AUDIO", {"lazy": True}),
            },
        }

    RETURN_TYPES = ("IMAGE", "FLOAT", "AUDIO")
    RETURN_NAMES = ("images", "fps", "audio")
    FUNCTION = "route_video"
    CATEGORY = "NVIDIA RTX/Audio Sync"

    def check_lazy_status(
        self,
        raw_images,
        raw_fps: float,
        enable_ai_restore: bool,
        raw_audio=None,
        ai_images=_MISSING,
        ai_fps=_MISSING,
        ai_audio=_MISSING,
    ):
        if not enable_ai_restore:
            return []
        needed = []
        if ai_images is None:
            needed.append("ai_images")
        if ai_fps is None:
            needed.append("ai_fps")
        if ai_audio is None:
            needed.append("ai_audio")
        return needed

    def route_video(
        self,
        raw_images: torch.Tensor,
        raw_fps: float = 24.0,
        enable_ai_restore: bool = False,
        raw_audio=None,
        ai_images=_MISSING,
        ai_fps=_MISSING,
        ai_audio=_MISSING,
    ):
        if enable_ai_restore and ai_images is not _MISSING and ai_images is not None:
            fps = float(ai_fps) if (ai_fps is not _MISSING and ai_fps) else float(raw_fps or 24.0)
            aud = ai_audio if (ai_audio is not _MISSING and ai_audio is not None) else raw_audio
            return (ai_images, fps, aud)
        return (raw_images, float(raw_fps or 24.0), raw_audio)


class RTXFrameGenAudioSync:
    """Lazily switches between base VSR frames and DLSS interpolated frames while multiplying FPS to keep audio 100% synced."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "base_images": ("IMAGE",),
                "source_fps": ("FLOAT", {"forceInput": True}),
                "enable_dlss_frame_gen": (
                    "BOOLEAN",
                    {
                        "default": True,
                        "tooltip": "开启=启用英伟达 RTX 5080 DLSS 光学补帧（如24帧秒升48帧 / 30帧升60帧丝滑高刷，自动倍增成片帧率保持原声严丝合缝同步）；关闭=仅做4K超分保持原帧率。",
                    },
                ),
                "multiplier": ("INT", {"default": 2, "min": 2, "max": 16, "step": 1}),
            },
            "optional": {
                "dlss_images": ("IMAGE", {"lazy": True}),
            },
        }

    RETURN_TYPES = ("IMAGE", "FLOAT")
    RETURN_NAMES = ("images", "synced_fps")
    FUNCTION = "select_and_sync"
    CATEGORY = "NVIDIA RTX/Audio Sync"

    def check_lazy_status(
        self,
        base_images,
        source_fps: float,
        enable_dlss_frame_gen: bool,
        multiplier: int,
        dlss_images=_MISSING,
    ):
        if enable_dlss_frame_gen and dlss_images is None:
            return ["dlss_images"]
        return []

    def select_and_sync(
        self,
        base_images: torch.Tensor,
        source_fps: float = 24.0,
        enable_dlss_frame_gen: bool = True,
        multiplier: int = 2,
        dlss_images=_MISSING,
    ):
        fps = float(source_fps) if source_fps and source_fps > 0 else 24.0
        if enable_dlss_frame_gen and dlss_images is not _MISSING and dlss_images is not None:
            return (dlss_images, fps * int(max(2, multiplier)))
        return (base_images, fps)


DURATION_AND_FPS_NODE_MAPPINGS = {
    "MultiImageSelector4": MultiImageSelector4,
    "MiniMaxH3AutoDurationI2V": MiniMaxH3AutoDurationI2V,
    "MiniMaxH3AutoDurationR2V": MiniMaxH3AutoDurationR2V,
    "RTXVideoAISwitch": RTXVideoAISwitch,
    "RTXFrameGenAudioSync": RTXFrameGenAudioSync,
}

DURATION_AND_FPS_DISPLAY_MAPPINGS = {
    "MultiImageSelector4": "多参考图数量自主选择器 (1~4张按需启用)",
    "MiniMaxH3AutoDurationI2V": "多关键帧 (1~4张) & 自由总时长无缝拼接器",
    "MiniMaxH3AutoDurationR2V": "三维多角度人像 (0~4张) + 多视频 (0~3段) & 自由总时长拼接器",
    "RTXVideoAISwitch": "英伟达视频超清：AI重绘修复一键开关",
    "RTXFrameGenAudioSync": "英伟达 DLSS 补帧开关与音画同步锁",
}
