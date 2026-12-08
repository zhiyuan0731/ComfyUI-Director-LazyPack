"""Smart Dynamic Multi-Image (0..9) & Multi-Video (0..3) Upload Nodes + Qwen-2.1 Multi-Image Encoder."""

from __future__ import annotations

import hashlib
import json
import logging
import math
import os
from typing import Any

import comfy.model_management as mm
import comfy.utils
import folder_paths
import nodes
import torch
from comfy_api.latest import InputImpl

log = logging.getLogger("ComfyUI-LiveMonitor-SmartGallery")


def _parse_media_list(media_json: str, max_count: int) -> list[str]:
    cnt = max(0, int(max_count))
    if cnt == 0:
        return []
    try:
        raw = json.loads(media_json or "[]")
        if not isinstance(raw, list):
            return []
    except Exception:
        return []
    picked: list[str] = []
    for item in raw[:cnt]:
        if isinstance(item, dict):
            fname = str(item.get("name") or item.get("file") or "").strip()
        else:
            fname = str(item or "").strip()
        if fname:
            picked.append(fname)
    return picked


def _concat_video_soundtracks(tracks: list[tuple[dict[str, Any] | None, float]]) -> dict[str, Any] | None:
    has_any_real = any(t[0] is not None and isinstance(t[0].get("waveform"), torch.Tensor) and t[0]["waveform"].numel() > 0 for t in tracks)
    if not has_any_real:
        return None
    target_sr = 44100
    for aud, _ in tracks:
        if aud is not None and int(aud.get("sample_rate") or 0) > 0:
            target_sr = int(aud["sample_rate"])
            break
    parts: list[torch.Tensor] = []
    for aud, dur_s in tracks:
        need_len = max(1, int(round(max(0.1, dur_s) * target_sr)))
        if aud is None or not isinstance(aud.get("waveform"), torch.Tensor) or aud["waveform"].numel() == 0:
            parts.append(torch.zeros((1, 2, need_len), dtype=torch.float32))
            continue
        wf = aud["waveform"].detach().cpu().float()
        if wf.ndim == 2:
            wf = wf.unsqueeze(0)
        sr = int(aud.get("sample_rate") or target_sr)
        if sr != target_sr:
            import comfy.audio
            wf = comfy.audio.resample(wf, sr, target_sr)
        if wf.shape[1] == 1:
            wf = wf.repeat(1, 2, 1)
        elif wf.shape[1] > 2:
            wf = wf[:, :2, :]
        wf = wf[:1]
        if wf.shape[-1] >= need_len:
            wf = wf[..., :need_len]
        else:
            pad = torch.zeros((1, 2, need_len - wf.shape[-1]), dtype=torch.float32)
            wf = torch.cat([wf, pad], dim=-1)
        parts.append(wf)
    return {"waveform": torch.cat(parts, dim=-1).contiguous(), "sample_rate": target_sr}


def _scale_frames_to_megapixels(frames: torch.Tensor, megapixels: float, step: int = 32) -> torch.Tensor:
    if frames.numel() <= 0 or megapixels <= 0:
        return frames[..., :3]
    b, h, w, _ = frames.shape
    total_px = float(megapixels) * 1024.0 * 1024.0
    scale = math.sqrt(total_px / max(1.0, float(w * h)))
    new_w = max(step, int(round((w * scale) / step)) * step)
    new_h = max(step, int(round((h * scale) / step)) * step)
    if new_w == w and new_h == h:
        return frames[..., :3].contiguous()
    nchw = frames[..., :3].movedim(-1, 1).contiguous()
    scaled = comfy.utils.common_upscale(nchw, new_w, new_h, "area", "disabled")
    return scaled.movedim(1, -1).contiguous()


def _hash_media_state(slot_count: int, media_json: str, extra: str = "") -> str:
    h = hashlib.sha256()
    h.update(f"{int(slot_count)}|{extra}|{media_json}".encode("utf-8", errors="ignore"))
    for fname in _parse_media_list(media_json, slot_count):
        try:
            if folder_paths.exists_annotated_filepath(fname):
                p = folder_paths.get_annotated_filepath(fname)
                st = os.stat(p)
                h.update(f"|{fname}:{st.st_mtime_ns}:{st.st_size}".encode("utf-8", errors="ignore"))
        except Exception:
            pass
    return h.hexdigest()


