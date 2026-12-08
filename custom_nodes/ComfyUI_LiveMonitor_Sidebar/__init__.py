"""ComfyUI Right-Hand Live Generation Monitor, Safe Flat-TAE Previewer & Multi-Ref Nodes."""

from __future__ import annotations

import logging
import os
import threading

import comfy.model_management as mm
import comfy.utils
import folder_paths
import latent_preview
import torch
import torch.nn as nn
from comfy.cli_args import LatentPreviewMethod, args

log = logging.getLogger("ComfyUI-LiveMonitor-Sidebar")

_SHARED_VAE_APPROX = r"D:\Comfy-Desktop\ComfyUI-Shared\models\vae_approx"
if os.path.isdir(_SHARED_VAE_APPROX):
    try:
        folder_paths.add_model_folder_path("vae_approx", _SHARED_VAE_APPROX)
    except Exception:
        pass

if args.preview_method == LatentPreviewMethod.NoPreviews:
    args.preview_method = LatentPreviewMethod.TAESD
if latent_preview.default_preview_method == LatentPreviewMethod.NoPreviews:
    latent_preview.default_preview_method = LatentPreviewMethod.TAESD


# =============================================================================
# Safe 24-ch Flat TinyVAE Previewer for MiniMax H3 (taeh3.safetensors)
# Fixes ComfyUI core latent_preview.py calling comfy.sd.VAE() on flat TinyVAE weights
# which left first_stage_model=None -> AttributeError: 'NoneType' has no 'show_progress_bar'
# =============================================================================
_taeh3_lock = threading.Lock()
_taeh3_model: nn.Module | None = None
_taeh3_failed = False


def _build_flat_taeh3_decoder(sd: dict) -> nn.Module:
    from comfy.taesd.taesd import Block, Clamp, conv

    first_k = next(iter(sd))
    if not first_k.split(".")[0].isdigit():
        prefix = first_k.split(".")[0] + "."
        sd = {k[len(prefix) :]: v for k, v in sd.items() if k.startswith(prefix)}

    by_idx: dict[int, dict] = {}
    for k, v in sd.items():
        head, _, rest = k.partition(".")
        if not head.isdigit():
            raise ValueError(f"Unexpected key in flat TAE state_dict: {k}")
        by_idx.setdefault(int(head), {})[rest] = v

    modules = []
    for i in range(max(by_idx) + 1):
        entry = by_idx.get(i)
        if entry is None:
            modules.append(Clamp() if i == 0 else nn.ReLU() if i == 2 else nn.Upsample(scale_factor=2))
        elif "conv.0.weight" in entry:
            w = entry["conv.0.weight"]
            modules.append(Block(w.shape[1], w.shape[0], use_midblock_gn=("pool.0.weight" in entry)))
        elif "weight" in entry:
            w = entry["weight"]
            modules.append(conv(w.shape[1], w.shape[0], bias=("bias" in entry)))
        else:
            raise ValueError(f"Unrecognized flat TAE layer {i}: {sorted(entry)}")

    net = nn.Sequential(*modules)
    net.load_state_dict(sd)
    return net.eval()


class _FlatTaeh3Previewer(latent_preview.LatentPreviewer):
    def __init__(self, net: nn.Module, device: torch.device, dtype: torch.dtype, fallback_fmt):
        self.net = net
        self.device = device
        self.dtype = dtype
        self.fallback = (
            latent_preview.Latent2RGBPreviewer(
                fallback_fmt.latent_rgb_factors,
                fallback_fmt.latent_rgb_factors_bias,
                getattr(fallback_fmt, "latent_rgb_factors_reshape", None),
            )
            if getattr(fallback_fmt, "latent_rgb_factors", None) is not None
            else None
        )

    @torch.inference_mode()
    def decode_latent_to_preview(self, x0):
        try:
            if hasattr(x0, "is_nested") and x0.is_nested:
                x0 = x0.tensors[0]
            elif not isinstance(x0, torch.Tensor) and hasattr(x0, "unbind"):
                parts = x0.unbind()
                if parts:
                    x0 = parts[0]

            if x0.ndim == 5:
                mid_t = int(x0.shape[2]) // 2
                sample_4d = x0[:1, :, mid_t]
            else:
                sample_4d = x0[:1]

            out = self.net(sample_4d.to(device=self.device, dtype=self.dtype))[0, :3].movedim(0, 2).float()
            return latent_preview.preview_to_image(out, do_scale=False)
        except Exception as exc:
            log.debug("Flat taeh3 step preview fallback to Latent2RGB: %s", exc)
            if self.fallback is not None:
                return self.fallback.decode_latent_to_preview(x0)
            return latent_preview.Image.new("RGB", (256, 256))


