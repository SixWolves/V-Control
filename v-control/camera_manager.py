import os
import sys
import time
import threading
import cv2
import numpy as np

# Garante transporte TCP estável quando o usuário configurar câmeras IP/RTSP
os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", "rtsp_transport;tcp")


class CameraStream:
    """Thread dedicada para captura de uma câmera (USB ou IP/RTSP) com reconexão automática
    e detecção leve de movimento para disparar LPR sem depender de sensor externo no Mini PC."""

    def __init__(self, cam_id: str, rotulo: str, tipo: str, fonte: str, largura: int, altura: int, fps_alvo: int = 20, tipo_movimento_fixo: str = None):
        self.cam_id = cam_id
        self.rotulo = rotulo
        self.tipo = tipo  # "usb" ou "rtsp"
        self.fonte = fonte
        self.largura = largura
        self.altura = altura
        self.fps_alvo = fps_alvo
        self.tipo_movimento_fixo = tipo_movimento_fixo  # None (alterna), "ENTRADA" ou "SAÍDA"

        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._frame = None
        self._online = False
        self._fps_real = 0.0
        self._prev_gray_small = None
        self._movimento_pct = 0.0
        self._thread = None

    def iniciar(self):
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop_captura, name=f"Cam_{self.cam_id}", daemon=True)
        self._thread.start()

    def parar(self):
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.5)

    def _abrir_capture(self):
        if self.tipo == "rtsp":
            cap = cv2.VideoCapture(str(self.fonte).strip(), cv2.CAP_FFMPEG)
            if cap.isOpened():
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            return cap

        # Câmera USB local (DirectShow no Windows, V4L2 no Linux)
        try:
            idx = int(str(self.fonte).strip())
        except ValueError:
            idx = 0

        backends = [cv2.CAP_DSHOW, cv2.CAP_ANY] if sys.platform.startswith("win") else [cv2.CAP_V4L2, cv2.CAP_ANY]
        for backend in backends:
            cap = cv2.VideoCapture(idx, backend)
            if cap.isOpened():
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.largura)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.altura)
                cap.set(cv2.CAP_PROP_FPS, self.fps_alvo)
                return cap
            cap.release()
        return cv2.VideoCapture(idx)

    def _calcular_movimento(self, frame) -> float:
        """Calcula o percentual de variação de pixels em baixa resolução (160x90) com custo < 0.3 ms."""
        small = cv2.resize(frame, (160, 90), interpolation=cv2.INTER_NEAREST)
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (5, 5), 0)
        if self._prev_gray_small is None:
            self._prev_gray_small = gray
            return 0.0
        diff = cv2.absdiff(self._prev_gray_small, gray)
        self._prev_gray_small = gray
        _, mask = cv2.threshold(diff, 22, 255, cv2.THRESH_BINARY)
        return (float(np.count_nonzero(mask)) / float(mask.size)) * 100.0

    def _loop_captura(self):
        cap = self._abrir_capture()
        t_ant = time.time()
        try:
            while not self._stop_event.is_set():
                if cap is None or not cap.isOpened():
                    with self._lock:
                        self._online = False
                    time.sleep(2.0)
                    if self._stop_event.is_set():
                        break
                    cap = self._abrir_capture()
                    continue

                ret, frame = cap.read()
                if not ret or frame is None:
                    with self._lock:
                        self._online = False
                    cap.release()
                    time.sleep(1.0)
                    continue

                agora = time.time()
                dt = agora - t_ant
                t_ant = agora
                fps_inst = (1.0 / dt) if dt > 0 else 0.0
                mov = self._calcular_movimento(frame)

                with self._lock:
                    self._frame = frame
                    self._online = True
                    self._movimento_pct = mov
                    self._fps_real = (0.85 * self._fps_real) + (0.15 * fps_inst)

                time.sleep(0.002)
        finally:
            if cap is not None and cap.isOpened():
                cap.release()

    def obter_estado(self):
        """Retorna (online, frame_copy_ou_None, fps_real, movimento_pct)."""
        with self._lock:
            if not self._online or self._frame is None:
                return False, None, 0.0, 0.0
            return True, self._frame.copy(), self._fps_real, self._movimento_pct
