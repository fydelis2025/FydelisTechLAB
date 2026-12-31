# -*- coding: utf-8 -*-
"""Camada de dados do FydelisLab Web (assinatura fyd_, Adiel Santos Fontes).

Dois modos, mesma interface:
- SQLite local (demonstração, sem credenciais);
- Supabase (produção) via REST/PostgREST com a chave service-role,
  que vive só no servidor (variável de ambiente / Fly secret).
"""
import json
import os
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone

fyd_tabelas = [
    "fyd_usuarios", "fyd_dificuldades", "fyd_modulos", "fyd_exercicios",
    "fyd_progresso", "fyd_tentativas", "fyd_certificados",
    "fyd_modelos_certificado", "fyd_glossario",
    "fyd_eventos_seguranca", "fyd_auditoria_admin", "fyd_liberacoes_nivel",
]

fyd_schema_sqlite = """
CREATE TABLE IF NOT EXISTS fyd_usuarios (
  id TEXT PRIMARY KEY, nome TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
  senha_hash TEXT NOT NULL, papel TEXT NOT NULL DEFAULT 'aluno',
  ativo INTEGER NOT NULL DEFAULT 1, criado_em TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'ativo', bloqueado_em TEXT NOT NULL DEFAULT '',
  motivo_bloqueio TEXT NOT NULL DEFAULT '',
  sessao_versao INTEGER NOT NULL DEFAULT 1, removido_em TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS fyd_dificuldades (
  id TEXT PRIMARY KEY, nome TEXT NOT NULL, descricao TEXT NOT NULL DEFAULT '',
  ordem INTEGER NOT NULL DEFAULT 1, ativo INTEGER NOT NULL DEFAULT 1,
  nota_minima REAL NOT NULL DEFAULT 7);
CREATE TABLE IF NOT EXISTS fyd_modulos (
  id TEXT PRIMARY KEY, titulo TEXT NOT NULL, descricao TEXT NOT NULL DEFAULT '',
  dificuldade_id TEXT NOT NULL, ordem INTEGER NOT NULL DEFAULT 1,
  ativo INTEGER NOT NULL DEFAULT 1, trilha TEXT NOT NULL DEFAULT '',
  video_url TEXT NOT NULL DEFAULT '', video_titulo TEXT NOT NULL DEFAULT '',
  video_descricao TEXT NOT NULL DEFAULT '',
  video_transcricao TEXT NOT NULL DEFAULT '',
  obrigatorio INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS fyd_exercicios (
  id TEXT PRIMARY KEY, modulo_id TEXT NOT NULL, dificuldade_id TEXT NOT NULL,
  ordem INTEGER NOT NULL DEFAULT 1, titulo TEXT NOT NULL,
  enunciado TEXT NOT NULL, resposta_esperada TEXT NOT NULL,
  alternativas TEXT NOT NULL DEFAULT '[]', dica TEXT NOT NULL DEFAULT '',
  explicacao TEXT NOT NULL DEFAULT '', xp INTEGER NOT NULL DEFAULT 150,
  ativo INTEGER NOT NULL DEFAULT 1, saida_simulada TEXT NOT NULL DEFAULT '',
  terminal_tipo TEXT NOT NULL DEFAULT 'fydelterm',
  objetivo TEXT NOT NULL DEFAULT '', situacao TEXT NOT NULL DEFAULT '',
  passo TEXT NOT NULL DEFAULT '', formato_exemplo TEXT NOT NULL DEFAULT '',
  video_url TEXT NOT NULL DEFAULT '', video_titulo TEXT NOT NULL DEFAULT '',
  video_descricao TEXT NOT NULL DEFAULT '',
  video_transcricao TEXT NOT NULL DEFAULT '',
  codigo_trecho TEXT NOT NULL DEFAULT '',
  tipo_exercicio TEXT NOT NULL DEFAULT 'terminal',
  obrigatorio INTEGER NOT NULL DEFAULT 1, linguagem TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS fyd_liberacoes_nivel (
  id TEXT PRIMARY KEY, usuario_id TEXT NOT NULL, dificuldade_id TEXT NOT NULL,
  motivo TEXT NOT NULL DEFAULT '', liberado_por TEXT NOT NULL DEFAULT '',
  criado_em TEXT NOT NULL, UNIQUE(usuario_id, dificuldade_id));
CREATE TABLE IF NOT EXISTS fyd_progresso (
  id TEXT PRIMARY KEY, usuario_id TEXT NOT NULL, exercicio_id TEXT NOT NULL,
  xp_ganho INTEGER NOT NULL DEFAULT 0, concluido_em TEXT NOT NULL,
  UNIQUE(usuario_id, exercicio_id));
CREATE TABLE IF NOT EXISTS fyd_tentativas (
  id TEXT PRIMARY KEY, usuario_id TEXT NOT NULL, exercicio_id TEXT NOT NULL,
  acertou INTEGER NOT NULL DEFAULT 0, criado_em TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS fyd_modelos_certificado (
  id TEXT PRIMARY KEY, titulo TEXT NOT NULL, texto TEXT NOT NULL DEFAULT '',
  cor TEXT NOT NULL DEFAULT '#39ff8e', dificuldade_id TEXT,
  trilha TEXT NOT NULL DEFAULT '', criterio_tipo TEXT NOT NULL DEFAULT 'nivel',
  criterio_percentual INTEGER NOT NULL DEFAULT 100,
  ordem INTEGER NOT NULL DEFAULT 1, ativo INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS fyd_certificados (
  id TEXT PRIMARY KEY, usuario_id TEXT NOT NULL, dificuldade_id TEXT,
  modelo_id TEXT, trilha TEXT NOT NULL DEFAULT '',
  origem TEXT NOT NULL DEFAULT 'automatico', motivo_manual TEXT NOT NULL DEFAULT '',
  emitido_por TEXT NOT NULL DEFAULT '', revogado_em TEXT NOT NULL DEFAULT '',
  motivo_revogacao TEXT NOT NULL DEFAULT '',
  codigo TEXT NOT NULL UNIQUE, emitido_em TEXT NOT NULL,
  UNIQUE(usuario_id, modelo_id));
CREATE TABLE IF NOT EXISTS fyd_glossario (
  id TEXT PRIMARY KEY, termo TEXT NOT NULL, definicao TEXT NOT NULL DEFAULT '',
  ordem INTEGER NOT NULL DEFAULT 1, ativo INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS fyd_eventos_seguranca (
  id TEXT PRIMARY KEY, tipo TEXT NOT NULL, usuario_id TEXT,
  email TEXT NOT NULL DEFAULT '', ip TEXT NOT NULL DEFAULT '',
  user_agent TEXT NOT NULL DEFAULT '', detalhe TEXT NOT NULL DEFAULT '',
  criado_em TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS fyd_auditoria_admin (
  id TEXT PRIMARY KEY, admin_id TEXT, admin_email TEXT NOT NULL DEFAULT '',
  acao TEXT NOT NULL, alvo_tipo TEXT NOT NULL DEFAULT '',
  alvo_id TEXT NOT NULL DEFAULT '', motivo TEXT NOT NULL DEFAULT '',
  detalhe TEXT NOT NULL DEFAULT '', criado_em TEXT NOT NULL);
"""