def _get_safe_taeh3_previewer(device: torch.device, latent_format):
    global _taeh3_model, _taeh3_failed
    dtype = mm.vae_dtype(device, [torch.float16, torch.bfloat16]) if device.type == "cuda" else torch.float32
    if not _taeh3_failed:
        with _taeh3_lock:
            if _taeh3_model is None and not _taeh3_failed:
                try:
                    p = folder_paths.get_full_path("vae_approx", "taeh3.safetensors")
                    if p:
                        sd = comfy.utils.load_torch_file(p, safe_load=True)
                        _taeh3_model = _build_flat_taeh3_decoder(sd).to(device=device, dtype=dtype)
                        log.info("LiveMonitor: initialized safe 24-ch flat taeh3 previewer on %s.", device)
                    else:
                        _taeh3_failed = True
                except Exception as exc:
                    log.warning("LiveMonitor: flat taeh3 load failed (%s), using Latent2RGB.", exc)
                    _taeh3_failed = True
        if _taeh3_model is not None:
            if next(_taeh3_model.parameters()).device != device:
                _taeh3_model = _taeh3_model.to(device=device, dtype=dtype)
            return _FlatTaeh3Previewer(_taeh3_model, device, dtype, latent_format)

    if getattr(latent_format, "latent_rgb_factors", None) is not None:
        return latent_preview.Latent2RGBPreviewer(
            latent_format.latent_rgb_factors,
            latent_format.latent_rgb_factors_bias,
            getattr(latent_format, "latent_rgb_factors_reshape", None),
        )
    return None


if not getattr(latent_preview, "_livemonitor_safe_patched", False):
    _orig_get_previewer = latent_preview.get_previewer

    def _safe_get_previewer(device, latent_format):
        if (
            args.preview_method == LatentPreviewMethod.TAESD
            and getattr(latent_format, "taesd_decoder_name", None) == "taeh3"
        ):
            return _get_safe_taeh3_previewer(device, latent_format)
        try:
            return _orig_get_previewer(device, latent_format)
        except Exception as exc:
            log.warning("LiveMonitor caught previewer init error (%s), falling back to Latent2RGB.", exc)
            if getattr(latent_format, "latent_rgb_factors", None) is not None:
                return latent_preview.Latent2RGBPreviewer(
                    latent_format.latent_rgb_factors,
                    latent_format.latent_rgb_factors_bias,
                    getattr(latent_format, "latent_rgb_factors_reshape", None),
                )
            return None

    latent_preview.get_previewer = _safe_get_previewer
    latent_preview._livemonitor_safe_patched = True


try:
    from aiohttp import web
    from server import PromptServer

    _srv = getattr(PromptServer, "instance", None)
    if _srv is not None and hasattr(_srv, "routes"):

        @_srv.routes.post("/livemonitor/preview_mode")
        async def _set_live_preview_mode(request):
            try:
                body = await request.json()
            except Exception:
                body = {}
            mode_str = str(body.get("mode") or "taesd").strip().lower()
            mapping = {
                "taesd": LatentPreviewMethod.TAESD,
                "latent2rgb": LatentPreviewMethod.Latent2RGB,
                "auto": LatentPreviewMethod.Auto,
                "none": LatentPreviewMethod.NoPreviews,
            }
            chosen = mapping.get(mode_str, LatentPreviewMethod.TAESD)
            args.preview_method = chosen
            latent_preview.default_preview_method = chosen
            return web.json_response({"ok": True, "mode": mode_str})

        @_srv.routes.get("/livemonitor/list_input_media")
        async def _list_input_media(request):
            kind = str(request.query.get("kind") or "image").strip().lower()
            in_dir = folder_paths.get_input_directory()
            all_files = [f for f in os.listdir(in_dir) if os.path.isfile(os.path.join(in_dir, f))] if os.path.isdir(in_dir) else []
            ctypes = ["audio", "video"] if kind == "audio" else (["video"] if kind == "video" else ["image"])
            filtered = sorted(folder_paths.filter_files_content_types(all_files, ctypes))
            return web.json_response({"files": filtered})

        from .skill_manager import register_skill_routes

        register_skill_routes(_srv.routes)

except Exception as exc:
    log.debug("LiveMonitor route registration skipped in headless mode: %s", exc)

from .duration_and_fps_nodes import (
    DURATION_AND_FPS_DISPLAY_MAPPINGS,
    DURATION_AND_FPS_NODE_MAPPINGS,
)
from .smart_gallery_nodes import (
    SMART_GALLERY_DISPLAY_MAPPINGS,
    SMART_GALLERY_NODE_MAPPINGS,
)

NODE_CLASS_MAPPINGS = {**DURATION_AND_FPS_NODE_MAPPINGS, **SMART_GALLERY_NODE_MAPPINGS}
NODE_DISPLAY_NAME_MAPPINGS = {**DURATION_AND_FPS_DISPLAY_MAPPINGS, **SMART_GALLERY_DISPLAY_MAPPINGS}
WEB_DIRECTORY = "./web"

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS", "WEB_DIRECTORY"]