class SmartMultiImageUpload:
    """Two-in-One Dynamic Multi-Image Uploader (0..9 slots + multi-file drag/batch upload)."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "slot_count": (
                    "INT",
                    {
                        "default": 1,
                        "min": 0,
                        "max": 9,
                        "step": 1,
                        "tooltip": "选择要上传的参考图片张数（0~9张）：选几张就自动展开几个图片框，也可直接点下方『+ 批量多选上传』一次导入多张！",
                    },
                ),
                "media_json": ("STRING", {"default": "[]", "multiline": False}),
            }
        }

    RETURN_TYPES = ("MMX_IMAGE_LIST", "IMAGE", "INT")
    RETURN_NAMES = ("image_list", "first_image", "count")
    FUNCTION = "load_images"
    CATEGORY = "SmartGallery/Upload"

    @classmethod
    def IS_CHANGED(cls, slot_count: int = 1, media_json: str = "[]"):
        return _hash_media_state(slot_count, media_json)

    def load_images(self, slot_count: int = 1, media_json: str = "[]"):
        fnames = _parse_media_list(media_json, min(9, max(0, int(slot_count))))
        loader = nodes.LoadImage()
        loaded: list[torch.Tensor] = []
        for fname in fnames:
            if not folder_paths.exists_annotated_filepath(fname):
                log.warning("SmartMultiImageUpload: skipping missing file %r", fname)
                continue
            img_t, _ = loader.load_image(fname)
            if isinstance(img_t, torch.Tensor) and img_t.numel() > 0:
                if img_t.ndim == 3:
                    img_t = img_t.unsqueeze(0)
                loaded.append(img_t[:1, ..., :3].contiguous().float())
        first_img = loaded[0] if loaded else None
        return (loaded, first_img, len(loaded))


class SmartMultiVideoUpload:
    """Two-in-One Dynamic Multi-Video Uploader (0..3 slots + auto-downscale + preview)."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "slot_count": (
                    "INT",
                    {
                        "default": 1,
                        "min": 0,
                        "max": 3,
                        "step": 1,
                        "tooltip": "选择要上传的参考视频段数（0~3段）：设 0 段自动收起视频框（纯靠人物多角度照片生视频）；设 1~3 段动态展开视频槽位！",
                    },
                ),
                "target_megapixels": (
                    "FLOAT",
                    {
                        "default": 0.25,
                        "min": 0.10,
                        "max": 1.50,
                        "step": 0.05,
                        "tooltip": "自动轻量化参考视频分辨率（0.25MP 提纯动作省显存；0.42MP 保留源视频构图细节）。",
                    },
                ),
                "media_json": ("STRING", {"default": "[]", "multiline": False}),
            }
        }

    RETURN_TYPES = ("MMX_VIDEO_LIST", "AUDIO", "INT")
    RETURN_NAMES = ("video_list", "first_video_audio", "count")
    FUNCTION = "load_videos"
    CATEGORY = "SmartGallery/Upload"

    @classmethod
    def IS_CHANGED(cls, slot_count: int = 1, target_megapixels: float = 0.25, media_json: str = "[]"):
        return _hash_media_state(slot_count, media_json, extra=f"{float(target_megapixels):.3f}")

    def load_videos(self, slot_count: int = 1, target_megapixels: float = 0.25, media_json: str = "[]"):
        fnames = _parse_media_list(media_json, min(3, max(0, int(slot_count))))
        dtype = mm.intermediate_dtype()
        device = mm.intermediate_device()
        loaded_vids: list[torch.Tensor] = []
        soundtracks: list[tuple[dict[str, Any] | None, float]] = []

        for fname in fnames:
            if not folder_paths.exists_annotated_filepath(fname):
                log.warning("SmartMultiVideoUpload: skipping missing video %r", fname)
                continue
            vpath = folder_paths.get_annotated_filepath(fname)
            comp = InputImpl.VideoFromFile(vpath).get_components()
            frames = comp.images
            if isinstance(frames, torch.Tensor) and frames.shape[0] > 0:
                scaled = _scale_frames_to_megapixels(frames.float(), float(target_megapixels), step=32)
                loaded_vids.append(scaled.to(device=device, dtype=dtype))
                fps_val = float(getattr(comp, "frame_rate", 0.0) or 24.0)
                dur_s = float(frames.shape[0]) / max(1.0, fps_val)
                soundtracks.append((comp.audio, dur_s))

        merged_audio = _concat_video_soundtracks(soundtracks)
        return (loaded_vids, merged_audio, len(loaded_vids))