def fyd_agora():
    return datetime.now(timezone.utc).isoformat()


def fyd_novo_id():
    return str(uuid.uuid4())


class FydErroBanco(Exception):
    pass


class FydBancoSQLite:
    modo = "local"

    def __init__(self, fyd_caminho):
        self.fyd_caminho = fyd_caminho
        fyd_pasta = os.path.dirname(os.path.abspath(fyd_caminho))
        os.makedirs(fyd_pasta, exist_ok=True)
        with self._fyd_conectar() as fyd_conn:
            fyd_conn.executescript(fyd_schema_sqlite)
            # Migração de banco local antigo: colunas novas sem perder progresso.
            for fyd_tabela, fyd_coluna, fyd_tipo in [
                    ("fyd_modulos", "trilha", "TEXT NOT NULL DEFAULT ''"),
                    ("fyd_exercicios", "saida_simulada", "TEXT NOT NULL DEFAULT ''"),
                    ("fyd_exercicios", "terminal_tipo",
                     "TEXT NOT NULL DEFAULT 'fydelterm'"),
                    ("fyd_modulos", "video_url", "TEXT NOT NULL DEFAULT ''"),
                    ("fyd_modulos", "video_titulo", "TEXT NOT NULL DEFAULT ''"),
                    ("fyd_modulos", "video_descricao", "TEXT NOT NULL DEFAULT ''"),
                    ("fyd_modulos", "video_transcricao", "TEXT NOT NULL DEFAULT ''"),
                    ("fyd_exercicios", "objetivo", "TEXT NOT NULL DEFAULT ''"),
                    ("fyd_exercicios", "situacao", "TEXT NOT NULL DEFAULT ''"),
                    ("fyd_exercicios", "passo", "TEXT NOT NULL DEFAULT ''"),
                    ("fyd_exercicios", "formato_exemplo", "TEXT NOT NULL DEFAULT ''"),
                    ("fyd_exercicios", "video_url", "TEXT NOT NULL DEFAULT ''"),
                    ("fyd_exercicios", "video_titulo", "TEXT NOT NULL DEFAULT ''"),
                    ("fyd_exercicios", "video_descricao", "TEXT NOT NULL DEFAULT ''"),
                    ("fyd_exercicios", "video_transcricao", "TEXT NOT NULL DEFAULT ''"),
                    ("fyd_exercicios", "codigo_trecho", "TEXT NOT NULL DEFAULT ''"),
                    ("fyd_exercicios", "tipo_exercicio", "TEXT NOT NULL DEFAULT 'terminal'"),
                    ("fyd_dificuldades", "nota_minima", "REAL NOT NULL DEFAULT 7"),
                    ("fyd_modulos", "obrigatorio", "INTEGER NOT NULL DEFAULT 1"),
                    ("fyd_exercicios", "obrigatorio", "INTEGER NOT NULL DEFAULT 1"),
                    ("fyd_exercicios", "linguagem", "TEXT NOT NULL DEFAULT ''"),
                    ("fyd_certificados", "modelo_id", "TEXT"),
                    ("fyd_certificados", "trilha", "TEXT NOT NULL DEFAULT ''"),
                    ("fyd_certificados", "origem",
                     "TEXT NOT NULL DEFAULT 'automatico'"),
                    ("fyd_certificados", "motivo_manual",
                     "TEXT NOT NULL DEFAULT ''"),
                    ("fyd_certificados", "emitido_por",
                     "TEXT NOT NULL DEFAULT ''"),
                    ("fyd_certificados", "revogado_em",
                     "TEXT NOT NULL DEFAULT ''"),
                    ("fyd_certificados", "motivo_revogacao",
                     "TEXT NOT NULL DEFAULT ''"),
                    ("fyd_usuarios", "status",
                     "TEXT NOT NULL DEFAULT 'ativo'"),
                    ("fyd_usuarios", "bloqueado_em",
                     "TEXT NOT NULL DEFAULT ''"),
                    ("fyd_usuarios", "motivo_bloqueio",
                     "TEXT NOT NULL DEFAULT ''"),
                    ("fyd_usuarios", "sessao_versao",
                     "INTEGER NOT NULL DEFAULT 1"),
                    ("fyd_usuarios", "removido_em",
                     "TEXT NOT NULL DEFAULT ''")]:
                fyd_existentes = {r[1] for r in fyd_conn.execute(
                    f"PRAGMA table_info({fyd_tabela})")}
                if fyd_existentes and fyd_coluna not in fyd_existentes:
                    fyd_conn.execute(
                        f"ALTER TABLE {fyd_tabela} ADD COLUMN {fyd_coluna} {fyd_tipo}")
            # Banco antigo tinha UNIQUE(usuario_id, dificuldade_id), que impede
            # certificado de trilha + nível para o mesmo aluno. Reconstrói a
            # tabela preservando todos os certificados já emitidos.
            fyd_sql_cert = fyd_conn.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' "
                "AND name='fyd_certificados'").fetchone()
            if fyd_sql_cert and "UNIQUE(usuario_id, dificuldade_id)" in fyd_sql_cert[0]:
                fyd_conn.executescript("""
                CREATE TABLE fyd_certificados_nova (
                  id TEXT PRIMARY KEY, usuario_id TEXT NOT NULL,
                  dificuldade_id TEXT, modelo_id TEXT,
                  trilha TEXT NOT NULL DEFAULT '',
                  origem TEXT NOT NULL DEFAULT 'automatico',
                  motivo_manual TEXT NOT NULL DEFAULT '',
                  emitido_por TEXT NOT NULL DEFAULT '',
                  codigo TEXT NOT NULL UNIQUE, emitido_em TEXT NOT NULL,
                  UNIQUE(usuario_id, modelo_id));
                INSERT INTO fyd_certificados_nova
                  (id, usuario_id, dificuldade_id, modelo_id, trilha, origem,
                   motivo_manual, emitido_por, codigo, emitido_em)
                  SELECT id, usuario_id, dificuldade_id, modelo_id, trilha,
                         origem, motivo_manual, emitido_por, codigo, emitido_em
                  FROM fyd_certificados;
                DROP TABLE fyd_certificados;
                ALTER TABLE fyd_certificados_nova RENAME TO fyd_certificados;
                """)

    def _fyd_conectar(self):
        fyd_conn = sqlite3.connect(self.fyd_caminho)
        fyd_conn.row_factory = sqlite3.Row
        return fyd_conn

    def fyd_listar(self, fyd_tabela, fyd_filtros=None):
        fyd_filtros = fyd_filtros or {}
        fyd_sql = f"SELECT * FROM {fyd_tabela}"
        fyd_valores = []
        if fyd_filtros:
            fyd_sql += " WHERE " + " AND ".join(f"{c} = ?" for c in fyd_filtros)
            fyd_valores = list(fyd_filtros.values())
        with self._fyd_conectar() as fyd_conn:
            return [dict(r) for r in fyd_conn.execute(fyd_sql, fyd_valores).fetchall()]

    def fyd_inserir(self, fyd_tabela, fyd_registro):
        fyd_colunas = list(fyd_registro.keys())
        fyd_sql = (f"INSERT INTO {fyd_tabela} ({', '.join(fyd_colunas)}) "
                   f"VALUES ({', '.join('?' for _ in fyd_colunas)})")
        with self._fyd_conectar() as fyd_conn:
            fyd_conn.execute(fyd_sql, [fyd_registro[c] for c in fyd_colunas])
        return fyd_registro

    def fyd_atualizar(self, fyd_tabela, fyd_id, fyd_campos):
        fyd_sql = (f"UPDATE {fyd_tabela} SET "
                   + ", ".join(f"{c} = ?" for c in fyd_campos) + " WHERE id = ?")
        with self._fyd_conectar() as fyd_conn:
            fyd_conn.execute(fyd_sql, list(fyd_campos.values()) + [fyd_id])

    def fyd_apagar(self, fyd_tabela, fyd_id):
        with self._fyd_conectar() as fyd_conn:
            fyd_conn.execute(f"DELETE FROM {fyd_tabela} WHERE id = ?", (fyd_id,))


