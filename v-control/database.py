import csv
import shutil
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from config import DB_FILE, FOTOS_DIR, BASE_DIR


class DatabaseManager:
    """Camada de persistência comercial em SQLite com cache em RAM O(1) para placas cadastradas."""

    def __init__(self, db_path: Path = DB_FILE):
        self.db_path = Path(db_path)
        FOTOS_DIR.mkdir(exist_ok=True)
        self.placas_cache = set()
        self._init_db()

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_db(self):
        with self._connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS moradores (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nome TEXT NOT NULL,
                    unidade TEXT NOT NULL,
                    placa TEXT NOT NULL,
                    veiculo TEXT DEFAULT '',
                    telefone TEXT DEFAULT '',
                    foto_path TEXT DEFAULT '',
                    criado_em TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS registros (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    placa TEXT NOT NULL,
                    tipo TEXT NOT NULL,
                    data TEXT NOT NULL,
                    hora TEXT NOT NULL,
                    vinculo TEXT NOT NULL,
                    camera TEXT DEFAULT 'Câmera 1',
                    confianca REAL DEFAULT 0.0,
                    categoria TEXT DEFAULT 'VISITANTE'
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_moradores_placa ON moradores(placa)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_registros_placa ON registros(placa)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_registros_data ON registros(data)")
        self.atualizar_cache_placas()

    def atualizar_cache_placas(self):
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute("SELECT DISTINCT placa FROM moradores")
            self.placas_cache = {row[0] for row in cur.fetchall() if row[0]}

    def copiar_foto_local(self, origem_path: str, placa: str) -> str:
        if not origem_path:
            return ""
        origem = Path(origem_path)
        if not origem.exists():
            return ""
        ext = origem.suffix.lower() or ".jpg"
        nome_destino = f"{placa}_{int(time.time() * 1000)}{ext}"
        destino = FOTOS_DIR / nome_destino
        shutil.copy2(origem, destino)
        return str(Path("fotos_condutores") / nome_destino)

    def resolver_caminho_foto(self, foto_path: str):
        if not foto_path:
            return None
        p = Path(foto_path)
        if not p.is_absolute():
            p = BASE_DIR / p
        return p if p.exists() else None

    # --- MORADORES / CONDUTORES ---
    def listar_moradores(self, filtro: str = ""):
        with self._connect() as conn:
            cur = conn.cursor()
            if filtro.strip():
                like = f"%{filtro.strip()}%"
                cur.execute(
                    """SELECT id, nome, unidade, placa, COALESCE(veiculo, ''), COALESCE(telefone, ''), COALESCE(foto_path, '')
                       FROM moradores
                       WHERE nome LIKE ? OR unidade LIKE ? OR placa LIKE ? OR veiculo LIKE ?
                       ORDER BY placa ASC, nome ASC""",
                    (like, like, like, like),
                )
            else:
                cur.execute(
                    """SELECT id, nome, unidade, placa, COALESCE(veiculo, ''), COALESCE(telefone, ''), COALESCE(foto_path, '')
                       FROM moradores
                       ORDER BY placa ASC, nome ASC"""
                )
            return cur.fetchall()

    def buscar_morador_por_id(self, id_morador: int):
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                "SELECT id, nome, unidade, placa, COALESCE(veiculo, ''), COALESCE(telefone, ''), COALESCE(foto_path, '') FROM moradores WHERE id = ?",
                (id_morador,),
            )
            return cur.fetchone()

    def buscar_condutores_por_placa(self, placa: str):
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                "SELECT nome, unidade, COALESCE(veiculo, ''), COALESCE(telefone, ''), COALESCE(foto_path, '') FROM moradores WHERE placa = ? ORDER BY id ASC",
                (placa,),
            )
            return cur.fetchall()

    def inserir_morador(self, nome: str, unidade: str, placa: str, veiculo: str, telefone: str, foto_origem: str):
        foto_rel = self.copiar_foto_local(foto_origem, placa) if foto_origem else ""
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO moradores (nome, unidade, placa, veiculo, telefone, foto_path) VALUES (?, ?, ?, ?, ?, ?)",
                (nome, unidade, placa, veiculo, telefone, foto_rel),
            )
        self.atualizar_cache_placas()

    def atualizar_morador(self, id_morador: int, nome: str, unidade: str, placa: str, veiculo: str, telefone: str, foto_origem: str = ""):
        with self._connect() as conn:
            if foto_origem:
                foto_rel = self.copiar_foto_local(foto_origem, placa)
                conn.execute(
                    "UPDATE moradores SET nome=?, unidade=?, placa=?, veiculo=?, telefone=?, foto_path=? WHERE id=?",
                    (nome, unidade, placa, veiculo, telefone, foto_rel, id_morador),
                )
            else:
                conn.execute(
                    "UPDATE moradores SET nome=?, unidade=?, placa=?, veiculo=?, telefone=? WHERE id=?",
                    (nome, unidade, placa, veiculo, telefone, id_morador),
                )
        self.atualizar_cache_placas()

    def excluir_morador(self, id_morador: int):
        with self._connect() as conn:
            conn.execute("DELETE FROM moradores WHERE id = ?", (id_morador,))
        self.atualizar_cache_placas()

    # --- REGISTROS DE ACESSO ---
    def inferir_tipo_movimento(self, placa: str) -> str:
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute("SELECT tipo FROM registros WHERE placa = ? ORDER BY id DESC LIMIT 1", (placa,))
            row = cur.fetchone()
            return "SAÍDA" if row and row[0] == "ENTRADA" else "ENTRADA"

    def registrar_movimento(self, placa: str, vinculo: str, categoria: str, camera: str, confianca: float, tipo_fixo: str = None) -> str:
        agora = datetime.now()
        tipo = tipo_fixo if tipo_fixo in ("ENTRADA", "SAÍDA") else self.inferir_tipo_movimento(placa)
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO registros (placa, tipo, data, hora, vinculo, camera, confianca, categoria)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (placa, tipo, agora.strftime("%d/%m/%Y"), agora.strftime("%H:%M:%S"), vinculo, camera, float(confianca), categoria),
            )
        return tipo

    def listar_registros(self, filtro_texto: str = "", filtro_tipo: str = "TODOS", limite: int = 500):
        conds = []
        params = []
        if filtro_texto.strip():
            like = f"%{filtro_texto.strip()}%"
            conds.append("(placa LIKE ? OR vinculo LIKE ? OR camera LIKE ? OR data LIKE ?)")
            params.extend([like, like, like, like])
        if filtro_tipo in ("ENTRADA", "SAÍDA"):
            conds.append("tipo = ?")
            params.append(filtro_tipo)

        where = f"WHERE {' AND '.join(conds)}" if conds else ""
        sql = f"""
            SELECT id, placa, tipo, data, hora, camera, confianca, categoria, vinculo
            FROM registros
            {where}
            ORDER BY id DESC
            LIMIT ?
        """
        params.append(limite)
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(sql, params)
            return cur.fetchall()

    def estatisticas_hoje(self):
        hoje = datetime.now().strftime("%d/%m/%Y")
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM registros WHERE data = ?", (hoje,))
            total_hoje = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM registros WHERE data = ? AND tipo = 'ENTRADA'", (hoje,))
            entradas = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM registros WHERE data = ? AND tipo = 'SAÍDA'", (hoje,))
            saidas = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM registros WHERE data = ? AND categoria = 'VISITANTE'", (hoje,))
            visitantes = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM moradores")
            total_moradores = cur.fetchone()[0]
        return {
            "total_hoje": total_hoje,
            "entradas": entradas,
            "saidas": saidas,
            "visitantes": visitantes,
            "total_moradores": total_moradores,
        }

    def exportar_registros_csv(self, caminho_destino: str, filtro_texto: str = "", filtro_tipo: str = "TODOS") -> int:
        linhas = self.listar_registros(filtro_texto=filtro_texto, filtro_tipo=filtro_tipo, limite=100000)
        with open(caminho_destino, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f, delimiter=";")
            writer.writerow(["ID", "Placa", "Movimento", "Data", "Horário", "Câmera", "Confiança (%)", "Categoria", "Vínculo"])
            for row in linhas:
                id_r, placa, tipo, data, hora, camera, conf, cat, vinculo = row
                writer.writerow([id_r, placa, tipo, data, hora, camera, f"{conf * 100:.1f}%", cat, vinculo])
        return len(linhas)