class QwenImage21SmartEncode:
    """Encodes 1..9 reference images (<image1>..<image9>) from SmartMultiImageUpload for Qwen-Image-2.1."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "clip": ("CLIP",),
                "prompt": ("STRING", {"multiline": True, "default": ""}),
                "negative_prompt": ("STRING", {"multiline": True, "default": ""}),
                "resolution": ("INT", {"default": 1024, "min": 0, "max": 4096, "step": 32}),
            },
            "optional": {
                "vae": ("VAE",),
                "image_list": ("MMX_IMAGE_LIST",),
                "single_image": ("IMAGE",),
            },
        }

    RETURN_TYPES = ("CONDITIONING", "CONDITIONING", "LATENT")
    RETURN_NAMES = ("positive", "negative", "latent")
    FUNCTION = "encode"
    CATEGORY = "QwenImage/Multi-Ref"

    def encode(
        self,
        clip,
        prompt: str,
        negative_prompt: str,
        resolution: int = 1024,
        vae=None,
        image_list: list[torch.Tensor] | None = None,
        single_image: torch.Tensor | None = None,
    ):
        te_cls = nodes.NODE_CLASS_MAPPINGS["TextEncodeQwenImage21"]
        imgs_dict: dict[str, torch.Tensor] = {}
        items = list(image_list or [])
        if not items and single_image is not None:
            items = [single_image]
        for idx, im in enumerate(items[:16]):
            if isinstance(im, torch.Tensor) and im.numel() > 0:
                imgs_dict[f"image_{idx + 1}"] = im
        out = te_cls.execute(
            clip=clip,
            prompt=prompt,
            negative_prompt=negative_prompt,
            vae=vae,
            resolution=int(resolution),
            images=imgs_dict,
        )
        return tuple(out.args)


class SmartOptionalAudioUpload:
    """Optional Custom Audio Uploader (0..1 slot) with Automatic Reference Video Audio Fallback."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "slot_count": (
                    "INT",
                    {
                        "default": 0,
                        "min": 0,
                        "max": 1,
                        "step": 1,
                        "tooltip": "0 首 = 自动无损提取参考视频自带原声（默认）；1 首 = 上传自定义音频替代视频原声（若未选文件仍自动回退提取视频原声）。",
                    },
                ),
                "media_json": ("STRING", {"default": "[]", "multiline": False}),
            },
            "optional": {
                "fallback_video_audio": ("AUDIO",),
            },
        }

    RETURN_TYPES = ("AUDIO",)
    RETURN_NAMES = ("audio",)
    FUNCTION = "load_audio"
    CATEGORY = "SmartGallery/Upload"

    @classmethod
    def IS_CHANGED(cls, slot_count: int = 0, media_json: str = "[]", fallback_video_audio=None):
        return _hash_media_state(slot_count, media_json)

    def load_audio(
        self,
        slot_count: int = 0,
        media_json: str = "[]",
        fallback_video_audio: dict[str, Any] | None = None,
    ):
        fnames = _parse_media_list(media_json, min(1, max(0, int(slot_count))))
        for fname in fnames:
            if not folder_paths.exists_annotated_filepath(fname):
                log.warning("SmartOptionalAudioUpload: missing custom audio %r, falling back to video audio", fname)
                continue
            try:
                from comfy_extras.nodes_audio import load as load_pcm

                apath = folder_paths.get_annotated_filepath(fname)
                waveform, sample_rate = load_pcm(apath)
                return ({"waveform": waveform.unsqueeze(0), "sample_rate": int(sample_rate)},)
            except Exception as exc:
                log.warning("SmartOptionalAudioUpload: failed to decode %r (%s), falling back to video audio", fname, exc)
        return (fallback_video_audio,)


SMART_GALLERY_NODE_MAPPINGS = {
    "SmartMultiImageUpload": SmartMultiImageUpload,
    "SmartMultiVideoUpload": SmartMultiVideoUpload,
    "SmartOptionalAudioUpload": SmartOptionalAudioUpload,
    "QwenImage21SmartEncode": QwenImage21SmartEncode,
}

SMART_GALLERY_DISPLAY_MAPPINGS = {
    "SmartMultiImageUpload": "二合一智能多图上传卡 (0~9张动态槽位 / 批量多选)",
    "SmartMultiVideoUpload": "二合一智能多视频上传卡 (0~3段动态槽位 / 自动轻量化)",
    "SmartOptionalAudioUpload": "二合一智能音频选择卡 (可选传配乐 / 无音频自动提取视频原声)",
    "QwenImage21SmartEncode": "Qwen-2.1 智能多图正负提示词编码器 (<image1~9>)",
}
