"""Transcrição com o tempo de cada palavra (faster-whisper), na própria máquina, sem serviço pago."""
import subprocess
import numpy as np


def transcrever(arq, modelo):
    from faster_whisper import WhisperModel
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", arq, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    segs, _ = WhisperModel(modelo, device="cpu", compute_type="int8").transcribe(np.frombuffer(raw, np.float32), language="pt", word_timestamps=True, beam_size=5,
                                                                                condition_on_previous_text=False, vad_filter=False)
    return [[w.word.strip(), round(w.start, 2), round(w.end, 2)] for s in segs for w in s.words or []]
