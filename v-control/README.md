# V-Control (Edição Comercial — Mini PC)

Versão comercial do **V-Control**, projetada para operar em **Mini PCs** (Windows ou Linux — ex.: Intel N100 ou Core i5) com interface moderna em **CustomTkinter**, arquitetura modular e suporte a **1 ou 2 câmeras** (USB ou IP/RTSP).

## Cenários Suportados

- **Caso 1 — Portão Único (1 Câmera):** 1 câmera monitorando entrada e saída com alternância automática de movimento (`ENTRADA` / `SAÍDA`).
- **Caso 2 — Portão Duplo (2 Câmeras):** 2 câmeras simultâneas lado a lado, com **Câmera 1 dedicada à ENTRADA** e **Câmera 2 dedicada à SAÍDA**.

## Recursos Principais

- **Interface moderna em CustomTkinter:** tema **Escuro/Claro**, sidebar lateral, cards de KPIs do dia (Acessos, Entradas, Saídas, Visitantes), painel lateral de **Condutores Autorizados** com foto arredondada e alertas visuais para visitantes.
- **Motor LPR otimizado para Mini PC:** **YOLOv8** (com aceleração automática em **OpenVINO** quando disponível em CPUs Intel, ou PyTorch) + **`fast-plate-ocr`** em **ONNX Runtime**, pré-processamento geométrico/CLAHE em LAB e correção posicional **Antiga vs. Mercosul** via HSV + cache em RAM.
- **Disparo inteligente sem sensor externo:** detecção leve de movimento por vídeo (ou modo contínuo / leitura manual sob demanda pela tecla `[Espaço]` ou botão na câmera).
- **Histórico com busca e exportação CSV:** filtros por placa/morador/câmera/data e tipo (`ENTRADA` / `SAÍDA`), com exportação direta para planilha `.csv`.
- **Gestão de Moradores e Condutores:** CRUD completo com telefone, veículo/cor, múltiplos condutores por placa e fotos armazenadas localmente em `fotos_condutores/`.
- **Configurações em tempo real:** troca entre Caso 1 e Caso 2, fontes USB ou RTSP por câmera, resolução, confiança OCR, cooldown e nome do condomínio salvos automaticamente em `vcontrol_config.json`.

## Estrutura Modular

```text
v-control/
├── main.py              # Ponto de entrada
├── config.py            # Configurações persistidas em JSON
├── database.py          # SQLite (moradores, registros, KPIs, exportação CSV)
├── camera_manager.py    # Captura multithread USB/RTSP + detector de movimento
├── lpr_engine.py        # YOLOv8 (OpenVINO/PyTorch) + fast-plate-ocr (ONNX)
├── ui/
│   ├── theme.py         # Paleta Dark/Light e utilitários de avatar
│   ├── app.py           # Janela principal com sidebar e navegação
│   ├── monitoramento.py # Tela ao vivo (1 ou 2 câmeras) + Condutores Autorizados
│   ├── historico.py     # Histórico pesquisável + Exportar CSV
│   ├── moradores.py     # CRUD de Moradores e Condutores
│   └── configuracoes.py # Painel de configurações comerciais
├── license_plate_detector.pt
└── requirements.txt
```

## Instalação e Execução

```powershell
cd v-control
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt
python main.py
```

> **Dica para Mini PCs Intel (N100 / Core i5):** instale também `pip install openvino` para exportar e rodar o YOLOv8 com aceleração Intel OpenVINO automaticamente.
