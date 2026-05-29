"""
VoxCPM Platform - TTS Engine Wrapper
封装VoxCPM核心推理能力，支持批量推理、长文本分段、流式合成
"""
import os
import sys
import time
import re
import tempfile
import threading
import numpy as np
import soundfile as sf
from pathlib import Path
from typing import Optional, Generator, Tuple, List
from queue import Queue
from dataclasses import dataclass, field

# 将VoxCPM源码加入路径
VOXCPM_ROOT = str(Path(__file__).parent.parent.parent.parent / "VoxCPM" / "src")
if VOXCPM_ROOT not in sys.path:
    sys.path.insert(0, VOXCPM_ROOT)


@dataclass
class TTSRequest:
    """TTS请求参数"""
    text: str
    control: str = ""
    reference_audio: Optional[str] = None
    prompt_audio: Optional[str] = None
    prompt_text: str = ""
    cfg_value: float = 2.0
    dit_steps: int = 10
    normalize: bool = False
    denoise: bool = False
    speed: float = 1.0
    output_format: str = "wav"
    sample_rate: int = 48000


@dataclass
class TTSResult:
    """TTS生成结果"""
    audio_path: str
    duration_ms: int
    sample_rate: int
    rtf: float
    processing_time_ms: int


class TTSEngine:
    """VoxCPM TTS推理引擎"""

    def __init__(self, model_path: str = None, device: str = "auto"):
        self.model_path = model_path
        self.device = device
        self._model = None
        self._lock = threading.Lock()
        self._loading = False
        self._loaded = False

    @property
    def is_loaded(self):
        return self._loaded

    def load_model(self, model_id: str = "openbmb/VoxCPM2"):
        """加载模型（线程安全）"""
        with self._lock:
            if self._loaded:
                return
            if self._loading:
                raise RuntimeError("模型正在加载中，请稍候...")
            self._loading = True

        try:
            import voxcpm
            from backend.core.model_manager import get_local_model_path
            
            # Resolve local model path to prevent Hugging Face Hub API online checks
            local_path = get_local_model_path(model_id)
            if local_path and os.path.isdir(local_path):
                print(f"检测到本地模型，直接从本地路径加载: {local_path}", file=sys.stderr)
                model_to_load = local_path
            else:
                model_to_load = model_id

            t0 = time.time()
            self._model = voxcpm.VoxCPM.from_pretrained(
                hf_model_id=model_to_load,
                device=self.device,
                optimize=True,
            )
            load_time = time.time() - t0
            print(f"模型加载完成，耗时 {load_time:.1f} 秒", file=sys.stderr)
            self._loaded = True
        finally:
            self._loading = False

    def generate(self, req: TTSRequest) -> TTSResult:
        """单条文本合成"""
        with self._lock:
            if not self._loaded:
                raise RuntimeError("模型尚未加载，请先调用 load_model()")

            t0 = time.time()

            # 长文本分段处理
            segments = self._split_text(req.text)
            if len(segments) == 1:
                audio_path = self._generate_single(req, segments[0])
            else:
                audio_path = self._generate_long_text(req, segments)

        processing_time = int((time.time() - t0) * 1000)

        # 获取音频时长
        try:
            audio_data, sr = sf.read(audio_path)
            duration_ms = int(len(audio_data) / sr * 1000)
        except Exception:
            duration_ms = 0
            sr = req.sample_rate

        rtf = processing_time / max(duration_ms, 1)

        return TTSResult(
            audio_path=audio_path,
            duration_ms=duration_ms,
            sample_rate=sr,
            rtf=round(rtf, 4),
            processing_time_ms=processing_time,
        )

    def generate_streaming(self, req: TTSRequest) -> Generator[np.ndarray, None, None]:
        """流式合成，逐块yield音频数据"""
        if not self._loaded:
            raise RuntimeError("模型尚未加载")

        segments = self._split_text(req.text)
        for seg in segments:
            for chunk in self._generate_single_streaming(req, seg):
                yield chunk

    def _split_text(self, text: str, max_chars: int = 500) -> List[str]:
        """长文本智能分段"""
        text = text.strip()
        if len(text) <= max_chars:
            return [text]

        segments = []
        # 按段落分割
        paragraphs = re.split(r'\n{2,}', text)
        current = ""

        for para in paragraphs:
            para = para.strip()
            if not para:
                continue

            if len(current) + len(para) + 2 <= max_chars:
                current = current + "\n" + para if current else para
            else:
                if current:
                    segments.append(current)
                # 如果单段超过max_chars，按句子分割
                if len(para) > max_chars:
                    sentences = re.split(r'(?<=[。！？.!?；;])\s*', para)
                    current = ""
                    for sent in sentences:
                        if len(current) + len(sent) + 1 <= max_chars:
                            current = current + " " + sent if current else sent
                        else:
                            if current:
                                segments.append(current)
                            current = sent
                else:
                    current = para

        if current:
            segments.append(current)

        return segments if segments else [text]

    def _generate_single(self, req: TTSRequest, text: str) -> str:
        """单段文本合成，返回音频文件路径"""
        output_dir = Path(__file__).parent.parent.parent / "data" / "audio"
        output_dir.mkdir(parents=True, exist_ok=True)

        filename = f"tts_{int(time.time()*1000)}.{req.output_format}"
        output_path = str(output_dir / filename)

        # Prepend control instructions in parentheses as per VoxCPM design
        actual_text = f"({req.control}){text}" if req.control else text

        wav_array = self._model.generate(
            text=actual_text,
            prompt_wav_path=req.prompt_audio,
            reference_wav_path=req.reference_audio,
            prompt_text=req.prompt_text or None,
            cfg_value=req.cfg_value,
            inference_timesteps=req.dit_steps,
            normalize=req.normalize,
            denoise=req.denoise,
            max_len=256,
        )
        if req.speed != 1.0:
            wav_array = self._adjust_speed(wav_array, req.speed)

        sf.write(output_path, wav_array, req.sample_rate)
        return output_path

    def _generate_single_streaming(self, req: TTSRequest, text: str):
        """流式单段合成"""
        # Prepend control instructions in parentheses
        actual_text = f"({req.control}){text}" if req.control else text

        wav_gen = self._model.generate_streaming(
            text=actual_text,
            prompt_wav_path=req.prompt_audio,
            reference_wav_path=req.reference_audio,
            prompt_text=req.prompt_text or None,
            cfg_value=req.cfg_value,
            inference_timesteps=req.dit_steps,
            normalize=req.normalize,
            denoise=req.denoise,
        )

        for chunk in wav_gen:
            if isinstance(chunk, tuple):
                chunk = chunk[0]
            if hasattr(chunk, 'numpy'):
                chunk = chunk.numpy()
            if hasattr(chunk, 'squeeze'):
                chunk = chunk.squeeze()
            yield chunk

    def _generate_long_text(self, req: TTSRequest, segments: List[str]) -> str:
        """长文本分段合成并拼接"""
        output_dir = Path(__file__).parent.parent.parent / "data" / "audio"
        output_dir.mkdir(parents=True, exist_ok=True)

        all_audio = []
        for seg in segments:
            # Prepend control instructions in parentheses
            actual_text = f"({req.control}){seg}" if req.control else seg

            wav_array = self._model.generate(
                text=actual_text,
                prompt_wav_path=req.prompt_audio,
                reference_wav_path=req.reference_audio,
                prompt_text=req.prompt_text or None,
                cfg_value=req.cfg_value,
                inference_timesteps=req.dit_steps,
                normalize=req.normalize,
                denoise=req.denoise,
                max_len=256,
            )
            all_audio.append(wav_array)

        # 拼接音频
        combined = np.concatenate(all_audio)
        if req.speed != 1.0:
            combined = self._adjust_speed(combined, req.speed)

        filename = f"tts_{int(time.time()*1000)}.{req.output_format}"
        output_path = str(output_dir / filename)
        sf.write(output_path, combined, req.sample_rate)
        return output_path

    def _adjust_speed(self, audio: np.ndarray, speed: float) -> np.ndarray:
        """调整音频速度（简单重采样实现）"""
        if speed == 1.0:
            return audio
        indices = np.arange(0, len(audio), speed)
        indices = indices[indices < len(audio)].astype(int)
        return audio[indices]


# 全局引擎实例
_engine: Optional[TTSEngine] = None
_engine_lock = threading.Lock()


def get_engine(device: str = "auto", model_id: str = "openbmb/VoxCPM2") -> TTSEngine:
    """获取全局TTS引擎实例（懒加载）"""
    global _engine
    if _engine is None:
        with _engine_lock:
            if _engine is None:
                _engine = TTSEngine(device=device)
                _engine.load_model(model_id)
    return _engine
