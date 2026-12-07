import json
from dataclasses import dataclass, asdict
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CONFIG_FILE = BASE_DIR / "vcontrol_config.json"
FOTOS_DIR = BASE_DIR / "fotos_condutores"
DB_FILE = BASE_DIR / "vcontrol_comercial.db"


@dataclass
class AppConfig:
    # Caso 1: "unico" (1 câmera faz Entrada/Saída)
    # Caso 2: "duplo" (Câmera 1 = Entrada dedicada, Câmera 2 = Saída dedicada)
    modo_operacao: str = "unico"

    # Câmera 1 (Entrada/Saída no Caso 1 | Entrada no Caso 2)
    cam1_tipo: str = "usb"         # "usb" ou "rtsp"
    cam1_fonte: str = "0"          # Índice USB ("0", "1"...) ou URL RTSP ("rtsp://...")
    cam1_rotulo: str = "Portão Principal (Entrada / Saída)"

    # Câmera 2 (Ativa no Caso 2: Saída dedicada)
    cam2_tipo: str = "usb"         # "usb" ou "rtsp"
    cam2_fonte: str = "1"
    cam2_rotulo: str = "Portão de Saída"

    # Parâmetros de vídeo e LPR (otimizados para Mini PC x86)
    resolucao: str = "1280x720"
    fps_alvo: int = 20
    confianca_ocr: float = 0.55
    confianca_yolo: float = 0.30
    modo_deteccao: str = "movimento"   # "movimento" (automático inteligente), "continuo" ou "manual"
    sensibilidade_movimento: float = 1.6  # % de pixels em movimento para disparar LPR
    intervalo_leitura_seg: float = 0.6    # Intervalo mínimo entre análises por câmera
    cooldown_registro_seg: int = 45       # Evita duplicar registro da mesma placa em poucos segundos
    tempo_exibicao_placa_seg: int = 8

    # Interface e identificação do cliente
    nome_condominio: str = "V-Control Portaria Inteligente"
    tema_aparencia: str = "Dark"   # "Dark" ou "Light"

    def parse_resolucao(self):
        try:
            parte = str(self.resolucao).split()[0].lower()
            w_s, h_s = parte.split("x")
            return int(w_s), int(h_s)
        except Exception:
            return 1280, 720

    def salvar(self):
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(asdict(self), f, ensure_ascii=False, indent=2)

    @classmethod
    def carregar(cls):
        FOTOS_DIR.mkdir(exist_ok=True)
        if CONFIG_FILE.exists():
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    dados = json.load(f)
                campos_validos = {k: v for k, v in dados.items() if k in cls.__dataclass_fields__}
                return cls(**campos_validos)
            except Exception as e:
                print(f"[Config] Aviso ao carregar configuração ({e}). Usando padrões.")
        cfg = cls()
        cfg.salvar()
        return cfg
