import os
import re
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np
from ultralytics import YOLO
from fast_plate_ocr import LicensePlateRecognizer

from config import BASE_DIR


class LPREngine:
    """Motor LPR comercial otimizado para Mini PC x86 (Windows/Linux):
    - Detecção: YOLOv8 (prioriza OpenVINO em CPUs Intel, fallback automático para ONNX ou .pt)
    - OCR: fast-plate-ocr em ONNX Runtime
    - Pré-processamento geométrico + contraste CLAHE em LAB + correção posicional Antiga/Mercosul via HSV.
    """

    def __init__(self, placas_cache_ref: set):
        self.placas_cache = placas_cache_ref
        self.padrao_antigo = re.compile(r"^[A-Z]{3}[0-9]{4}$")
        self.padrao_mercosul = re.compile(r"^[A-Z]{3}[0-9][A-Z][0-9]{2}$")
        self.clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))

        self.backend_yolo = "PyTorch"
        self.modelo_ocr_nome = ""
        self.ocr_color_mode = "rgb"
        self.pronto = False
        self.erro_inicializacao = ""

        self.modelo_yolo = None
        self.ocr = None
        self.executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="VControl_LPR")

    def inicializar_async(self, on_ready=None):
        def _worker():
            try:
                self.modelo_yolo = self._carregar_yolo()
                self.ocr, self.ocr_color_mode = self._carregar_ocr()
                self._aquecer()
                self.pronto = True
            except Exception as e:
                self.erro_inicializacao = str(e)
                print(f"[LPR] Erro ao carregar modelos: {e}")
            finally:
                if on_ready:
                    on_ready(self.pronto, self.erro_inicializacao)

        self.executor.submit(_worker)

    def _carregar_yolo(self):
        pt_path = BASE_DIR / "license_plate_detector.pt"
        if not pt_path.exists():
            # Fallback para raiz/lite caso usuário não tenha copiado manualmente
            alt_pt = BASE_DIR.parent / "v-control-lite" / "license_plate_detector.pt"
            if alt_pt.exists():
                pt_path = alt_pt

        ov_dir = BASE_DIR / "license_plate_detector_openvino_model"
        if ov_dir.exists() and ov_dir.is_dir():
            try:
                self.backend_yolo = "OpenVINO"
                print(f"[LPR] Carregando YOLOv8 OpenVINO: {ov_dir.name}")
                return YOLO(str(ov_dir), task="detect")
            except Exception as e:
                print(f"[LPR] Aviso OpenVINO ({e}), usando .pt...")

        modelo_pt = YOLO(str(pt_path))
        # Tenta exportar para OpenVINO automaticamente se a biblioteca openvino estiver instalada
        try:
            import openvino  # noqa: F401
            print("[LPR] Exportando YOLOv8 para OpenVINO (imgsz=640) para aceleração em Mini PC Intel...")
            exportado = modelo_pt.export(format="openvino", imgsz=640)
            if exportado and Path(exportado).exists():
                self.backend_yolo = "OpenVINO"
                return YOLO(str(exportado), task="detect")
        except Exception:
            pass

        self.backend_yolo = "PyTorch"
        print(f"[LPR] YOLOv8 carregado em PyTorch: {pt_path.name}")
        return modelo_pt

    def _carregar_ocr(self):
        modelo_env = os.environ.get("OCR_MODEL_NAME", "").strip()
        candidatos = [m for m in [modelo_env, "cct-xs-v2-global-model", "cct-xs-v1-global-model"] if m]
        ultimo_erro = None
        for nome in candidatos:
            try:
                ocr = LicensePlateRecognizer(nome, providers=["CPUExecutionProvider"])
                color_mode = str(getattr(getattr(ocr, "config", None), "image_color_mode", "rgb")).lower()
                self.modelo_ocr_nome = nome
                print(f"[LPR] fast-plate-ocr carregado: {nome} (ONNX | {color_mode})")
                return ocr, color_mode
            except Exception as e:
                ultimo_erro = e
        raise RuntimeError(f"Falha ao carregar fast-plate-ocr ({candidatos}): {ultimo_erro}")

    def _aquecer(self):
        dummy_f = np.zeros((480, 640, 3), dtype=np.uint8)
        self.modelo_yolo(dummy_f, imgsz=640 if self.backend_yolo == "OpenVINO" else 480, conf=0.5, verbose=False)
        dummy_c = np.zeros((64, 160, 3), dtype=np.uint8)
        self._rodar_ocr(dummy_c)
        print("[LPR] Modelos pré-aquecidos com sucesso!")

    def encerrar(self):
        self.executor.shutdown(wait=False, cancel_futures=True)

    # --- PRÉ-PROCESSAMENTO E CORREÇÃO ---
    def _detectar_tipo_placa_visual(self, crop_bgr) -> str:
        try:
            if crop_bgr is None or crop_bgr.size == 0:
                return "auto"
            h, w = crop_bgr.shape[:2]
            if h < 12 or w < 24:
                return "auto"
            faixa_topo = crop_bgr[0:max(4, int(h * 0.32)), 0:w]
            hsv = cv2.cvtColor(faixa_topo, cv2.COLOR_BGR2HSV)
            mascara_azul = cv2.inRange(hsv, np.array([95, 55, 45]), np.array([135, 255, 255]))
            proporcao = float(np.count_nonzero(mascara_azul)) / float(mascara_azul.size)
            if proporcao >= 0.08:
                return "mercosul"
            if proporcao < 0.02:
                return "antiga"
        except Exception:
            pass
        return "auto"

    def _ordenar_pontos(self, pts):
        rect = np.zeros((4, 2), dtype="float32")
        s = pts.sum(axis=1)
        rect[0] = pts[np.argmin(s)]
        rect[2] = pts[np.argmax(s)]
        diff = np.diff(pts, axis=1)
        rect[1] = pts[np.argmin(diff)]
        rect[3] = pts[np.argmax(diff)]
        return rect

    def _corrigir_geometria(self, crop_bgr):
        img = crop_bgr
        ch, cw = img.shape[:2]
        if ch < 15 or cw < 30:
            return img
        try:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            bordas = cv2.Canny(cv2.GaussianBlur(gray, (3, 3), 0), 50, 150)

            contornos, _ = cv2.findContours(bordas, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            area_total = float(ch * cw)
            for cnt in sorted(contornos, key=cv2.contourArea, reverse=True)[:3]:
                if cv2.contourArea(cnt) < 0.45 * area_total:
                    break
                approx = cv2.approxPolyDP(cnt, 0.03 * cv2.arcLength(cnt, True), True)
                if len(approx) == 4:
                    rect = self._ordenar_pontos(approx.reshape(4, 2).astype("float32"))
                    dst = np.array([[0, 0], [cw - 1, 0], [cw - 1, ch - 1], [0, ch - 1]], dtype="float32")
                    M = cv2.getPerspectiveTransform(rect, dst)
                    img = cv2.warpPerspective(img, M, (cw, ch), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
                    bordas = cv2.Canny(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), 50, 150)
                    break

            linhas = cv2.HoughLinesP(bordas, 1, np.pi / 180.0, threshold=max(18, cw // 4), minLineLength=max(20, cw // 3), maxLineGap=10)
            if linhas is not None:
                angulos = []
                for linha in linhas:
                    x1, y1, x2, y2 = linha[0]
                    if x2 != x1:
                        ang = np.degrees(np.arctan2(y2 - y1, x2 - x1))
                        if -22.0 <= ang <= 22.0:
                            angulos.append(ang)
                if angulos:
                    ang_med = float(np.median(angulos))
                    if 0.8 <= abs(ang_med) <= 22.0:
                        M_rot = cv2.getRotationMatrix2D((cw // 2, ch // 2), ang_med, 1.0)
                        img = cv2.warpAffine(img, M_rot, (cw, ch), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        except Exception:
            pass
        return img

    def _preprocessar_crop(self, crop_bgr):
        alinhado = self._corrigir_geometria(crop_bgr)
        ch, cw = alinhado.shape[:2]
        if cw < 180 or ch < 48:
            fator = min(2.5, max(220.0 / max(1, cw), 56.0 / max(1, ch)))
            alinhado = cv2.resize(alinhado, (int(round(cw * fator)), int(round(ch * fator))), interpolation=cv2.INTER_CUBIC)
        elif cw > 360:
            escala = 360.0 / cw
            alinhado = cv2.resize(alinhado, (360, max(48, int(round(ch * escala)))), interpolation=cv2.INTER_AREA)

        lab = cv2.cvtColor(alinhado, cv2.COLOR_BGR2LAB)
        l_ch, a_ch, b_ch = cv2.split(lab)
        l_clahe = self.clahe.apply(l_ch)
        l_nitido = cv2.addWeighted(l_clahe, 1.25, cv2.GaussianBlur(l_clahe, (3, 3), 0), -0.25, 0)
        return cv2.cvtColor(cv2.merge((l_nitido, a_ch, b_ch)), cv2.COLOR_LAB2BGR)

    def corrigir_caracteres(self, texto: str, tipo_placa: str = "auto") -> str:
        texto = re.sub(r"[^A-Z0-9]", "", texto.upper())
        if len(texto) != 7:
            return texto
        lista = list(texto)
        num_p_letra = {"0": "O", "1": "I", "2": "Z", "4": "A", "5": "S", "6": "G", "7": "T", "8": "B"}
        letra_p_num = {"O": "0", "Q": "0", "D": "0", "I": "1", "L": "1", "Z": "2", "A": "4", "S": "5", "G": "6", "T": "7", "B": "8"}

        for i in range(3):
            if lista[i] in num_p_letra:
                lista[i] = num_p_letra[lista[i]]
        if lista[3] in letra_p_num:
            lista[3] = letra_p_num[lista[3]]
        for i in range(5, 7):
            if lista[i] in letra_p_num:
                lista[i] = letra_p_num[lista[i]]

        c4 = lista[4]
        c4_letra = num_p_letra.get(c4, c4)
        c4_num = letra_p_num.get(c4, c4)

        cand_mercosul = "".join(lista[:4] + [c4_letra] + lista[5:])
        cand_antiga = "".join(lista[:4] + [c4_num] + lista[5:])

        if cand_mercosul != cand_antiga:
            ex_m = cand_mercosul in self.placas_cache
            ex_a = cand_antiga in self.placas_cache
            if ex_m and not ex_a:
                return cand_mercosul
            if ex_a and not ex_m:
                return cand_antiga

        if tipo_placa == "mercosul" and c4_letra.isalpha():
            lista[4] = c4_letra
        elif tipo_placa == "antiga" and c4_num.isdigit():
            lista[4] = c4_num
        return "".join(lista)

    def _rodar_ocr(self, crop_bgr):
        img_ocr = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2GRAY) if self.ocr_color_mode == "grayscale" else cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2RGB)
        saida = self.ocr.run(img_ocr, return_confidence=True)
        resultados = []
        if isinstance(saida, tuple) and len(saida) == 2:
            for txt, prob_arr in zip(saida[0], saida[1]):
                txt_s = str(txt)
                arr = np.asarray(prob_arr, dtype=np.float32).flatten()
                validos = [float(p) for ch, p in zip(txt_s, arr) if ch.isalnum()]
                conf = float(np.mean(validos)) if validos else (float(np.mean(arr)) if arr.size else 0.0)
                resultados.append((txt_s, conf))
        elif isinstance(saida, list):
            for item in saida:
                if hasattr(item, "plate"):
                    txt_s = str(item.plate)
                    cp = getattr(item, "char_probs", None)
                    if cp is not None:
                        arr = np.asarray(cp, dtype=np.float32).flatten()
                        validos = [float(p) for ch, p in zip(txt_s, arr) if ch.isalnum()]
                        conf = float(np.mean(validos)) if validos else (float(np.mean(arr)) if arr.size else 0.0)
                    else:
                        conf = 1.0
                    resultados.append((txt_s, conf))
                elif isinstance(item, str):
                    resultados.append((item, 1.0))
        return resultados

    def _avaliar(self, resultados, tipo_visual: str, conf_min: float):
        for txt, conf in resultados:
            limpo = "".join(c for c in txt if c.isalnum()).upper()
            if len(limpo) != 7 or conf < conf_min:
                continue
            corrigido = self.corrigir_caracteres(limpo, tipo_placa=tipo_visual)
            if self.padrao_antigo.match(corrigido) or self.padrao_mercosul.match(corrigido):
                return corrigido, conf
        return "", 0.0

    def analisar_frame(self, frame_bgr, conf_yolo: float = 0.30, conf_ocr: float = 0.55):
        """Analisa um frame completo e retorna dict com placa, confiança, bbox normalizada (0..1) e latência."""
        t0 = time.time()
        resp = {
            "placa": "",
            "confianca": 0.0,
            "bbox_norm": None,  # (x1/w, y1/h, x2/w, y2/h)
            "latencia_ms": 0.0,
        }
        if not self.pronto or frame_bgr is None or frame_bgr.size == 0:
            return resp

        h_f, w_f = frame_bgr.shape[:2]
        imgsz = 640 if self.backend_yolo == "OpenVINO" else 480
        preds = self.modelo_yolo(frame_bgr, conf=conf_yolo, imgsz=imgsz, verbose=False)

        melhor_crop = None
        melhor_conf = -1.0
        melhor_bbox = None

        for r in preds:
            for box in r.boxes:
                conf = float(box.conf[0])
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                bw, bh = x2 - x1, y2 - y1
                if bw > 30 and bh > 15 and conf > melhor_conf:
                    melhor_conf = conf
                    pw, ph = int(bw * 0.05), int(bh * 0.04)
                    ax1, ay1 = max(0, x1 - pw), max(0, y1 - ph)
                    ax2, ay2 = min(w_f, x2 + pw), min(h_f, y2 + ph)
                    melhor_crop = frame_bgr[ay1:ay2, ax1:ax2]
                    melhor_bbox = (ax1 / float(w_f), ay1 / float(h_f), ax2 / float(w_f), ay2 / float(h_f))

        if melhor_crop is not None and melhor_crop.size > 0:
            resp["bbox_norm"] = melhor_bbox
            tipo_visual = self._detectar_tipo_placa_visual(melhor_crop)
            crop_proc = self._preprocessar_crop(melhor_crop)

            placa, conf = self._avaliar(self._rodar_ocr(crop_proc), tipo_visual, conf_ocr)
            if not placa:
                placa, conf = self._avaliar(self._rodar_ocr(melhor_crop), tipo_visual, conf_ocr)

            resp["placa"] = placa
            resp["confianca"] = conf

        resp["latencia_ms"] = (time.time() - t0) * 1000.0
        return resp