class FydBancoSupabase:
    """Supabase via PostgREST. A chave service-role nunca sai do servidor."""
    modo = "supabase"

    def __init__(self, fyd_url, fyd_chave):
        self.fyd_url = fyd_url.rstrip("/")
        self.fyd_chave = fyd_chave

    def _fyd_pedir(self, fyd_metodo, fyd_caminho, fyd_corpo=None):
        fyd_req = urllib.request.Request(
            self.fyd_url + fyd_caminho, method=fyd_metodo,
            data=json.dumps(fyd_corpo).encode() if fyd_corpo is not None else None,
            headers={
                "apikey": self.fyd_chave,
                "Authorization": f"Bearer {self.fyd_chave}",
                "Content-Type": "application/json",
                "Prefer": "return=representation",
            })
        try:
            with urllib.request.urlopen(fyd_req, timeout=15) as fyd_resp:
                fyd_texto = fyd_resp.read().decode()
                return json.loads(fyd_texto) if fyd_texto else []
        except urllib.error.HTTPError as fyd_erro:
            raise FydErroBanco(
                f"Supabase respondeu {fyd_erro.code}. Confira as tabelas "
                f"(supabase/schema.sql) e as variáveis de ambiente.") from fyd_erro
        except urllib.error.URLError as fyd_erro:
            raise FydErroBanco(f"Não consegui falar com o Supabase: {fyd_erro.reason}") from fyd_erro

    def fyd_listar(self, fyd_tabela, fyd_filtros=None):
        fyd_params = {"select": "*"}
        for fyd_coluna, fyd_valor in (fyd_filtros or {}).items():
            fyd_params[fyd_coluna] = f"eq.{fyd_valor}"
        fyd_qs = urllib.parse.urlencode(fyd_params)
        return self._fyd_pedir("GET", f"/rest/v1/{fyd_tabela}?{fyd_qs}")

    def fyd_inserir(self, fyd_tabela, fyd_registro):
        fyd_linhas = self._fyd_pedir("POST", f"/rest/v1/{fyd_tabela}", fyd_registro)
        return fyd_linhas[0] if fyd_linhas else fyd_registro

    def fyd_atualizar(self, fyd_tabela, fyd_id, fyd_campos):
        fyd_qs = urllib.parse.urlencode({"id": f"eq.{fyd_id}"})
        self._fyd_pedir("PATCH", f"/rest/v1/{fyd_tabela}?{fyd_qs}", fyd_campos)

    def fyd_apagar(self, fyd_tabela, fyd_id):
        fyd_qs = urllib.parse.urlencode({"id": f"eq.{fyd_id}"})
        self._fyd_pedir("DELETE", f"/rest/v1/{fyd_tabela}?{fyd_qs}")


def fyd_criar_banco():
    """Supabase se as variáveis existirem; senão SQLite local de demonstração.
    Se o Supabase estiver configurado, NÃO há fallback silencioso."""
    fyd_url = os.environ.get("SUPABASE_URL", "").strip()
    fyd_chave = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if fyd_url and fyd_chave:
        return FydBancoSupabase(fyd_url, fyd_chave)
    if fyd_url or fyd_chave:
        raise FydErroBanco(
            "Configuração incompleta: defina SUPABASE_URL e "
            "SUPABASE_SERVICE_ROLE_KEY juntas, ou nenhuma das duas (modo local).")
    fyd_caminho = os.environ.get("FYD_DB_LOCAL", "fydelislab-local.db")
    return FydBancoSQLite(fyd_caminho)
