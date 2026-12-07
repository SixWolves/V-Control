# V-Control Lite (Versão Embarcada — Raspberry Pi 4)

Versão leve e otimizada do **V-Control**, projetada para rodar 100% localmente em hardware embarcado de baixo custo (**Raspberry Pi 4 Model B** ou SBCs equivalentes), utilizando **sensor ultrassônico HC-SR04** como gatilho obrigatório e **câmera USB local (Logitech C270 / V4L2)**.

## Arquitetura e Tecnologias

- **Detecção de placas:** YOLOv8 exportado automaticamente para **NCNN** (`imgsz=320`, C++ otimizado para instruções ARM NEON).
- **Reconhecimento de caracteres (OCR):** `fast-plate-ocr` rodando em **ONNX Runtime** (modelo especializado em placas veiculares).
- **Visão computacional:** OpenCV (correção de perspectiva/inclinação, CLAHE no canal de luminância LAB e detecção visual HSV da faixa azul Mercosul).
- **Validação de placas brasileiras:** suporte a padrão **Antigo (`LLLNNNN`)** e **Mercosul (`LLLNLNN`)** com correção posicional pré-validação e cache em RAM.
- **Sensoriamento:** HC-SR04 nos pinos GPIO BCM (`TRIG = GPIO 23`, `ECHO = GPIO 24`) com modo *Standby* para economia de CPU (e simulação manual via tecla `[Espaço]` em PCs sem GPIO).
- **Persistência e Interface:** SQLite local (`registro_portaria.db`), fotos dos condutores autorizados em `fotos_condutores/` e interface desktop em Tkinter (`styles.py`).

## Instalação

### Raspberry Pi 4 (Raspberry Pi OS / Linux)

```bash
cd v-control-lite
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
python3 main.py
```

### Windows (Desenvolvimento / Testes)

```powershell
cd v-control-lite
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python main.py
```

> Na primeira execução com acesso à internet, o sistema baixa o modelo ONNX do `fast-plate-ocr` e exporta `license_plate_detector.pt` para NCNN (`license_plate_detector_ncnn_model/`) automaticamente.

## Configuração (`.env`)

A aba **Configurações** salva automaticamente os parâmetros no arquivo `v-control-lite/.env`:

```env
CAMERA_RESOLUCAO="640x480"
ULTRASONIC_DISTANCIA_CM=150
ULTRASONIC_FRAMES=1
OCR_CONFIANCA_MIN=0.50
ULTRASONIC_TRIG_PIN=23
ULTRASONIC_ECHO_PIN=24
```
