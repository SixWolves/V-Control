# V-Control

Plataforma de monitoramento e controle de acesso veicular com reconhecimento automático de placas (ALPR/LPR) e visão computacional.

O repositório está organizado em **duas edições independentes**:

| Pasta | Edição | Público / Hardware | Status |
| :--- | :--- | :--- | :--- |
| [`v-control-lite/`](./v-control-lite) | **V-Control Lite** | **Sistemas embarcados de baixo custo** (Raspberry Pi 4 Model B, sensor ultrassônico HC-SR04 e webcam USB) | Operacional (NCNN + ONNX) |
| [`v-control/`](./v-control) | **V-Control** *(Comercial)* | **Versão comercial escalável** voltada a condomínios, empresas e estacionamentos (arquitetura profissional, nuvem, operação 24h e LGPD) | Em desenvolvimento |

---

## Estrutura do Repositório

```text
V-Control/
├── v-control-lite/        # Versão embarcada leve (Raspberry Pi 4 + HC-SR04 + YOLOv8 NCNN + fast-plate-ocr ONNX)
├── v-control/             # Versão comercial profissional (em construção)
├── .gitignore
└── README.md
```

## Branches do Repositório

- **`main`**: estrutura principal organizada em `v-control-lite/` e `v-control/`.
- **`raspberry-pi4`**: snapshot original da versão embarcada referenciada no artigo do TCC.
- **`legacy-pc`**: histórico da versão inicial voltada a PCs/notebooks (PyTorch + EasyOCR).

## Como começar

- Para executar a **versão embarcada (Raspberry Pi 4 / baixo custo)**, consulte [`v-control-lite/README.md`](./v-control-lite/README.md).
- Para acompanhar a evolução da **versão comercial**, consulte [`v-control/README.md`](./v-control/README.md).
