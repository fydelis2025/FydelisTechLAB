# -*- coding: utf-8 -*-
"""
FydelisLab Web — laboratório de treinamento em segurança defensiva.
Autoria: Adiel Santos Fontes (assinatura fyd_). Versão web em Python + HTML,
com banco no Supabase (produção) ou SQLite local (demonstração).

Regra de ouro: nenhum comando do aluno é executado no servidor.
O terminal é simulado e a resposta é conferida aqui, no backend.
"""
import functools
import hashlib
import hmac
import io
import json
import os
import re
import secrets
import time
import urllib.parse
from datetime import date

from flask import (Flask, abort, flash, g, redirect, render_template,
                   request, send_file, session, url_for)
from PIL import Image, ImageDraw, ImageFont

from db import FydErroBanco, fyd_agora, fyd_criar_banco, fyd_novo_id
from seed import (fyd_dificuldades_seed, fyd_exercicios_seed,
                  fyd_glossario_seed, fyd_modelos_certificado_seed,
                  fyd_modulos_seed)

FYD_VERSAO_LAB = "3.1"  # visual moderno + migração do currículo completo

fyd_app = Flask(__name__)
fyd_app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
    MAX_CONTENT_LENGTH=512 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=bool(os.environ.get("FLY_APP_NAME"))
    or os.environ.get("FYD_HTTPS") == "1",
)

fyd_banco = None
fyd_tentativas_login = {}  # rate limit simples em memória: email -> [instantes]


# ---------------------------------------------------------------- utilidades
def fyd_hash_senha(fyd_senha):
    fyd_sal = secrets.token_bytes(16)
    fyd_derivada = hashlib.pbkdf2_hmac("sha256", fyd_senha.encode(), fyd_sal, 240_000)
    return f"pbkdf2$240000${fyd_sal.hex()}${fyd_derivada.hex()}"


def fyd_conferir_senha(fyd_senha, fyd_guardado):
    try:
        _, fyd_iter, fyd_sal, fyd_esperada = fyd_guardado.split("$")
        fyd_derivada = hashlib.pbkdf2_hmac(
            "sha256", fyd_senha.encode(), bytes.fromhex(fyd_sal), int(fyd_iter))
        return hmac.compare_digest(fyd_derivada.hex(), fyd_esperada)
    except (ValueError, AttributeError):
        return False


def fyd_normalizar(fyd_texto):
    return re.sub(r"\s+", " ", (fyd_texto or "").strip().lower())


def fyd_alternativas(fyd_exercicio):
    fyd_bruto = fyd_exercicio.get("alternativas") or []
    if isinstance(fyd_bruto, str):
        try:
            fyd_bruto = json.loads(fyd_bruto)
        except json.JSONDecodeError:
            fyd_bruto = []
    return fyd_bruto if isinstance(fyd_bruto, list) else []


def fyd_resposta_certa(fyd_exercicio, fyd_resposta):
    fyd_dada = fyd_normalizar(fyd_resposta)
    fyd_aceitas = [fyd_exercicio["resposta_esperada"]] + fyd_alternativas(fyd_exercicio)
    return any(fyd_dada == fyd_normalizar(fyd_a) for fyd_a in fyd_aceitas)


def fyd_ativo(fyd_registro):
    return fyd_registro.get("ativo") in (1, True, "1", "true")


def fyd_registrar_evento(fyd_db, fyd_tipo, fyd_usuario=None, fyd_email="",
                         fyd_detalhe=""):
    """Evento de segurança para análise de intrusão. Nunca senha/hash/chave."""
    try:
        fyd_db.fyd_inserir("fyd_eventos_seguranca", {
            "id": fyd_novo_id(), "tipo": fyd_tipo,
            "usuario_id": (fyd_usuario or {}).get("id"),
            "email": (fyd_email or (fyd_usuario or {}).get("email", ""))[:160],
            "ip": (request.remote_addr or "")[:64] if request else "",
            "user_agent": (request.headers.get("User-Agent", "")[:240]
                           if request else ""),
            "detalhe": str(fyd_detalhe)[:500], "criado_em": fyd_agora()})
    except Exception:
        pass  # evento nunca derruba o fluxo do aluno


def fyd_auditar_admin(fyd_db, fyd_acao, fyd_alvo_tipo="", fyd_alvo_id="",
                      fyd_motivo="", fyd_detalhe=""):
    fyd_admin = g.get("fyd_usuario") or {}
    try:
        fyd_db.fyd_inserir("fyd_auditoria_admin", {
            "id": fyd_novo_id(), "admin_id": fyd_admin.get("id"),
            "admin_email": fyd_admin.get("email", ""), "acao": fyd_acao,
            "alvo_tipo": fyd_alvo_tipo, "alvo_id": str(fyd_alvo_id),
            "motivo": str(fyd_motivo)[:300], "detalhe": str(fyd_detalhe)[:500],
            "criado_em": fyd_agora()})
    except Exception:
        pass
    fyd_registrar_evento(fyd_db, "admin_" + fyd_acao, fyd_admin,
                         fyd_detalhe=f"{fyd_alvo_tipo}:{fyd_alvo_id} {fyd_detalhe}")


# ---------------------------------------------------------------- inicialização
# Textos exatos da primeira versão web (9 exercícios). Se o banco local do
# Adiel ainda tiver esses textos, eles são do seed antigo — não edição dele —
# e podem ser atualizados para o currículo completo. Texto diferente é
# tratado como edição do admin e preservado.
fyd_legado_dificuldades = {
    "1fc6303b-ab2a-52c4-88c9-91ea5013f037": "Fundamentos de Linux, arquivos e permissões.",
    "206af60d-c9bd-55c5-a860-5473f8b2a24e": "Rede, serviços e defesa de autenticação.",
    "d5026dc8-4298-5750-8110-98aaa2baf09a": "Defesa de aplicações, privilégios e resposta a incidente.",
}
fyd_legado_modulos = {
    "07a2d0da-45b3-51a7-9f2d-5f4b68b68721": ("Linux e permissões", "Arquivos, diretórios e o princípio do menor privilégio."),
    "01a8f817-b839-5b7d-8edf-bab72590534e": ("Rede e serviços", "Conhecer a própria rede para defendê-la."),
    "cde49b83-2e76-55cf-9e03-ecd5f2c98af5": ("Defesa e resposta", "Reconhecer ataques comuns e responder com segurança."),
}
fyd_legado_exercicios = {
    "0df8dc44-3e47-51f3-9ea0-e75fd605a288": "Permissões de arquivo sem abrir tudo",
    "28f73bec-55f2-5054-bae5-c1e5afb6f69a": "Navegação em diretórios",
    "9e5bf915-6416-506a-b247-395855ce3bf1": "Leitura de arquivo",
    "d37e3754-59fb-554d-a814-efbe881f77de": "Conhecer a própria rede",
    "7921e673-4113-5b7d-8edf-bab72590534e": "Descobrindo portas do seu servidor",
    "2ac873aa-1c42-51bd-a76c-2311e1f94226": "Defesa contra força bruta no SSH",
    "71649eab-ce90-55cf-949f-dd86be85715d": "Reconhecer injeção SQL e defender",
    "a273af63-06fb-5b49-ad37-55fe82d0e962": "Privilégio com responsabilidade",
    "20a56c45-a419-5ac8-805c-157a7ef266ed": "Resposta a incidente: conter o serviço",
}


def fyd_semear(fyd_db):
    """Migra instalação nova e banco antigo para o currículo completo.

    Insere módulos/exercícios/modelos que faltam por chave estável (id do
    seed), atualiza textos reconhecidos da versão antiga de 9 exercícios e
    preserva usuários, progresso, tentativas, certificados e qualquer texto
    que o admin tenha editado (diferente do seed antigo conhecido).
    """
    fyd_difs = {fyd_d["id"]: fyd_d for fyd_d in fyd_db.fyd_listar("fyd_dificuldades")}
    for fyd_d in fyd_dificuldades_seed:
        if fyd_d["id"] not in fyd_difs:
            fyd_db.fyd_inserir("fyd_dificuldades", dict(fyd_d))
        elif fyd_difs[fyd_d["id"]].get("descricao") == fyd_legado_dificuldades.get(fyd_d["id"]):
            fyd_db.fyd_atualizar("fyd_dificuldades", fyd_d["id"],
                                 {"descricao": fyd_d["descricao"]})
    fyd_mods = {fyd_m["id"]: fyd_m for fyd_m in fyd_db.fyd_listar("fyd_modulos")}
    for fyd_m in fyd_modulos_seed:
        if fyd_m["id"] not in fyd_mods:
            fyd_db.fyd_inserir("fyd_modulos", dict(fyd_m))
        else:
            fyd_atual = fyd_mods[fyd_m["id"]]
            fyd_campos = {}
            if not fyd_atual.get("trilha"):
                fyd_campos["trilha"] = fyd_m["trilha"]
            fyd_legado = fyd_legado_modulos.get(fyd_m["id"])
            if fyd_legado and (fyd_atual.get("titulo"), fyd_atual.get("descricao")) == fyd_legado:
                fyd_campos.update({"titulo": fyd_m["titulo"],
                                   "descricao": fyd_m["descricao"],
                                   "trilha": fyd_m["trilha"]})
            if fyd_campos:
                fyd_db.fyd_atualizar("fyd_modulos", fyd_m["id"], fyd_campos)
    fyd_exs = {fyd_e["id"]: fyd_e for fyd_e in fyd_db.fyd_listar("fyd_exercicios")}
    for fyd_e in fyd_exercicios_seed:
        if fyd_e["id"] not in fyd_exs:
            fyd_registro = dict(fyd_e)
            fyd_registro["alternativas"] = json.dumps(fyd_e["alternativas"],
                                                       ensure_ascii=False)
            fyd_db.fyd_inserir("fyd_exercicios", fyd_registro)
        else:
            fyd_atual = fyd_exs[fyd_e["id"]]
            fyd_preencher = {}
            if not fyd_atual.get("saida_simulada"):
                fyd_preencher["saida_simulada"] = fyd_e["saida_simulada"]
            if not fyd_atual.get("terminal_tipo"):
                fyd_preencher["terminal_tipo"] = fyd_e["terminal_tipo"]
            for fyd_campo in ("objetivo", "situacao", "passo", "formato_exemplo",
                              "codigo_trecho", "tipo_exercicio"):
                if not fyd_atual.get(fyd_campo) and fyd_e.get(fyd_campo):
                    fyd_preencher[fyd_campo] = fyd_e[fyd_campo]
            if fyd_atual.get("enunciado") in (
                    "O arquivo segredos.txt está 777: qualquer pessoa lê, altera e executa. Ajuste para dono ler/escrever, grupo só ler e outros sem acesso.",):
                fyd_preencher.update({"enunciado": fyd_e["enunciado"],
                                      "objetivo": fyd_e["objetivo"],
                                      "situacao": fyd_e["situacao"],
                                      "passo": fyd_e["passo"],
                                      "formato_exemplo": fyd_e["formato_exemplo"],
                                      "dica": fyd_e["dica"]})
            if fyd_atual.get("titulo") == fyd_legado_exercicios.get(fyd_e["id"]):
                # Exercício do seed antigo: atualiza conteúdo educacional e
                # posição no módulo novo, sem tocar progresso/tentativas.
                fyd_preencher.update({
                    "modulo_id": fyd_e["modulo_id"],
                    "dificuldade_id": fyd_e["dificuldade_id"],
                    "ordem": fyd_e["ordem"], "titulo": fyd_e["titulo"],
                    "enunciado": fyd_e["enunciado"],
                    "resposta_esperada": fyd_e["resposta_esperada"],
                    "alternativas": json.dumps(fyd_e["alternativas"],
                                                ensure_ascii=False),
                    "dica": fyd_e["dica"], "explicacao": fyd_e["explicacao"],
                    "saida_simulada": fyd_e["saida_simulada"],
                    "terminal_tipo": fyd_e["terminal_tipo"]})
            if fyd_preencher:
                fyd_db.fyd_atualizar("fyd_exercicios", fyd_e["id"], fyd_preencher)
    try:
        fyd_modelos = {fyd_m["id"] for fyd_m in
                       fyd_db.fyd_listar("fyd_modelos_certificado")}
    except Exception:
        fyd_modelos = set()
    for fyd_m in fyd_modelos_certificado_seed:
        if fyd_m["id"] not in fyd_modelos:
            fyd_db.fyd_inserir("fyd_modelos_certificado", dict(fyd_m))
    try:
        fyd_termos = {fyd_g["id"] for fyd_g in fyd_db.fyd_listar("fyd_glossario")}
    except Exception:
        fyd_termos = set()
    for fyd_g in fyd_glossario_seed:
        if fyd_g["id"] not in fyd_termos:
            fyd_db.fyd_inserir("fyd_glossario", dict(fyd_g))
    # Certificado antigo (só por nível) ganha o modelo do nível, sem perder código.
    fyd_modelo_por_nivel = {fyd_m["dificuldade_id"]: fyd_m["id"]
                            for fyd_m in fyd_modelos_certificado_seed
                            if fyd_m["criterio_tipo"] == "nivel"}
    for fyd_c in fyd_db.fyd_listar("fyd_certificados"):
        if not fyd_c.get("modelo_id") and fyd_c.get("dificuldade_id") in fyd_modelo_por_nivel:
            fyd_db.fyd_atualizar(
                "fyd_certificados", fyd_c["id"],
                {"modelo_id": fyd_modelo_por_nivel[fyd_c["dificuldade_id"]]})

def fyd_semear_demo(fyd_db):
    """Contas de demonstração só no modo local (desativável com FYD_DEMO=0)."""
    if fyd_db.modo != "local" or os.environ.get("FYD_DEMO") == "0":
        return
    fyd_demo = [
        ("Admin de demonstração", "admin@fydelislab.local", "Admin123!", "admin"),
        ("Aluno de demonstração", "aluno@fydelislab.local", "Aluno123!", "aluno"),
    ]
    for fyd_nome, fyd_email, fyd_senha, fyd_papel in fyd_demo:
        if not fyd_db.fyd_listar("fyd_usuarios", {"email": fyd_email}):
            fyd_db.fyd_inserir("fyd_usuarios", {
                "id": fyd_novo_id(), "nome": fyd_nome, "email": fyd_email,
                "senha_hash": fyd_hash_senha(fyd_senha), "papel": fyd_papel,
                "ativo": 1, "criado_em": fyd_agora()})


def fyd_obter_banco():
    global fyd_banco
    if fyd_banco is None:
        fyd_banco = fyd_criar_banco()
        fyd_semear(fyd_banco)
        fyd_semear_demo(fyd_banco)
    return fyd_banco


# ---------------------------------------------------------------- segurança web
@fyd_app.before_request
def fyd_preparar():
    if "fyd_csrf" not in session:
        session["fyd_csrf"] = secrets.token_hex(16)
    g.fyd_usuario = None
    fyd_uid = session.get("fyd_usuario_id")
    if fyd_uid:
        fyd_linhas = fyd_obter_banco().fyd_listar("fyd_usuarios", {"id": fyd_uid})
        if fyd_linhas:
            fyd_u = fyd_linhas[0]
            fyd_versao_ok = int(session.get("fyd_sessao_versao") or 1) == int(
                fyd_u.get("sessao_versao") or 1)
            if (fyd_ativo(fyd_u) and (fyd_u.get("status") or "ativo") == "ativo"
                    and fyd_versao_ok):
                g.fyd_usuario = fyd_u
            else:
                # Bloqueado/removido/sessão encerrada: perde acesso na hora.
                session.pop("fyd_usuario_id", None)
                session.pop("fyd_sessao_versao", None)
    if request.method == "POST":
        fyd_enviado = request.form.get("fyd_csrf", "")
        if not hmac.compare_digest(fyd_enviado, session.get("fyd_csrf", "")):
            abort(400, "Formulário expirado. Volte e tente de novo.")


@fyd_app.after_request
def fyd_cabecalhos(fyd_resposta):
    fyd_resposta.headers["X-Content-Type-Options"] = "nosniff"
    fyd_resposta.headers["X-Frame-Options"] = "DENY"
    fyd_resposta.headers["Referrer-Policy"] = "same-origin"
    fyd_resposta.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; style-src 'self'; "
        "script-src 'self'; base-uri 'self'; form-action 'self'")
    return fyd_resposta


@fyd_app.context_processor
def fyd_contexto():
    fyd_db = fyd_obter_banco()
    try:
        fyd_n_mod = len([fyd_m for fyd_m in fyd_db.fyd_listar("fyd_modulos")
                         if fyd_ativo(fyd_m)])
        fyd_n_ex = len([fyd_e for fyd_e in fyd_db.fyd_listar("fyd_exercicios")
                        if fyd_ativo(fyd_e)])
    except Exception:
        fyd_n_mod = fyd_n_ex = 0
    return {"fyd_usuario": g.get("fyd_usuario"),
            "fyd_csrf": session.get("fyd_csrf", ""),
            "fyd_modo": fyd_db.modo, "fyd_versao": FYD_VERSAO_LAB,
            "fyd_total_modulos": fyd_n_mod, "fyd_total_exercicios": fyd_n_ex}


def fyd_exige_login(fyd_funcao):
    @functools.wraps(fyd_funcao)
    def fyd_envelope(*fyd_args, **fyd_kwargs):
        if not g.fyd_usuario:
            flash("Entre na sua conta para continuar.", "aviso")
            return redirect(url_for("fyd_login"))
        return fyd_funcao(*fyd_args, **fyd_kwargs)
    return fyd_envelope


def fyd_exige_admin(fyd_funcao):
    @functools.wraps(fyd_funcao)
    @fyd_exige_login
    def fyd_envelope(*fyd_args, **fyd_kwargs):
        if g.fyd_usuario.get("papel") != "admin":
            abort(403, "Área somente do administrador.")
        return fyd_funcao(*fyd_args, **fyd_kwargs)
    return fyd_envelope


# ---------------------------------------------------------------- progresso
def fyd_progresso_usuario(fyd_db, fyd_usuario_id):
    fyd_linhas = fyd_db.fyd_listar("fyd_progresso", {"usuario_id": fyd_usuario_id})
    return {fyd_l["exercicio_id"]: fyd_l for fyd_l in fyd_linhas}


def fyd_exercicios_do_criterio(fyd_db, fyd_modelo):
    """Exercícios ativos que contam para o critério do modelo."""
    fyd_exercicios = [fyd_e for fyd_e in fyd_db.fyd_listar("fyd_exercicios")
                      if fyd_ativo(fyd_e)]
    if fyd_modelo.get("criterio_tipo") == "trilha":
        fyd_mods = {fyd_m["id"] for fyd_m in fyd_db.fyd_listar("fyd_modulos")
                    if fyd_ativo(fyd_m)
                    and (fyd_m.get("trilha") or "") == (fyd_modelo.get("trilha") or "")}
        return [fyd_e for fyd_e in fyd_exercicios if fyd_e["modulo_id"] in fyd_mods]
    return [fyd_e for fyd_e in fyd_exercicios
            if fyd_e["dificuldade_id"] == fyd_modelo.get("dificuldade_id")]


def fyd_criterio_cumprido(fyd_db, fyd_usuario_id, fyd_modelo):
    fyd_alvo = fyd_exercicios_do_criterio(fyd_db, fyd_modelo)
    if not fyd_alvo:
        return False, 0, 0
    fyd_feitos = set(fyd_progresso_usuario(fyd_db, fyd_usuario_id).keys())
    fyd_qtd = sum(1 for fyd_e in fyd_alvo if fyd_e["id"] in fyd_feitos)
    fyd_percentual = int(fyd_modelo.get("criterio_percentual") or 100)
    return (100 * fyd_qtd >= fyd_percentual * len(fyd_alvo), fyd_qtd, len(fyd_alvo))


def fyd_emitir_certificados(fyd_db, fyd_usuario):
    """Emite automaticamente pelos modelos ativos cujo critério foi cumprido."""
    try:
        fyd_modelos = [fyd_m for fyd_m in fyd_db.fyd_listar("fyd_modelos_certificado")
                       if fyd_ativo(fyd_m)]
    except Exception:
        fyd_modelos = []
    fyd_existentes = {fyd_c.get("modelo_id") for fyd_c in
                      fyd_db.fyd_listar("fyd_certificados",
                                        {"usuario_id": fyd_usuario["id"]})}
    for fyd_modelo in sorted(fyd_modelos, key=lambda fyd_m: int(fyd_m.get("ordem") or 0)):
        if fyd_modelo["id"] in fyd_existentes:
            continue
        fyd_ok, _, _ = fyd_criterio_cumprido(fyd_db, fyd_usuario["id"], fyd_modelo)
        if fyd_ok:
            fyd_db.fyd_inserir("fyd_certificados", {
                "id": fyd_novo_id(), "usuario_id": fyd_usuario["id"],
                "dificuldade_id": fyd_modelo.get("dificuldade_id"),
                "modelo_id": fyd_modelo["id"],
                "trilha": fyd_modelo.get("trilha") or "",
                "origem": "automatico", "motivo_manual": "", "emitido_por": "",
                "codigo": "FYD-" + secrets.token_hex(4).upper(),
                "emitido_em": fyd_agora()})

def fyd_calcular_nota(fyd_concluidos, fyd_tentados, fyd_tentativas=0, fyd_acertos=0):
    """Nota de DESEMPENHO 0-10, separada do progresso geral.

    Conta simples: acertos divididos pelas tentativas no que o aluno já fez.
    Quatro exercícios concluídos, 600 XP e um erro no caminho dão nota 8,0 —
    não 0,5 por ainda não ter terminado o laboratório inteiro. Progresso
    (quantos de quantos) é outra conta, mostrada separada.
    """
    if fyd_concluidos <= 0:
        return 0.0
    if fyd_tentativas <= 0:
        return 10.0
    return round(10 * max(0.0, min(1.0, fyd_acertos / fyd_tentativas)), 1)


def fyd_fmt_nota(fyd_nota):
    return f"{float(fyd_nota):.1f}".replace(".", ",")


fyd_app.jinja_env.filters["fyd_nota"] = fyd_fmt_nota


def fyd_resumo_aluno(fyd_db, fyd_usuario_id):
    """Retomada, XP, nota geral e nota por nível do aluno."""
    fyd_dificuldades = sorted(
        [fyd_d for fyd_d in fyd_db.fyd_listar("fyd_dificuldades") if fyd_ativo(fyd_d)],
        key=lambda fyd_d: int(fyd_d.get("ordem") or 0))
    fyd_modulos = sorted(
        [fyd_m for fyd_m in fyd_db.fyd_listar("fyd_modulos") if fyd_ativo(fyd_m)],
        key=lambda fyd_m: int(fyd_m.get("ordem") or 0))
    fyd_dif_ordem = {fyd_d["id"]: int(fyd_d.get("ordem") or 0)
                     for fyd_d in fyd_dificuldades}
    fyd_mod_ordem = {fyd_m["id"]: int(fyd_m.get("ordem") or 0)
                     for fyd_m in fyd_modulos}
    fyd_exercicios = sorted(
        [fyd_e for fyd_e in fyd_db.fyd_listar("fyd_exercicios") if fyd_ativo(fyd_e)],
        key=lambda fyd_e: (fyd_dif_ordem.get(fyd_e["dificuldade_id"], 999),
                           fyd_mod_ordem.get(fyd_e["modulo_id"], 999),
                           int(fyd_e.get("ordem") or 0), fyd_e["titulo"]))
    fyd_feitos = fyd_progresso_usuario(fyd_db, fyd_usuario_id)
    fyd_tentativas = fyd_db.fyd_listar("fyd_tentativas",
                                       {"usuario_id": fyd_usuario_id})
    fyd_xp_total = sum(int(fyd_l.get("xp_ganho") or 0)
                       for fyd_l in fyd_feitos.values())
    fyd_total = len(fyd_exercicios)
    fyd_concluidos = sum(1 for fyd_e in fyd_exercicios if fyd_e["id"] in fyd_feitos)
    fyd_acertos = sum(1 for fyd_t in fyd_tentativas
                      if fyd_t.get("acertou") in (1, True, "1", "true"))
    fyd_tentados = len({fyd_t["exercicio_id"] for fyd_t in fyd_tentativas})
    fyd_nota = fyd_calcular_nota(fyd_concluidos, fyd_tentados,
                                 len(fyd_tentativas), fyd_acertos)
    try:
        fyd_liberados = {fyd_l["dificuldade_id"] for fyd_l in
                         fyd_db.fyd_listar("fyd_liberacoes_nivel",
                                           {"usuario_id": fyd_usuario_id})}
    except Exception:
        fyd_liberados = set()
    fyd_mod_obrig = {fyd_m["id"] for fyd_m in fyd_modulos
                     if fyd_m.get("obrigatorio") in (1, True, "1", None)}
    fyd_niveis = []
    for fyd_d in fyd_dificuldades:
        fyd_do_nivel = [fyd_e for fyd_e in fyd_exercicios
                        if fyd_e["dificuldade_id"] == fyd_d["id"]]
        fyd_ids = {fyd_e["id"] for fyd_e in fyd_do_nivel}
        fyd_feitos_nivel = sum(1 for fyd_e in fyd_do_nivel
                               if fyd_e["id"] in fyd_feitos)
        fyd_tent_nivel = [fyd_t for fyd_t in fyd_tentativas
                          if fyd_t["exercicio_id"] in fyd_ids]
        fyd_acertos_nivel = sum(
            1 for fyd_t in fyd_tent_nivel
            if fyd_t.get("acertou") in (1, True, "1", "true"))
        fyd_obrig_nivel = [fyd_e for fyd_e in fyd_do_nivel
                           if fyd_e.get("obrigatorio") in (1, True, "1", None)
                           and fyd_e["modulo_id"] in fyd_mod_obrig]
        fyd_obrig_feitos = sum(1 for fyd_e in fyd_obrig_nivel
                               if fyd_e["id"] in fyd_feitos)
        fyd_nota_nivel = fyd_calcular_nota(
            fyd_feitos_nivel,
            len({fyd_t["exercicio_id"] for fyd_t in fyd_tent_nivel}),
            len(fyd_tent_nivel), fyd_acertos_nivel)
        fyd_niveis.append({
            "obrigatorios_total": len(fyd_obrig_nivel),
            "obrigatorios_concluidos": fyd_obrig_feitos,
            "nota_minima": float(fyd_d.get("nota_minima") or 7),
            "mereceu": bool(fyd_obrig_nivel and fyd_obrig_feitos == len(fyd_obrig_nivel)
                            and fyd_nota_nivel >= float(fyd_d.get("nota_minima") or 7)),
            "dificuldade": fyd_d,
            "total": len(fyd_do_nivel),
            "concluidos": fyd_feitos_nivel,
            "nota": fyd_calcular_nota(
                fyd_feitos_nivel,
                len({fyd_t["exercicio_id"] for fyd_t in fyd_tent_nivel}),
                len(fyd_tent_nivel), fyd_acertos_nivel),
            "xp": sum(int(fyd_feitos[fyd_e["id"]].get("xp_ganho") or 0)
                      for fyd_e in fyd_do_nivel if fyd_e["id"] in fyd_feitos),
            "percentual": round(100 * fyd_feitos_nivel / len(fyd_do_nivel))
            if fyd_do_nivel else 0,
        })
    for fyd_i_nivel, fyd_nivel_res in enumerate(fyd_niveis):
        if fyd_i_nivel == 0 or fyd_nivel_res["dificuldade"]["id"] in fyd_liberados:
            fyd_nivel_res["desbloqueado"] = True
            fyd_nivel_res["falta"] = ""
        else:
            fyd_ant = fyd_niveis[fyd_i_nivel - 1]
            fyd_nivel_res["desbloqueado"] = bool(fyd_ant["mereceu"])
            fyd_faltam = fyd_ant["obrigatorios_total"] - fyd_ant["obrigatorios_concluidos"]
            if fyd_ant["mereceu"]:
                fyd_nivel_res["falta"] = ""
            elif fyd_faltam > 0:
                fyd_nivel_res["falta"] = (
                    f"Conclua os {fyd_faltam} exercício(s) obrigatório(s) que faltam "
                    f"no {fyd_ant['dificuldade']['nome']} e mantenha nota de desempenho "
                    f"de pelo menos {fyd_fmt_nota(fyd_ant['nota_minima'])} para desbloquear.")
            else:
                fyd_nivel_res["falta"] = (
                    f"Você concluiu o {fyd_ant['dificuldade']['nome']}. Para desbloquear, "
                    f"sua nota de desempenho precisa chegar a "
                    f"{fyd_fmt_nota(fyd_ant['nota_minima'])} (hoje {fyd_fmt_nota(fyd_ant['nota'])}). "
                    "Revise com calma: revisar melhora a nota sem apagar seu XP.")
    fyd_nivel_desbloqueado = {fyd_n["dificuldade"]["id"]: fyd_n["desbloqueado"]
                              for fyd_n in fyd_niveis}
    # Módulos em ordem dentro do nível: próximo módulo abre ao concluir os
    # obrigatórios do anterior. Módulo opcional não trava ninguém.
    fyd_mod_desbloqueado = {}
    for fyd_d in fyd_dificuldades:
        fyd_mods_nivel = [fyd_m for fyd_m in fyd_modulos
                          if fyd_m["dificuldade_id"] == fyd_d["id"]]
        fyd_anterior_ok = True
        for fyd_m in fyd_mods_nivel:
            fyd_mod_desbloqueado[fyd_m["id"]] = bool(
                fyd_nivel_desbloqueado.get(fyd_d["id"], False) and fyd_anterior_ok)
            if fyd_m.get("obrigatorio") in (1, True, "1", None):
                fyd_obrig_mod = [fyd_e for fyd_e in fyd_exercicios
                                 if fyd_e["modulo_id"] == fyd_m["id"]
                                 and fyd_e.get("obrigatorio") in (1, True, "1", None)]
                fyd_anterior_ok = all(fyd_e["id"] in fyd_feitos
                                      for fyd_e in fyd_obrig_mod)
    fyd_atual = None
    for fyd_i, fyd_e in enumerate(fyd_exercicios, start=1):
        if (fyd_e["id"] not in fyd_feitos
                and fyd_mod_desbloqueado.get(fyd_e["modulo_id"], False)):
            fyd_dif = next((fyd_d for fyd_d in fyd_dificuldades
                            if fyd_d["id"] == fyd_e["dificuldade_id"]), {})
            fyd_mod = next((fyd_m for fyd_m in fyd_modulos
                            if fyd_m["id"] == fyd_e["modulo_id"]), {})
            fyd_do_nivel = [fyd_x for fyd_x in fyd_exercicios
                            if fyd_x["dificuldade_id"] == fyd_e["dificuldade_id"]]
            fyd_pos_nivel = [fyd_x["id"] for fyd_x in fyd_do_nivel].index(fyd_e["id"]) + 1
            fyd_atual = {"exercicio": fyd_e, "posicao": fyd_i, "total": fyd_total,
                         "posicao_nivel": fyd_pos_nivel,
                         "total_nivel": len(fyd_do_nivel),
                         "nivel": fyd_dif.get("nome", ""),
                         "modulo": fyd_mod.get("titulo", "")}
            break
    fyd_errados = {fyd_t["exercicio_id"] for fyd_t in fyd_tentativas
                   if fyd_t.get("acertou") not in (1, True, "1", "true")}
    # Revisão é opcional e separada: exercício já concluído com erro no caminho
    # pode ser revisto, mas nunca trava o avanço nem vira o "atual".
    fyd_revisao = [fyd_e for fyd_e in fyd_exercicios
                   if fyd_e["id"] in fyd_errados
                   and (not fyd_atual or fyd_e["id"] != fyd_atual["exercicio"]["id"])]
    if fyd_atual:
        fyd_recomendacao = ("Próximo passo: continue pelo exercício pendente. "
                            "Se quiser, a revisão abaixo é opcional e não trava seu avanço.")
    else:
        fyd_recomendacao = ("Recomendação: compartilhe seu badge e peça novos "
                            "módulos ao professor — o laboratório cresce pelo banco.")
    # Cards modernos: um por módulo, com estado e progresso próprios.
    fyd_dif_por_id = {fyd_d["id"]: fyd_d for fyd_d in fyd_dificuldades}
    fyd_cards = []
    for fyd_m in fyd_modulos:
        fyd_do_modulo = [fyd_e for fyd_e in fyd_exercicios
                         if fyd_e["modulo_id"] == fyd_m["id"]]
        fyd_feitos_mod = sum(1 for fyd_e in fyd_do_modulo if fyd_e["id"] in fyd_feitos)
        if fyd_do_modulo and fyd_feitos_mod == len(fyd_do_modulo):
            fyd_estado = "concluido"
        elif fyd_feitos_mod:
            fyd_estado = "em-andamento"
        else:
            fyd_estado = "a-comecar"
        fyd_ids_mod = {fyd_e["id"] for fyd_e in fyd_do_modulo}
        fyd_tent_mod = [fyd_t for fyd_t in fyd_tentativas
                        if fyd_t["exercicio_id"] in fyd_ids_mod]
        fyd_cards.append({
            "nota": fyd_calcular_nota(
                fyd_feitos_mod,
                len({fyd_t["exercicio_id"] for fyd_t in fyd_tent_mod}),
                len(fyd_tent_mod),
                sum(1 for fyd_t in fyd_tent_mod
                    if fyd_t.get("acertou") in (1, True, "1", "true"))),
            "modulo": fyd_m, "exercicios": fyd_do_modulo,
            "total": len(fyd_do_modulo), "concluidos": fyd_feitos_mod,
            "percentual": round(100 * fyd_feitos_mod / len(fyd_do_modulo))
            if fyd_do_modulo else 0,
            "estado": fyd_estado,
            "nivel": fyd_dif_por_id.get(fyd_m["dificuldade_id"], {}).get("nome", ""),
            "proximo": next((fyd_e for fyd_e in fyd_do_modulo
                             if fyd_e["id"] not in fyd_feitos), None),
            "desbloqueado": fyd_mod_desbloqueado.get(fyd_m["id"], False),
            "falta": next((fyd_n["falta"] for fyd_n in fyd_niveis
                           if fyd_n["dificuldade"]["id"] == fyd_m["dificuldade_id"]
                           and not fyd_n["desbloqueado"]), "")
                     or ("" if fyd_mod_desbloqueado.get(fyd_m["id"], False) else
                         "Conclua os exercícios obrigatórios do módulo anterior deste nível para abrir este módulo."),
        })
    fyd_trilhas = sorted({(fyd_m.get("trilha") or "Geral") for fyd_m in fyd_modulos})
    return {
        "cards": fyd_cards, "trilhas": fyd_trilhas,
        "revisao": fyd_revisao, "recomendacao": fyd_recomendacao,
        "dificuldades": fyd_dificuldades, "modulos": fyd_modulos,
        "exercicios": fyd_exercicios, "feitos": fyd_feitos,
        "xp_total": fyd_xp_total, "total": fyd_total,
        "concluidos": fyd_concluidos, "nota": fyd_nota,
        "percentual": round(100 * fyd_concluidos / fyd_total) if fyd_total else 0,
        "tentativas": len(fyd_tentativas), "acertos": fyd_acertos,
        "niveis": fyd_niveis, "atual": fyd_atual,
        "nivel_desbloqueado": fyd_nivel_desbloqueado,
        "modulo_desbloqueado": fyd_mod_desbloqueado,
    }


# ---------------------------------------------------------------- badge social
fyd_formatos_badge = {
    "quadrado": (1080, 1080),   # Instagram/Facebook feed
    "story": (1080, 1920),      # Instagram/Facebook Stories
    "link": (1200, 630),        # prévia de link (Open Graph)
}


def fyd_dados_badge_certificado(fyd_db, fyd_cert):
    fyd_dono = fyd_db.fyd_listar("fyd_usuarios", {"id": fyd_cert["usuario_id"]})
    fyd_nivel_linhas = (fyd_db.fyd_listar(
        "fyd_dificuldades", {"id": fyd_cert["dificuldade_id"]})
        if fyd_cert.get("dificuldade_id") else [])
    fyd_modelo_linhas = (fyd_db.fyd_listar(
        "fyd_modelos_certificado", {"id": fyd_cert["modelo_id"]})
        if fyd_cert.get("modelo_id") else [])
    fyd_modelo = fyd_modelo_linhas[0] if fyd_modelo_linhas else {}
    fyd_resumo = fyd_resumo_aluno(fyd_db, fyd_cert["usuario_id"])
    fyd_nivel_resumo = next(
        (fyd_n for fyd_n in fyd_resumo["niveis"]
         if fyd_n["dificuldade"]["id"] == fyd_cert["dificuldade_id"]), {})
    return {
        "tipo": "certificado",
        "nome": fyd_dono[0]["nome"] if fyd_dono else "Aluno FydelisLab",
        "nivel": (fyd_nivel_linhas[0]["nome"] if fyd_nivel_linhas
                  else fyd_cert.get("trilha") or "Trilha"),
        "conquista": fyd_modelo.get("titulo") or "Certificado de conclusão",
        "modelo": fyd_modelo,
        "nota": fyd_nivel_resumo.get("nota", fyd_resumo["nota"]),
        "xp": fyd_nivel_resumo.get("xp", fyd_resumo["xp_total"]),
        "data": str(fyd_cert["emitido_em"])[:10],
        "codigo": fyd_cert["codigo"],
    }


def fyd_dados_badge_progresso(fyd_db, fyd_usuario):
    fyd_resumo = fyd_resumo_aluno(fyd_db, fyd_usuario["id"])
    fyd_atual = fyd_resumo["atual"] or {}
    return {
        "tipo": "progresso",
        "nome": fyd_usuario["nome"],
        "nivel": fyd_atual.get("nivel", "Todos os níveis"),
        "conquista": (f"Badge de progresso — {fyd_resumo['concluidos']} de "
                      f"{fyd_resumo['total']} exercícios"),
        "nota": fyd_resumo["nota"],
        "xp": fyd_resumo["xp_total"],
        "data": date.today().isoformat(),
        "codigo": "",
        "resumo": fyd_resumo,
    }


def fyd_legenda_badge(fyd_dados, fyd_url_publica):
    fyd_base = (
        f"Conquistei no FydelisLab: {fyd_dados['conquista']} "
        f"(nível {fyd_dados['nivel']}), nota {fyd_fmt_nota(fyd_dados['nota'])} "
        f"e {fyd_dados['xp']} XP. Laboratório de estudo e defesa do "
        f"FydelisTechOS — aprender para proteger.")
    if fyd_dados.get("codigo"):
        fyd_base += (f" Verifique meu certificado: {fyd_url_publica} "
                     f"(código {fyd_dados['codigo']}).")
    else:
        fyd_base += f" Conheça: {fyd_url_publica}"
    return (fyd_base + " #FydelisLab #FydelisTechOS #Ciberseguranca "
            "#SegurancaDaInformacao #Linux #EthicalHacking #EstudoEDefesa")


def fyd_links_compartilhar(fyd_legenda, fyd_url_publica):
    fyd_u = urllib.parse.quote(fyd_url_publica, safe="")
    fyd_t = urllib.parse.quote(fyd_legenda, safe="")
    return {
        "facebook": f"https://www.facebook.com/sharer/sharer.php?u={fyd_u}",
        "whatsapp": f"https://wa.me/?text={fyd_t}",
        "x": f"https://twitter.com/intent/tweet?text={fyd_t}",
        "linkedin": ("https://www.linkedin.com/sharing/share-offsite/"
                     f"?url={fyd_u}"),
    }


def fyd_fonte_badge(fyd_tamanho, fyd_negrito=False):
    fyd_candidatas = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if fyd_negrito
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if fyd_negrito else "C:/Windows/Fonts/arial.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if fyd_negrito
        else "/System/Library/Fonts/Supplemental/Arial.ttf",
    ]
    for fyd_caminho in fyd_candidatas:
        if os.path.exists(fyd_caminho):
            return ImageFont.truetype(fyd_caminho, fyd_tamanho)
    return ImageFont.load_default(size=fyd_tamanho)


def fyd_quebrar_texto(fyd_desenho, fyd_texto, fyd_fonte, fyd_largura_max):
    fyd_linhas, fyd_atual = [], ""
    for fyd_palavra in str(fyd_texto).split():
        fyd_teste = (fyd_atual + " " + fyd_palavra).strip()
        if fyd_desenho.textlength(fyd_teste, font=fyd_fonte) <= fyd_largura_max:
            fyd_atual = fyd_teste
        else:
            if fyd_atual:
                fyd_linhas.append(fyd_atual)
            fyd_atual = fyd_palavra
    if fyd_atual:
        fyd_linhas.append(fyd_atual)
    return fyd_linhas or [""]


def fyd_gerar_badge_png(fyd_dados, fyd_formato):
    """Badge PNG com logo/cores FydelisTechOS, texto sempre dentro da arte."""
    fyd_largura, fyd_altura = fyd_formatos_badge[fyd_formato]
    fyd_img = Image.new("RGB", (fyd_largura, fyd_altura), (7, 4, 24))
    fyd_desenho = ImageDraw.Draw(fyd_img, "RGBA")
    for fyd_y in range(fyd_altura):
        fyd_t = fyd_y / max(1, fyd_altura - 1)
        fyd_cor = (int(18 + 10 * fyd_t), int(8 + 34 * fyd_t),
                   int(54 + 52 * (1 - fyd_t)))
        fyd_desenho.line([(0, fyd_y), (fyd_largura, fyd_y)], fill=fyd_cor)
    fyd_margem = int(fyd_largura * 0.055)
    fyd_desenho.rounded_rectangle(
        [fyd_margem // 2, fyd_margem // 2,
         fyd_largura - fyd_margem // 2, fyd_altura - fyd_margem // 2],
        radius=42, outline=(57, 255, 142), width=6)
    fyd_desenho.rounded_rectangle(
        [fyd_margem // 2 + 14, fyd_margem // 2 + 14,
         fyd_largura - fyd_margem // 2 - 14, fyd_altura - fyd_margem // 2 - 14],
        radius=34, outline=(168, 85, 247), width=3)

    fyd_escala = {"quadrado": 1.0, "story": 1.0, "link": 0.60}[fyd_formato]
    fyd_logo_tam = int((300 if fyd_formato == "story" else
                        190 if fyd_formato == "quadrado" else 170) * fyd_escala)
    fyd_y = int(fyd_altura * {"story": 0.16, "quadrado": 0.11, "link": 0.045}[fyd_formato])
    fyd_logo_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                 "static", "logo-fydelis.png")
    if os.path.exists(fyd_logo_path):
        fyd_logo = Image.open(fyd_logo_path).convert("RGBA")
        fyd_logo.thumbnail((fyd_logo_tam, fyd_logo_tam))
        fyd_img.paste(fyd_logo, ((fyd_largura - fyd_logo.width) // 2, fyd_y),
                      fyd_logo)
        fyd_y += fyd_logo.height + int(18 * fyd_escala)

    def fyd_texto_centro(fyd_texto, fyd_tamanho, fyd_cor, fyd_negrito=False,
                         fyd_espaco=1.18, fyd_max_linhas=3):
        nonlocal fyd_y
        fyd_fonte = fyd_fonte_badge(int(fyd_tamanho * fyd_escala), fyd_negrito)
        fyd_linhas = fyd_quebrar_texto(
            fyd_desenho, fyd_texto, fyd_fonte, fyd_largura - 2 * fyd_margem)
        for fyd_linha in fyd_linhas[:fyd_max_linhas]:
            fyd_w = fyd_desenho.textlength(fyd_linha, font=fyd_fonte)
            fyd_desenho.text(((fyd_largura - fyd_w) / 2, fyd_y), fyd_linha,
                             font=fyd_fonte, fill=fyd_cor)
            fyd_y += int(fyd_tamanho * fyd_escala * fyd_espaco)
        fyd_y += int(10 * fyd_escala)

    fyd_texto_centro("FydelisLab", 64, (244, 246, 255), True, fyd_max_linhas=1)
    fyd_texto_centro("FydelisTechOS — Interface de Treinamento", 30,
                     (53, 196, 255), fyd_max_linhas=2)
    if fyd_formato == "story":
        fyd_y += int(70 * fyd_escala)
    fyd_texto_centro(fyd_dados["conquista"].upper(), 44, (57, 255, 142), True)
    fyd_texto_centro(fyd_dados["nome"], 58, (255, 255, 255), True)
    fyd_texto_centro(f"Nível {fyd_dados['nivel']}", 42, (201, 210, 255), True,
                     fyd_max_linhas=2)
    fyd_texto_centro(
        f"Nota {fyd_fmt_nota(fyd_dados['nota'])}  •  {fyd_dados['xp']} XP",
        46, (255, 209, 102), True, fyd_max_linhas=1)
    fyd_rodape = f"Data: {fyd_dados['data']}"
    if fyd_dados.get("codigo"):
        fyd_rodape += f"  •  Código: {fyd_dados['codigo']}"
    fyd_texto_centro(fyd_rodape, 30, (201, 210, 255), fyd_max_linhas=2)
    fyd_texto_centro("Estudo e defesa — aprender para proteger", 30,
                     (167, 255, 208), True, fyd_max_linhas=2)
    fyd_buffer = io.BytesIO()
    fyd_img.save(fyd_buffer, format="PNG", optimize=True)
    fyd_buffer.seek(0)
    return fyd_buffer


def fyd_resposta_badge(fyd_dados, fyd_formato, fyd_baixar=False):
    if fyd_formato not in fyd_formatos_badge:
        abort(404, "Formato de badge não encontrado.")
    fyd_nome = f"badge-fydelislab-{fyd_formato}.png"
    return send_file(fyd_gerar_badge_png(fyd_dados, fyd_formato),
                     mimetype="image/png", as_attachment=fyd_baixar,
                     download_name=fyd_nome, max_age=0)


def fyd_certificado_por_codigo(fyd_db, fyd_codigo):
    fyd_linhas = fyd_db.fyd_listar(
        "fyd_certificados", {"codigo": str(fyd_codigo).strip().upper()})
    return fyd_linhas[0] if fyd_linhas else None


# ---------------------------------------------------------------- rotas públicas
@fyd_app.route("/")
def fyd_inicio():
    if g.fyd_usuario:
        return redirect(url_for("fyd_painel"))
    fyd_db = fyd_obter_banco()
    fyd_difs = sorted([d for d in fyd_db.fyd_listar("fyd_dificuldades") if fyd_ativo(d)],
                      key=lambda d: int(d.get("ordem") or 0))
    fyd_mods = [m for m in fyd_db.fyd_listar("fyd_modulos") if fyd_ativo(m)]
    fyd_exs = [e for e in fyd_db.fyd_listar("fyd_exercicios") if fyd_ativo(e)]
    fyd_secoes = [{"dificuldade": d,
                   "modulos": [m for m in fyd_mods if m["dificuldade_id"] == d["id"]],
                   "total_exercicios": len([e for e in fyd_exs if e["dificuldade_id"] == d["id"]])}
                  for d in fyd_difs]
    return render_template("inicio.html", fyd_secoes_nivel=fyd_secoes)


@fyd_app.route("/saude")
def fyd_saude():
    fyd_db = fyd_obter_banco()
    return {"status": "ok", "modo": fyd_db.modo, "versao": FYD_VERSAO_LAB,
            "modulos": len([fyd_m for fyd_m in fyd_db.fyd_listar("fyd_modulos")
                            if fyd_ativo(fyd_m)]),
            "exercicios": len([fyd_e for fyd_e in fyd_db.fyd_listar("fyd_exercicios")
                               if fyd_ativo(fyd_e)])}


@fyd_app.route("/cadastro", methods=["GET", "POST"])
def fyd_cadastro():
    if g.fyd_usuario:
        flash("Você já está conectado. Voltei para o seu painel.", "ok")
        return redirect(url_for("fyd_painel"))
    if request.method == "POST":
        fyd_nome = request.form.get("nome", "").strip()[:80]
        fyd_email = request.form.get("email", "").strip().lower()[:120]
        fyd_senha = request.form.get("senha", "")
        fyd_db = fyd_obter_banco()
        if request.form.get("aceite") != "1":
            flash("Para criar conta, aceite o termo: estudo e defesa, "
                  "nunca acesso não autorizado ou dano.", "erro")
        elif len(fyd_nome) < 2 or "@" not in fyd_email or len(fyd_senha) < 8:
            flash("Confira: nome, e-mail válido e senha com pelo menos 8 caracteres.", "erro")
        elif fyd_db.fyd_listar("fyd_usuarios", {"email": fyd_email}):
            flash("Este e-mail já tem conta. Faça login.", "erro")
        else:
            fyd_id = fyd_novo_id()
            fyd_db.fyd_inserir("fyd_usuarios", {
                "id": fyd_id, "nome": fyd_nome, "email": fyd_email,
                "senha_hash": fyd_hash_senha(fyd_senha), "papel": "aluno",
                "ativo": 1, "criado_em": fyd_agora()})
            session["fyd_usuario_id"] = fyd_id
            session["fyd_sessao_versao"] = 1
            fyd_registrar_evento(fyd_db, "cadastro",
                                 {"id": fyd_id, "email": fyd_email})
            flash("Conta criada. Bons estudos!", "ok")
            return redirect(url_for("fyd_painel"))
    return render_template("cadastro.html")


@fyd_app.route("/login", methods=["GET", "POST"])
def fyd_login():
    if g.fyd_usuario:
        flash("Você já está conectado. Voltei para o seu painel.", "ok")
        return redirect(url_for("fyd_painel"))
    if request.method == "POST":
        fyd_email = request.form.get("email", "").strip().lower()[:120]
        fyd_senha = request.form.get("senha", "")
        fyd_agora_ts = time.time()
        fyd_recentes = [fyd_t for fyd_t in fyd_tentativas_login.get(fyd_email, [])
                        if fyd_agora_ts - fyd_t < 300]
        if len(fyd_recentes) >= 8:
            fyd_registrar_evento(fyd_obter_banco(), "login_bloqueado_rate_limit",
                                 fyd_email=fyd_email,
                                 fyd_detalhe="8 tentativas em 5 minutos")
            flash("Muitas tentativas. Espere alguns minutos e tente de novo.", "erro")
            return render_template("login.html"), 429
        fyd_linhas = fyd_obter_banco().fyd_listar("fyd_usuarios", {"email": fyd_email})
        fyd_usuario = fyd_linhas[0] if fyd_linhas else None
        if (fyd_usuario and fyd_ativo(fyd_usuario)
                and (fyd_usuario.get("status") or "ativo") == "ativo"
                and fyd_conferir_senha(fyd_senha, fyd_usuario["senha_hash"])):
            fyd_tentativas_login.pop(fyd_email, None)
            session["fyd_usuario_id"] = fyd_usuario["id"]
            session["fyd_sessao_versao"] = int(fyd_usuario.get("sessao_versao") or 1)
            session["fyd_csrf"] = secrets.token_hex(16)
            fyd_registrar_evento(fyd_obter_banco(), "login_ok", fyd_usuario)
            return redirect(url_for("fyd_painel"))
        fyd_tentativas_login[fyd_email] = fyd_recentes + [fyd_agora_ts]
        fyd_motivo_falha = ("conta bloqueada/removida" if fyd_usuario and (
            not fyd_ativo(fyd_usuario)
            or (fyd_usuario.get("status") or "ativo") != "ativo")
            else "credencial não confere")
        fyd_registrar_evento(fyd_obter_banco(), "login_falho", fyd_usuario,
                             fyd_email=fyd_email, fyd_detalhe=fyd_motivo_falha)
        if fyd_usuario and (fyd_usuario.get("status") or "ativo") == "bloqueado":
            flash("Conta bloqueada pelo administrador. Procure o professor.", "erro")
        else:
            flash("E-mail ou senha não conferem.", "erro")
    return render_template("login.html")


@fyd_app.route("/sair", methods=["POST"])
def fyd_sair():
    session.clear()
    flash("Você saiu. Até logo!", "ok")
    return redirect(url_for("fyd_inicio"))


@fyd_app.route("/verificar", methods=["GET", "POST"])
def fyd_verificar():
    fyd_resultado = None
    fyd_codigo = (request.form.get("codigo") or request.args.get("codigo") or "")
    fyd_codigo = fyd_codigo.strip().upper()[:20]
    if fyd_codigo:
        fyd_db = fyd_obter_banco()
        fyd_linhas = fyd_db.fyd_listar("fyd_certificados", {"codigo": fyd_codigo})
        if fyd_linhas and fyd_linhas[0].get("revogado_em"):
            fyd_resultado = {"valido": False, "codigo": fyd_codigo,
                             "revogado": True}
        elif fyd_linhas:
            fyd_cert = fyd_linhas[0]
            fyd_dono = fyd_db.fyd_listar("fyd_usuarios", {"id": fyd_cert["usuario_id"]})
            fyd_nivel = (fyd_db.fyd_listar("fyd_dificuldades",
                                           {"id": fyd_cert["dificuldade_id"]})
                         if fyd_cert.get("dificuldade_id") else [])
            fyd_modelo = (fyd_db.fyd_listar(
                "fyd_modelos_certificado", {"id": fyd_cert["modelo_id"]})
                if fyd_cert.get("modelo_id") else [])
            fyd_resultado = {
                "valido": True,
                "nome": fyd_dono[0]["nome"] if fyd_dono else "Aluno FydelisLab",
                "nivel": (fyd_nivel[0]["nome"] if fyd_nivel
                          else fyd_cert.get("trilha") or "Trilha"),
                "titulo": (fyd_modelo[0]["titulo"] if fyd_modelo
                           else "Certificado de conclusão"),
                "origem": fyd_cert.get("origem") or "automatico",
                "emitido_em": str(fyd_cert["emitido_em"])[:10],
                "codigo": fyd_cert["codigo"],
            }
        else:
            fyd_resultado = {"valido": False, "codigo": fyd_codigo}
    return render_template("verificar.html", fyd_resultado=fyd_resultado)


# ---------------------------------------------------------------- aluno
@fyd_app.route("/painel")
@fyd_exige_login
def fyd_painel():
    fyd_db = fyd_obter_banco()
    fyd_emitir_certificados(fyd_db, g.fyd_usuario)
    fyd_resumo = fyd_resumo_aluno(fyd_db, g.fyd_usuario["id"])
    fyd_certs = fyd_db.fyd_listar("fyd_certificados",
                                  {"usuario_id": g.fyd_usuario["id"]})
    fyd_busca = request.args.get("q", "").strip()[:80]
    fyd_trilha = request.args.get("trilha", "").strip()[:60]
    fyd_nivel = request.args.get("nivel", "").strip()[:60]
    fyd_estado = request.args.get("estado", "").strip()[:30]
    fyd_cards = []
    for fyd_card in fyd_resumo["cards"]:
        fyd_m = fyd_card["modulo"]
        if fyd_trilha and (fyd_m.get("trilha") or "Geral") != fyd_trilha:
            continue
        if fyd_nivel and fyd_card["nivel"] != fyd_nivel:
            continue
        if fyd_estado and fyd_card["estado"] != fyd_estado:
            continue
        if fyd_busca:
            fyd_texto = " ".join([
                fyd_m.get("titulo", ""), fyd_m.get("descricao", ""),
                fyd_m.get("trilha", ""), fyd_card["nivel"],
                " ".join(fyd_e["titulo"] for fyd_e in fyd_card["exercicios"])]).lower()
            if fyd_busca.lower() not in fyd_texto:
                continue
        fyd_cards.append(fyd_card)
    fyd_e_admin = g.fyd_usuario.get("papel") == "admin"
    if not fyd_e_admin:
        fyd_cards = [c for c in fyd_cards
                     if fyd_resumo["nivel_desbloqueado"].get(
                         c["modulo"]["dificuldade_id"], False)]
    fyd_secoes = []
    for fyd_nivel_resumo in fyd_resumo["niveis"]:
        fyd_nome_nivel = fyd_nivel_resumo["dificuldade"]["nome"]
        fyd_mostrar = fyd_e_admin or fyd_nivel_resumo["desbloqueado"]
        fyd_secoes.append({**fyd_nivel_resumo,
                           "cards": [c for c in fyd_cards if c["nivel"] == fyd_nome_nivel]
                           if fyd_mostrar else []})
    return render_template(
        "painel.html", fyd_resumo=fyd_resumo, fyd_cards=fyd_cards,
        fyd_secoes_nivel=fyd_secoes,
        fyd_dificuldades=fyd_resumo["dificuldades"],
        fyd_modulos=fyd_resumo["modulos"],
        fyd_exercicios=fyd_resumo["exercicios"], fyd_feitos=fyd_resumo["feitos"],
        fyd_xp_total=fyd_resumo["xp_total"], fyd_certificados=fyd_certs,
        fyd_busca=fyd_busca, fyd_trilha_sel=fyd_trilha,
        fyd_nivel_sel=fyd_nivel, fyd_estado_sel=fyd_estado)

fyd_terminais = {
    "fydelterm": {"nome": "fydelterm — terminal Linux do FydelisTechOS",
                  "prompt": "operador@fydelterm:~$"},
    "powershell": {"nome": "PowerShell — terminal Windows simulado",
                   "prompt": r"PS C:\Users\Operador>"},
    "mikrotik": {"nome": "MikroTik RouterOS — terminal simulado",
                 "prompt": "[operador@MikroTik] >"},
    "fortinet": {"nome": "Fortinet FortiGate — CLI simulada",
                 "prompt": "FortiGate-Lab #"},
    "comum": {"nome": "Resposta do exercício", "prompt": "resposta>"},
    "disassembler": {"nome": "fyd-disasm — Assembly e disassembler simulado",
                     "prompt": "fyd-disasm>"},
}


def fyd_video_embed(fyd_url):
    """Valida vídeo do admin e devolve embed seguro, sem autoplay."""
    import urllib.parse as fyd_parse
    fyd_url = (fyd_url or "").strip()
    if not fyd_url:
        return None
    fyd_partes = fyd_parse.urlparse(fyd_url)
    if fyd_partes.scheme != "https" or not fyd_partes.netloc:
        return None
    fyd_host = fyd_partes.netloc.lower().split(":")[0]
    if fyd_host in ("www.youtube.com", "youtube.com", "m.youtube.com"):
        fyd_id = fyd_parse.parse_qs(fyd_partes.query).get("v", [""])[0]
        if fyd_id and all(c.isalnum() or c in "-_" for c in fyd_id):
            return {"tipo": "iframe",
                    "src": f"https://www.youtube-nocookie.com/embed/{fyd_id}?rel=0"}
    if fyd_host == "youtu.be":
        fyd_id = fyd_partes.path.strip("/")
        if fyd_id and all(c.isalnum() or c in "-_" for c in fyd_id):
            return {"tipo": "iframe",
                    "src": f"https://www.youtube-nocookie.com/embed/{fyd_id}?rel=0"}
    if fyd_host in ("vimeo.com", "www.vimeo.com"):
        fyd_id = fyd_partes.path.strip("/").split("/")[0]
        if fyd_id.isdigit():
            return {"tipo": "iframe",
                    "src": f"https://player.vimeo.com/video/{fyd_id}"}
    if fyd_partes.path.lower().endswith((".mp4", ".webm")):
        return {"tipo": "arquivo", "src": fyd_url}
    return None


@fyd_app.route("/exercicio/<fyd_exercicio_id>", methods=["GET", "POST"])
@fyd_exige_login
def fyd_exercicio(fyd_exercicio_id):
    fyd_db = fyd_obter_banco()
    fyd_linhas = fyd_db.fyd_listar("fyd_exercicios", {"id": fyd_exercicio_id})
    if not fyd_linhas or not fyd_ativo(fyd_linhas[0]):
        abort(404, "Exercício não encontrado.")
    fyd_ex = fyd_linhas[0]
    if g.fyd_usuario.get("papel") != "admin":
        fyd_resumo_gate = fyd_resumo_aluno(fyd_db, g.fyd_usuario["id"])
        fyd_ja_concluiu = fyd_ex["id"] in fyd_resumo_gate["feitos"]
        if (not fyd_ja_concluiu
                and not fyd_resumo_gate["modulo_desbloqueado"].get(fyd_ex["modulo_id"], False)):
            fyd_card_gate = next((c for c in fyd_resumo_gate["cards"]
                                  if c["modulo"]["id"] == fyd_ex["modulo_id"]), {})
            fyd_registrar_evento(
                fyd_db, "manipulacao_progressao", g.fyd_usuario,
                fyd_detalhe=f"Acesso barrado a exercício bloqueado/fora de ordem: {fyd_ex['titulo']}")
            abort(403, "Este módulo ainda está bloqueado. " +
                  (fyd_card_gate.get("falta") or
                   "Conclua a etapa anterior para merecer o desbloqueio."))
    fyd_tipo = fyd_ex.get("terminal_tipo") or "fydelterm"
    if fyd_tipo not in fyd_terminais:
        fyd_tipo = "comum"
    fyd_chave_hist = "fyd_hist_" + fyd_ex["id"][:8]
    fyd_historico = session.get(fyd_chave_hist, [])
    fyd_feedback = None
    if request.method == "POST":
        fyd_forjados = [c for c in request.form
                        if c.lower() in ("xp", "xp_ganho", "nota", "concluido",
                                         "concluido_em", "certificado",
                                         "desbloqueado", "progresso")]
        if fyd_forjados:
            fyd_registrar_evento(
                fyd_db, "manipulacao_progressao", g.fyd_usuario,
                fyd_detalhe="POST forjado tentando decidir progresso: " + ",".join(fyd_forjados))
            abort(400, "Progresso, XP, nota e certificado são calculados só pelo servidor.")
        fyd_resposta = request.form.get("resposta", "").strip()[:300]
        fyd_meta = fyd_normalizar(fyd_resposta)
        if fyd_meta in ("clear", "limpar", "cls"):
            fyd_historico = []
            session[fyd_chave_hist] = fyd_historico
            fyd_feedback = {"acertou": None, "texto": "Terminal limpo.",
                            "explicacao": "", "saida": ""}
        elif fyd_meta in ("help", "ajuda", "dica"):
            fyd_saida = "Dica: " + (fyd_ex.get("dica") or "Leia o enunciado com calma.")
            fyd_historico = (fyd_historico + [
                {"comando": fyd_resposta, "saida": fyd_saida, "certo": None}])[-8:]
            session[fyd_chave_hist] = fyd_historico
            fyd_feedback = {"acertou": None, "texto": "Ajuda do terminal simulado.",
                            "explicacao": "", "saida": fyd_saida}
        else:
            fyd_acertou = fyd_resposta_certa(fyd_ex, fyd_resposta)
            from datetime import datetime as _fyd_dt, timezone as _fyd_tz
            fyd_agora_dt = _fyd_dt.now(_fyd_tz.utc)
            fyd_recentes_min = 0
            for fyd_t in fyd_db.fyd_listar("fyd_tentativas",
                                           {"usuario_id": g.fyd_usuario["id"]}):
                try:
                    fyd_quando = _fyd_dt.fromisoformat(str(fyd_t.get("criado_em")))
                    if (fyd_agora_dt - fyd_quando).total_seconds() < 60:
                        fyd_recentes_min += 1
                except Exception:
                    pass
            if fyd_recentes_min >= 60:
                fyd_registrar_evento(
                    fyd_db, "manipulacao_progressao", g.fyd_usuario,
                    fyd_detalhe="Muitas respostas em 1 minuto: possível replay/automação abusiva.")
                abort(429, "Muitas respostas seguidas. Respire, leia a dica e tente de novo em instantes.")
            fyd_db.fyd_inserir("fyd_tentativas", {
                "id": fyd_novo_id(), "usuario_id": g.fyd_usuario["id"],
                "exercicio_id": fyd_ex["id"], "acertou": 1 if fyd_acertou else 0,
                "criado_em": fyd_agora()})
            fyd_recentes_ex = [fyd_t for fyd_t in fyd_db.fyd_listar(
                "fyd_tentativas", {"usuario_id": g.fyd_usuario["id"]})
                if fyd_t["exercicio_id"] == fyd_ex["id"]]
            if len(fyd_recentes_ex) in (8, 16, 32):
                fyd_registrar_evento(
                    fyd_db, "respostas_repetidas", g.fyd_usuario,
                    fyd_detalhe=f"{len(fyd_recentes_ex)} tentativas no exercício {fyd_ex['titulo']}")
            if fyd_acertou:
                fyd_ja = fyd_db.fyd_listar("fyd_progresso", {
                    "usuario_id": g.fyd_usuario["id"], "exercicio_id": fyd_ex["id"]})
                if not fyd_ja:
                    fyd_db.fyd_inserir("fyd_progresso", {
                        "id": fyd_novo_id(), "usuario_id": g.fyd_usuario["id"],
                        "exercicio_id": fyd_ex["id"],
                        "xp_ganho": int(fyd_ex.get("xp") or 0),
                        "concluido_em": fyd_agora()})
                fyd_emitir_certificados(fyd_db, g.fyd_usuario)
                fyd_saida = fyd_ex.get("saida_simulada") or "(comando aceito no laboratório simulado)"
                fyd_feedback = {"acertou": True,
                                "texto": "Parabéns! Você conseguiu!",
                                "xp_ganho": 0 if fyd_ja else int(fyd_ex.get("xp") or 0),
                                "ja_tinha": bool(fyd_ja),
                                "explicacao": fyd_ex.get("explicacao", ""),
                                "saida": fyd_saida}
            else:
                fyd_saida = ("fydelterm: esse comando não resolve esta missão. "
                             "Nada foi executado de verdade. Leia a dica "
                             "(digite help) e tente de novo.")
                fyd_feedback = {"acertou": False,
                                "texto": "TENTE DE NOVO — ainda não é essa.",
                                "explicacao": "", "saida": fyd_saida}
            fyd_historico = (fyd_historico + [
                {"comando": fyd_resposta[:200], "saida": fyd_saida[:1200],
                 "certo": fyd_acertou}])[-8:]
            session[fyd_chave_hist] = fyd_historico
    fyd_resumo = fyd_resumo_aluno(fyd_db, g.fyd_usuario["id"])
    # Nunca mandar resposta_esperada/alternativas para o navegador.
    fyd_publico = {fyd_c: fyd_ex.get(fyd_c) for fyd_c in
                   ("id", "titulo", "enunciado", "objetivo", "situacao", "passo",
                    "formato_exemplo", "dica", "xp", "codigo_trecho",
                    "tipo_exercicio", "linguagem", "video_titulo", "video_descricao",
                    "video_transcricao")}
    fyd_modulo_ex = next((fyd_m for fyd_m in fyd_resumo["modulos"]
                          if fyd_m["id"] == fyd_ex["modulo_id"]), {})
    fyd_video = fyd_video_embed(fyd_ex.get("video_url")) or fyd_video_embed(
        fyd_modulo_ex.get("video_url"))
    if fyd_video and not fyd_publico.get("video_titulo"):
        for fyd_c in ("video_titulo", "video_descricao", "video_transcricao"):
            fyd_publico[fyd_c] = fyd_modulo_ex.get(fyd_c, "")
    fyd_card = next((fyd_c for fyd_c in fyd_resumo["cards"]
                     if fyd_c["modulo"]["id"] == fyd_ex["modulo_id"]), None)
    fyd_ids_ordenados = [fyd_e["id"] for fyd_e in fyd_resumo["exercicios"]]
    fyd_pos_atual = fyd_ids_ordenados.index(fyd_ex["id"]) if fyd_ex["id"] in fyd_ids_ordenados else -1
    fyd_proximo_rel = None
    for fyd_e in fyd_resumo["exercicios"][fyd_pos_atual + 1:]:
        if (fyd_e["id"] not in fyd_resumo["feitos"]
                and fyd_resumo["modulo_desbloqueado"].get(fyd_e["modulo_id"], False)):
            fyd_dif_rel = next((d for d in fyd_resumo["dificuldades"]
                                if d["id"] == fyd_e["dificuldade_id"]), {})
            fyd_mod_rel = next((m for m in fyd_resumo["modulos"]
                                if m["id"] == fyd_e["modulo_id"]), {})
            fyd_proximo_rel = {"exercicio": fyd_e, "nivel": fyd_dif_rel.get("nome", ""),
                               "modulo": fyd_mod_rel.get("titulo", "")}
            break
    return render_template(
        "exercicio.html", fyd_ex=fyd_publico, fyd_feedback=fyd_feedback,
        fyd_concluido=fyd_ex["id"] in fyd_resumo["feitos"],
        fyd_terminal=fyd_terminais[fyd_tipo], fyd_terminal_tipo=fyd_tipo,
        fyd_historico=fyd_historico, fyd_proximo=fyd_proximo_rel or fyd_resumo["atual"],
        fyd_resumo=fyd_resumo, fyd_card=fyd_card, fyd_video=fyd_video)


@fyd_app.route("/glossario")
def fyd_glossario():
    fyd_db = fyd_obter_banco()
    try:
        fyd_termos = sorted(
            [fyd_g for fyd_g in fyd_db.fyd_listar("fyd_glossario") if fyd_ativo(fyd_g)],
            key=lambda fyd_g: int(fyd_g.get("ordem") or 0))
    except Exception:
        fyd_termos = []
    return render_template("glossario.html", fyd_termos=fyd_termos)


@fyd_app.route("/certificados")
@fyd_exige_login
def fyd_certificados():
    fyd_db = fyd_obter_banco()
    fyd_emitir_certificados(fyd_db, g.fyd_usuario)
    fyd_certs = fyd_db.fyd_listar("fyd_certificados",
                                  {"usuario_id": g.fyd_usuario["id"]})
    fyd_niveis = {fyd_d["id"]: fyd_d["nome"]
                  for fyd_d in fyd_db.fyd_listar("fyd_dificuldades")}
    try:
        fyd_modelos = {fyd_m["id"]: fyd_m for fyd_m in
                       fyd_db.fyd_listar("fyd_modelos_certificado")}
    except Exception:
        fyd_modelos = {}
    return render_template("certificados.html", fyd_certificados=fyd_certs,
                           fyd_niveis=fyd_niveis, fyd_modelos=fyd_modelos)


@fyd_app.route("/certificado/<fyd_codigo>")
@fyd_exige_login
def fyd_certificado(fyd_codigo):
    fyd_db = fyd_obter_banco()
    fyd_linhas = fyd_db.fyd_listar("fyd_certificados",
                                   {"codigo": fyd_codigo.strip().upper()})
    if not fyd_linhas or fyd_linhas[0]["usuario_id"] != g.fyd_usuario["id"]:
        abort(404, "Certificado não encontrado.")
    fyd_cert = fyd_linhas[0]
    fyd_nivel = (fyd_db.fyd_listar("fyd_dificuldades",
                                   {"id": fyd_cert["dificuldade_id"]})
                 if fyd_cert.get("dificuldade_id") else [])
    fyd_modelo = (fyd_db.fyd_listar(
        "fyd_modelos_certificado", {"id": fyd_cert["modelo_id"]})
        if fyd_cert.get("modelo_id") else [])
    return render_template(
        "certificado.html", fyd_cert=fyd_cert,
        fyd_modelo=fyd_modelo[0] if fyd_modelo else {},
        fyd_dados=fyd_dados_badge_certificado(fyd_db, fyd_cert),
        fyd_nivel=(fyd_nivel[0]["nome"] if fyd_nivel
                   else fyd_cert.get("trilha") or "Trilha"),
        fyd_data=str(fyd_cert["emitido_em"])[:10])


# ---------------------------------------------------------------- badge social
def fyd_renderizar_badge(fyd_dados, fyd_url_publica, fyd_url_imagem,
                         fyd_prefixo_download, fyd_publico=False):
    fyd_legenda = fyd_legenda_badge(fyd_dados, fyd_url_publica)
    return render_template(
        "badge.html", fyd_dados=fyd_dados, fyd_legenda=fyd_legenda,
        fyd_url_publica=fyd_url_publica, fyd_url_imagem=fyd_url_imagem,
        fyd_prefixo_download=fyd_prefixo_download, fyd_publico=fyd_publico,
        fyd_links=fyd_links_compartilhar(fyd_legenda, fyd_url_publica))


@fyd_app.route("/badge")
@fyd_exige_login
def fyd_badge():
    """Badge do certificado mais recente; sem certificado, badge de progresso."""
    fyd_db = fyd_obter_banco()
    fyd_emitir_certificados(fyd_db, g.fyd_usuario)
    fyd_certs = sorted(
        fyd_db.fyd_listar("fyd_certificados", {"usuario_id": g.fyd_usuario["id"]}),
        key=lambda fyd_c: str(fyd_c.get("emitido_em") or ""))
    if fyd_certs:
        return redirect(url_for("fyd_badge_certificado",
                                fyd_codigo=fyd_certs[-1]["codigo"]))
    fyd_resumo = fyd_resumo_aluno(fyd_db, g.fyd_usuario["id"])
    if fyd_resumo["concluidos"] == 0:
        flash("Complete o primeiro exercício para gerar seu badge de progresso.",
              "aviso")
        return redirect(url_for("fyd_painel"))
    return redirect(url_for("fyd_badge_progresso"))


@fyd_app.route("/badge/progresso")
@fyd_exige_login
def fyd_badge_progresso():
    fyd_db = fyd_obter_banco()
    fyd_dados = fyd_dados_badge_progresso(fyd_db, g.fyd_usuario)
    if fyd_dados["resumo"]["concluidos"] == 0:
        flash("Complete o primeiro exercício para gerar seu badge de progresso.",
              "aviso")
        return redirect(url_for("fyd_painel"))
    fyd_url_publica = url_for("fyd_inicio", _external=True)
    return fyd_renderizar_badge(
        fyd_dados, fyd_url_publica,
        url_for("fyd_badge_progresso_imagem", fyd_formato="quadrado"),
        "/badge/progresso/imagem")


@fyd_app.route("/badge/progresso/imagem/<fyd_formato>.png")
@fyd_exige_login
def fyd_badge_progresso_imagem(fyd_formato):
    fyd_dados = fyd_dados_badge_progresso(fyd_obter_banco(), g.fyd_usuario)
    if fyd_dados["resumo"]["concluidos"] == 0:
        abort(404, "Badge de progresso ainda não disponível.")
    return fyd_resposta_badge(fyd_dados, fyd_formato,
                              fyd_baixar=request.args.get("baixar") == "1")


@fyd_app.route("/badge/<fyd_codigo>")
@fyd_exige_login
def fyd_badge_certificado(fyd_codigo):
    fyd_db = fyd_obter_banco()
    fyd_cert = fyd_certificado_por_codigo(fyd_db, fyd_codigo)
    if not fyd_cert or fyd_cert["usuario_id"] != g.fyd_usuario["id"]:
        abort(404, "Badge não encontrado.")
    fyd_dados = fyd_dados_badge_certificado(fyd_db, fyd_cert)
    return fyd_renderizar_badge(
        fyd_dados,
        url_for("fyd_conquista", fyd_codigo=fyd_cert["codigo"], _external=True),
        url_for("fyd_conquista_imagem", fyd_codigo=fyd_cert["codigo"],
                fyd_formato="quadrado"),
        f"/badge/{fyd_cert['codigo']}/imagem")


@fyd_app.route("/badge/<fyd_codigo>/imagem/<fyd_formato>.png")
@fyd_exige_login
def fyd_badge_certificado_imagem(fyd_codigo, fyd_formato):
    fyd_db = fyd_obter_banco()
    fyd_cert = fyd_certificado_por_codigo(fyd_db, fyd_codigo)
    if not fyd_cert or fyd_cert["usuario_id"] != g.fyd_usuario["id"]:
        abort(404, "Badge não encontrado.")
    return fyd_resposta_badge(
        fyd_dados_badge_certificado(fyd_db, fyd_cert), fyd_formato,
        fyd_baixar=request.args.get("baixar") == "1")


@fyd_app.route("/conquista/<fyd_codigo>")
def fyd_conquista(fyd_codigo):
    """Página pública do badge/certificado, com prévia bonita nas redes."""
    fyd_db = fyd_obter_banco()
    fyd_cert = fyd_certificado_por_codigo(fyd_db, fyd_codigo)
    if not fyd_cert:
        abort(404, "Conquista não encontrada.")
    fyd_dados = fyd_dados_badge_certificado(fyd_db, fyd_cert)
    return fyd_renderizar_badge(
        fyd_dados,
        url_for("fyd_conquista", fyd_codigo=fyd_cert["codigo"], _external=True),
        url_for("fyd_conquista_imagem", fyd_codigo=fyd_cert["codigo"],
                fyd_formato="link", _external=True),
        f"/conquista/{fyd_cert['codigo']}/imagem", fyd_publico=True)


@fyd_app.route("/conquista/<fyd_codigo>/imagem/<fyd_formato>.png")
def fyd_conquista_imagem(fyd_codigo, fyd_formato):
    fyd_db = fyd_obter_banco()
    fyd_cert = fyd_certificado_por_codigo(fyd_db, fyd_codigo)
    if not fyd_cert:
        abort(404, "Conquista não encontrada.")
    return fyd_resposta_badge(
        fyd_dados_badge_certificado(fyd_db, fyd_cert), fyd_formato,
        fyd_baixar=request.args.get("baixar") == "1")


# ---------------------------------------------------------------- admin
fyd_campos_admin = {
    "dificuldades": ("fyd_dificuldades",
                     ["nome", "descricao", "ordem", "nota_minima", "ativo"]),
    "modulos": ("fyd_modulos",
                ["titulo", "descricao", "trilha", "dificuldade_id", "ordem",
                 "video_url", "video_titulo", "video_descricao",
                 "video_transcricao", "obrigatorio", "ativo"]),
    "exercicios": ("fyd_exercicios",
                   ["modulo_id", "dificuldade_id", "ordem", "titulo", "enunciado",
                    "objetivo", "situacao", "passo", "formato_exemplo",
                    "tipo_exercicio", "linguagem", "terminal_tipo", "codigo_trecho",
                    "video_url", "video_titulo", "video_descricao",
                    "video_transcricao", "resposta_esperada", "alternativas",
                    "saida_simulada", "dica", "explicacao", "xp", "obrigatorio", "ativo"]),
    "glossario": ("fyd_glossario", ["termo", "definicao", "ordem", "ativo"]),
    "modelos-certificado": ("fyd_modelos_certificado",
                   ["titulo", "texto", "cor", "dificuldade_id", "trilha",
                    "criterio_tipo", "criterio_percentual", "ordem", "ativo"]),
}


def fyd_ler_formulario_admin(fyd_campos):
    fyd_registro = {}
    for fyd_campo in fyd_campos:
        fyd_valor = request.form.get(fyd_campo, "").strip()
        if fyd_campo in ("ordem", "xp", "criterio_percentual"):
            fyd_registro[fyd_campo] = max(0, min(100000, int(fyd_valor or 0)))
        elif fyd_campo == "nota_minima":
            fyd_registro[fyd_campo] = max(0.0, min(10.0, float((fyd_valor or "7").replace(",", "."))))
        elif fyd_campo in ("ativo", "obrigatorio"):
            fyd_registro[fyd_campo] = 1 if fyd_valor == "1" else 0
        elif fyd_campo == "alternativas":
            fyd_lista = [fyd_l.strip() for fyd_l in fyd_valor.splitlines() if fyd_l.strip()]
            fyd_registro[fyd_campo] = json.dumps(fyd_lista, ensure_ascii=False)
        elif fyd_campo == "dificuldade_id" and not fyd_valor:
            fyd_registro[fyd_campo] = None
        elif fyd_campo == "video_url":
            if fyd_valor and not fyd_video_embed(fyd_valor):
                abort(400, "Vídeo inválido: use link https do YouTube, Vimeo ou arquivo .mp4/.webm.")
            fyd_registro[fyd_campo] = fyd_valor[:500]
        elif fyd_campo in ("video_transcricao", "codigo_trecho"):
            fyd_registro[fyd_campo] = fyd_valor[:8000]
        else:
            fyd_registro[fyd_campo] = fyd_valor[:2000]
    return fyd_registro


@fyd_app.route("/admin")
@fyd_exige_admin
def fyd_admin():
    fyd_db = fyd_obter_banco()
    try:
        fyd_modelos = fyd_db.fyd_listar("fyd_modelos_certificado")
    except Exception:
        fyd_modelos = []
    fyd_usuarios = sorted(fyd_db.fyd_listar("fyd_usuarios"),
                          key=lambda fyd_u: fyd_u.get("nome", ""))
    fyd_certs = sorted(fyd_db.fyd_listar("fyd_certificados"),
                       key=lambda fyd_c: str(fyd_c.get("emitido_em") or ""),
                       reverse=True)
    return render_template(
        "admin.html",
        fyd_dificuldades=fyd_db.fyd_listar("fyd_dificuldades"),
        fyd_modulos=fyd_db.fyd_listar("fyd_modulos"),
        fyd_exercicios=fyd_db.fyd_listar("fyd_exercicios"),
        fyd_modelos=fyd_modelos, fyd_usuarios=fyd_usuarios,
        fyd_glossario=fyd_db.fyd_listar("fyd_glossario"),
        fyd_certificados=fyd_certs,
        fyd_nomes={fyd_u["id"]: fyd_u["nome"] for fyd_u in fyd_usuarios},
        fyd_modelo_nomes={fyd_m["id"]: fyd_m["titulo"] for fyd_m in fyd_modelos})


@fyd_app.route("/admin/<fyd_tipo>/novo", methods=["GET", "POST"])
@fyd_app.route("/admin/<fyd_tipo>/<fyd_id>/editar", methods=["GET", "POST"])
@fyd_exige_admin
def fyd_admin_editar(fyd_tipo, fyd_id=None):
    if fyd_tipo not in fyd_campos_admin:
        abort(404)
    fyd_tabela, fyd_campos = fyd_campos_admin[fyd_tipo]
    fyd_db = fyd_obter_banco()
    fyd_registro = {}
    if fyd_id:
        fyd_linhas = fyd_db.fyd_listar(fyd_tabela, {"id": fyd_id})
        if not fyd_linhas:
            abort(404)
        fyd_registro = dict(fyd_linhas[0])
        if fyd_tipo == "exercicios":
            fyd_registro["alternativas"] = "\n".join(fyd_alternativas(fyd_registro))
    if request.method == "POST":
        fyd_dados = fyd_ler_formulario_admin(fyd_campos)
        if fyd_id:
            fyd_db.fyd_atualizar(fyd_tabela, fyd_id, fyd_dados)
            fyd_auditar_admin(fyd_db, "editar", fyd_tipo, fyd_id)
            flash("Registro atualizado.", "ok")
        else:
            fyd_dados["id"] = fyd_novo_id()
            fyd_db.fyd_inserir(fyd_tabela, fyd_dados)
            fyd_auditar_admin(fyd_db, "criar", fyd_tipo, fyd_dados["id"])
            flash("Registro criado.", "ok")
        return redirect(url_for("fyd_admin"))
    return render_template(
        "admin_form.html", fyd_tipo=fyd_tipo, fyd_campos=fyd_campos,
        fyd_registro=fyd_registro,
        fyd_dificuldades=fyd_db.fyd_listar("fyd_dificuldades"),
        fyd_modulos=fyd_db.fyd_listar("fyd_modulos"))


@fyd_app.route("/admin/<fyd_tipo>/<fyd_id>/alternar", methods=["POST"])
@fyd_exige_admin
def fyd_admin_alternar(fyd_tipo, fyd_id):
    if fyd_tipo not in fyd_campos_admin:
        abort(404)
    fyd_tabela, _ = fyd_campos_admin[fyd_tipo]
    fyd_db = fyd_obter_banco()
    fyd_linhas = fyd_db.fyd_listar(fyd_tabela, {"id": fyd_id})
    if not fyd_linhas:
        abort(404)
    fyd_novo = 0 if fyd_ativo(fyd_linhas[0]) else 1
    fyd_db.fyd_atualizar(fyd_tabela, fyd_id, {"ativo": fyd_novo})
    fyd_auditar_admin(fyd_db, "ativar" if fyd_novo else "desativar",
                      fyd_tipo, fyd_id)
    flash("Registro ativado." if fyd_novo else "Registro desativado.", "ok")
    return redirect(url_for("fyd_admin"))


@fyd_app.route("/admin/liberar-nivel", methods=["POST"])
@fyd_exige_admin
def fyd_admin_liberar_nivel():
    """Exceção de progressão, sempre registrada em auditoria."""
    fyd_db = fyd_obter_banco()
    fyd_usuario_id = request.form.get("usuario_id", "")
    fyd_dificuldade_id = request.form.get("dificuldade_id", "")
    fyd_motivo = request.form.get("motivo", "").strip()[:300]
    if not fyd_motivo:
        flash("Para liberar exceção, escreva o motivo. Fica registrado.", "erro")
        return redirect(url_for("fyd_admin"))
    if not fyd_db.fyd_listar("fyd_liberacoes_nivel",
                             {"usuario_id": fyd_usuario_id,
                              "dificuldade_id": fyd_dificuldade_id}):
        fyd_db.fyd_inserir("fyd_liberacoes_nivel", {
            "id": fyd_novo_id(), "usuario_id": fyd_usuario_id,
            "dificuldade_id": fyd_dificuldade_id, "motivo": fyd_motivo,
            "liberado_por": g.fyd_usuario.get("email", ""),
            "criado_em": fyd_agora()})
    fyd_auditar_admin(fyd_db, "liberar_nivel_excecao", "dificuldades",
                      fyd_dificuldade_id, fyd_motivo)
    flash("Nível liberado como exceção registrada.", "ok")
    return redirect(url_for("fyd_admin"))


@fyd_app.route("/admin/certificados/emitir", methods=["POST"])
@fyd_exige_admin
def fyd_admin_emitir_certificado():
    """Emissão manual registrada: nunca finge conclusão sem rastro."""
    fyd_db = fyd_obter_banco()
    fyd_usuario_id = request.form.get("usuario_id", "")
    fyd_modelo_id = request.form.get("modelo_id", "")
    fyd_motivo = request.form.get("motivo_manual", "").strip()[:300]
    fyd_reemitir = request.form.get("reemitir") == "1"
    fyd_usuarios = fyd_db.fyd_listar("fyd_usuarios", {"id": fyd_usuario_id})
    fyd_modelos = fyd_db.fyd_listar("fyd_modelos_certificado",
                                    {"id": fyd_modelo_id})
    if not fyd_usuarios or not fyd_modelos:
        flash("Escolha aluno e modelo de certificado válidos.", "erro")
        return redirect(url_for("fyd_admin"))
    if not fyd_motivo:
        flash("Emissão manual exige motivo registrado.", "erro")
        return redirect(url_for("fyd_admin"))
    fyd_modelo = fyd_modelos[0]
    fyd_ok, fyd_qtd, fyd_total = fyd_criterio_cumprido(
        fyd_db, fyd_usuario_id, fyd_modelo)
    fyd_existentes = [fyd_c for fyd_c in fyd_db.fyd_listar(
        "fyd_certificados", {"usuario_id": fyd_usuario_id})
        if fyd_c.get("modelo_id") == fyd_modelo_id]
    fyd_campos = {
        "dificuldade_id": fyd_modelo.get("dificuldade_id"),
        "modelo_id": fyd_modelo_id, "trilha": fyd_modelo.get("trilha") or "",
        "origem": "manual", "motivo_manual": fyd_motivo,
        "emitido_por": g.fyd_usuario.get("email", ""),
        "codigo": "FYD-" + secrets.token_hex(4).upper(),
        "emitido_em": fyd_agora()}
    if fyd_existentes and not fyd_reemitir:
        flash("Este aluno já tem certificado deste modelo. Marque reemitir "
              "para gerar novo código.", "aviso")
        return redirect(url_for("fyd_admin"))
    if fyd_existentes:
        fyd_db.fyd_atualizar("fyd_certificados", fyd_existentes[0]["id"], fyd_campos)
        flash(f"Certificado reemitido manualmente (critério: {fyd_qtd}/{fyd_total}; "
              f"cumprido: {'sim' if fyd_ok else 'não'}). Motivo registrado.", "ok")
    else:
        fyd_campos.update({"id": fyd_novo_id(), "usuario_id": fyd_usuario_id})
        fyd_db.fyd_inserir("fyd_certificados", fyd_campos)
        flash(f"Certificado emitido manualmente (critério: {fyd_qtd}/{fyd_total}; "
              f"cumprido: {'sim' if fyd_ok else 'não'}). Motivo registrado.", "ok")
    return redirect(url_for("fyd_admin"))



def fyd_admins_ativos(fyd_db):
    return [fyd_u for fyd_u in fyd_db.fyd_listar("fyd_usuarios")
            if fyd_u.get("papel") == "admin" and fyd_ativo(fyd_u)
            and (fyd_u.get("status") or "ativo") == "ativo"]


def fyd_resumo_usuario_admin(fyd_db, fyd_usuario):
    fyd_resumo = fyd_resumo_aluno(fyd_db, fyd_usuario["id"])
    fyd_certs = fyd_db.fyd_listar("fyd_certificados",
                                  {"usuario_id": fyd_usuario["id"]})
    return {"usuario": fyd_usuario, "resumo": fyd_resumo,
            "certificados": fyd_certs}


@fyd_app.route("/admin/usuarios")
@fyd_exige_admin
def fyd_admin_usuarios():
    fyd_db = fyd_obter_banco()
    fyd_busca = request.args.get("q", "").strip().lower()[:80]
    fyd_status = request.args.get("status", "").strip()[:20]
    fyd_lista = []
    for fyd_u in sorted(fyd_db.fyd_listar("fyd_usuarios"),
                        key=lambda fyd_x: fyd_x.get("nome", "")):
        if fyd_busca and fyd_busca not in (
                fyd_u.get("nome", "") + " " + fyd_u.get("email", "")).lower():
            continue
        if fyd_status and (fyd_u.get("status") or "ativo") != fyd_status:
            continue
        fyd_lista.append(fyd_resumo_usuario_admin(fyd_db, fyd_u))
    return render_template("admin_usuarios.html", fyd_lista=fyd_lista,
                           fyd_busca=request.args.get("q", ""),
                           fyd_status_sel=fyd_status)


@fyd_app.route("/admin/usuarios/<fyd_usuario_id>")
@fyd_exige_admin
def fyd_admin_usuario(fyd_usuario_id):
    fyd_db = fyd_obter_banco()
    fyd_linhas = fyd_db.fyd_listar("fyd_usuarios", {"id": fyd_usuario_id})
    if not fyd_linhas:
        abort(404, "Usuário não encontrado.")
    fyd_eventos = [fyd_e for fyd_e in fyd_db.fyd_listar("fyd_eventos_seguranca")
                   if fyd_e.get("usuario_id") == fyd_usuario_id]
    fyd_eventos.sort(key=lambda fyd_e: str(fyd_e.get("criado_em") or ""),
                     reverse=True)
    return render_template(
        "admin_usuario.html",
        fyd_item=fyd_resumo_usuario_admin(fyd_db, fyd_linhas[0]),
        fyd_eventos=fyd_eventos[:50],
        fyd_total_admins=len(fyd_admins_ativos(fyd_db)))


@fyd_app.route("/admin/usuarios/<fyd_usuario_id>/acao", methods=["POST"])
@fyd_exige_admin
def fyd_admin_usuario_acao(fyd_usuario_id):
    fyd_db = fyd_obter_banco()
    fyd_linhas = fyd_db.fyd_listar("fyd_usuarios", {"id": fyd_usuario_id})
    if not fyd_linhas:
        abort(404, "Usuário não encontrado.")
    fyd_u = fyd_linhas[0]
    fyd_acao = request.form.get("acao", "")
    fyd_motivo = request.form.get("motivo", "").strip()[:300]
    fyd_eh_ultimo_admin = (fyd_u.get("papel") == "admin"
                           and len(fyd_admins_ativos(fyd_db)) <= 1)
    if fyd_acao in ("rebaixar", "bloquear", "remover") and fyd_eh_ultimo_admin:
        flash("Não é possível: este é o último administrador ativo.", "erro")
        return redirect(url_for("fyd_admin_usuario",
                                fyd_usuario_id=fyd_usuario_id))
    if fyd_acao == "promover":
        fyd_db.fyd_atualizar("fyd_usuarios", fyd_usuario_id, {"papel": "admin"})
        fyd_auditar_admin(fyd_db, "promover_admin", "usuario", fyd_usuario_id,
                          fyd_motivo, fyd_u.get("email", ""))
        flash("Usuário promovido a administrador.", "ok")
    elif fyd_acao == "rebaixar":
        fyd_db.fyd_atualizar("fyd_usuarios", fyd_usuario_id, {"papel": "aluno"})
        fyd_auditar_admin(fyd_db, "rebaixar_admin", "usuario", fyd_usuario_id,
                          fyd_motivo, fyd_u.get("email", ""))
        flash("Usuário voltou a ser aluno.", "ok")
    elif fyd_acao == "bloquear":
        if not fyd_motivo:
            flash("Bloqueio exige motivo registrado.", "erro")
            return redirect(url_for("fyd_admin_usuario",
                                    fyd_usuario_id=fyd_usuario_id))
        fyd_db.fyd_atualizar("fyd_usuarios", fyd_usuario_id, {
            "status": "bloqueado", "bloqueado_em": fyd_agora(),
            "motivo_bloqueio": fyd_motivo,
            "sessao_versao": int(fyd_u.get("sessao_versao") or 1) + 1})
        fyd_auditar_admin(fyd_db, "bloquear_usuario", "usuario",
                          fyd_usuario_id, fyd_motivo, fyd_u.get("email", ""))
        fyd_registrar_evento(fyd_db, "conta_bloqueada", fyd_u,
                             fyd_detalhe=fyd_motivo)
        flash("Conta bloqueada e sessões encerradas.", "ok")
    elif fyd_acao == "desbloquear":
        fyd_db.fyd_atualizar("fyd_usuarios", fyd_usuario_id, {
            "status": "ativo", "ativo": 1, "bloqueado_em": "",
            "motivo_bloqueio": ""})
        fyd_auditar_admin(fyd_db, "desbloquear_usuario", "usuario",
                          fyd_usuario_id, fyd_motivo, fyd_u.get("email", ""))
        flash("Conta desbloqueada.", "ok")
    elif fyd_acao == "remover":
        if request.form.get("confirmacao", "").strip() != "REMOVER":
            flash("Para remover, digite REMOVER na confirmação.", "erro")
            return redirect(url_for("fyd_admin_usuario",
                                    fyd_usuario_id=fyd_usuario_id))
        if not fyd_motivo:
            flash("Remoção exige motivo registrado.", "erro")
            return redirect(url_for("fyd_admin_usuario",
                                    fyd_usuario_id=fyd_usuario_id))
        # Progresso/tentativas saem; auditoria fica; certificado é revogado e
        # anonimizado junto com a conta (regra documentada no README).
        for fyd_tabela in ("fyd_progresso", "fyd_tentativas"):
            for fyd_l in fyd_db.fyd_listar(fyd_tabela,
                                           {"usuario_id": fyd_usuario_id}):
                fyd_db.fyd_apagar(fyd_tabela, fyd_l["id"])
        for fyd_c in fyd_db.fyd_listar("fyd_certificados",
                                       {"usuario_id": fyd_usuario_id}):
            fyd_db.fyd_atualizar("fyd_certificados", fyd_c["id"], {
                "revogado_em": fyd_agora(),
                "motivo_revogacao": "conta removida: " + fyd_motivo})
        fyd_db.fyd_atualizar("fyd_usuarios", fyd_usuario_id, {
            "nome": "Usuário removido",
            "email": f"removido-{fyd_usuario_id[:8]}@removido.local",
            "senha_hash": "removido", "papel": "aluno", "ativo": 0,
            "status": "removido", "removido_em": fyd_agora(),
            "sessao_versao": int(fyd_u.get("sessao_versao") or 1) + 1})
        fyd_auditar_admin(fyd_db, "remover_usuario", "usuario",
                          fyd_usuario_id, fyd_motivo,
                          "conta anonimizada; certificados revogados")
        fyd_registrar_evento(fyd_db, "conta_removida", fyd_u,
                             fyd_detalhe=fyd_motivo)
        flash("Usuário removido/anonimizado. Auditoria preservada e "
              "certificados revogados.", "ok")
        return redirect(url_for("fyd_admin_usuarios"))
    else:
        abort(400, "Ação desconhecida.")
    return redirect(url_for("fyd_admin_usuario",
                            fyd_usuario_id=fyd_usuario_id))


@fyd_app.route("/admin/seguranca")
@fyd_exige_admin
def fyd_admin_seguranca():
    fyd_db = fyd_obter_banco()
    fyd_tipo = request.args.get("tipo", "").strip()[:60]
    fyd_busca = request.args.get("q", "").strip().lower()[:80]
    fyd_dias = max(1, min(365, int(request.args.get("dias") or 30)))
    from datetime import datetime, timedelta, timezone
    fyd_limite = (datetime.now(timezone.utc) - timedelta(days=fyd_dias)).isoformat()
    fyd_eventos = []
    for fyd_e in fyd_db.fyd_listar("fyd_eventos_seguranca"):
        if str(fyd_e.get("criado_em") or "") < fyd_limite:
            continue
        if fyd_tipo and fyd_e.get("tipo") != fyd_tipo:
            continue
        if fyd_busca and fyd_busca not in " ".join(
                str(fyd_e.get(fyd_c) or "") for fyd_c in
                ("tipo", "email", "ip", "detalhe")).lower():
            continue
        fyd_eventos.append(fyd_e)
    fyd_eventos.sort(key=lambda fyd_e: str(fyd_e.get("criado_em") or ""),
                     reverse=True)
    fyd_tipos = sorted({fyd_e.get("tipo", "") for fyd_e in
                        fyd_db.fyd_listar("fyd_eventos_seguranca")})
    fyd_falhas = {}
    for fyd_e in fyd_eventos:
        if fyd_e.get("tipo") == "login_falho":
            fyd_chave = fyd_e.get("email") or fyd_e.get("ip") or "?"
            fyd_falhas[fyd_chave] = fyd_falhas.get(fyd_chave, 0) + 1
    fyd_alertas = [f"{fyd_k}: {fyd_v} falhas de login no período"
                   for fyd_k, fyd_v in sorted(fyd_falhas.items(),
                                              key=lambda fyd_x: -fyd_x[1])
                   if fyd_v >= 5]
    fyd_auditoria = sorted(fyd_db.fyd_listar("fyd_auditoria_admin"),
                           key=lambda fyd_a: str(fyd_a.get("criado_em") or ""),
                           reverse=True)[:100]
    return render_template(
        "admin_seguranca.html", fyd_eventos=fyd_eventos[:300],
        fyd_tipos=fyd_tipos, fyd_tipo_sel=fyd_tipo,
        fyd_busca=request.args.get("q", ""), fyd_dias=fyd_dias,
        fyd_alertas=fyd_alertas, fyd_auditoria=fyd_auditoria)


@fyd_app.route("/admin/seguranca/exportar")
@fyd_exige_admin
def fyd_admin_seguranca_exportar():
    fyd_db = fyd_obter_banco()
    fyd_eventos = sorted(fyd_db.fyd_listar("fyd_eventos_seguranca"),
                         key=lambda fyd_e: str(fyd_e.get("criado_em") or ""))
    fyd_auditoria = sorted(fyd_db.fyd_listar("fyd_auditoria_admin"),
                           key=lambda fyd_a: str(fyd_a.get("criado_em") or ""))
    fyd_auditar_admin(fyd_db, "exportar_seguranca", "eventos", "",
                      fyd_detalhe=f"{len(fyd_eventos)} eventos")
    if request.args.get("formato") == "csv":
        import csv as fyd_csv
        fyd_saida = io.StringIO()
        fyd_escritor = fyd_csv.writer(fyd_saida)
        fyd_escritor.writerow(["criado_em", "tipo", "email", "ip",
                               "user_agent", "detalhe"])
        for fyd_e in fyd_eventos:
            fyd_escritor.writerow([fyd_e.get(fyd_c, "") for fyd_c in
                                   ("criado_em", "tipo", "email", "ip",
                                    "user_agent", "detalhe")])
        fyd_resp = fyd_app.response_class(fyd_saida.getvalue(),
                                          mimetype="text/csv")
        fyd_resp.headers["Content-Disposition"] = \
            "attachment; filename=fydelislab-eventos-seguranca.csv"
        return fyd_resp
    fyd_resp = fyd_app.response_class(
        json.dumps({"eventos": fyd_eventos, "auditoria": fyd_auditoria},
                   ensure_ascii=False, indent=2),
        mimetype="application/json")
    fyd_resp.headers["Content-Disposition"] = \
        "attachment; filename=fydelislab-seguranca.json"
    return fyd_resp


@fyd_app.route("/admin/exportar")
@fyd_exige_admin
def fyd_admin_exportar():
    fyd_db = fyd_obter_banco()
    fyd_pacote = {
        "dificuldades": fyd_db.fyd_listar("fyd_dificuldades"),
        "modulos": fyd_db.fyd_listar("fyd_modulos"),
        "exercicios": fyd_db.fyd_listar("fyd_exercicios"),
        "modelos-certificado": fyd_db.fyd_listar("fyd_modelos_certificado"),
        "glossario": fyd_db.fyd_listar("fyd_glossario"),
    }
    fyd_resposta = fyd_app.response_class(
        json.dumps(fyd_pacote, ensure_ascii=False, indent=2),
        mimetype="application/json")
    fyd_resposta.headers["Content-Disposition"] = \
        "attachment; filename=fydelislab-exercicios.json"
    return fyd_resposta


@fyd_app.route("/admin/importar", methods=["POST"])
@fyd_exige_admin
def fyd_admin_importar():
    fyd_arquivo = request.files.get("arquivo")
    if not fyd_arquivo:
        flash("Escolha o arquivo JSON para importar.", "erro")
        return redirect(url_for("fyd_admin"))
    try:
        fyd_pacote = json.loads(fyd_arquivo.read().decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        flash("Arquivo inválido: não é um JSON legível.", "erro")
        return redirect(url_for("fyd_admin"))
    fyd_db = fyd_obter_banco()
    fyd_total = 0
    for fyd_tipo, (fyd_tabela, fyd_campos) in fyd_campos_admin.items():
        fyd_existentes = {fyd_r["id"] for fyd_r in fyd_db.fyd_listar(fyd_tabela)}
        for fyd_item in fyd_pacote.get(fyd_tipo, [])[:500]:
            if not isinstance(fyd_item, dict):
                continue
            fyd_registro = {fyd_c: fyd_item.get(fyd_c) for fyd_c in fyd_campos}
            if isinstance(fyd_registro.get("alternativas"), list):
                fyd_registro["alternativas"] = json.dumps(
                    fyd_registro["alternativas"], ensure_ascii=False)
            fyd_registro["id"] = fyd_item.get("id") or fyd_novo_id()
            if fyd_registro["id"] in fyd_existentes:
                fyd_db.fyd_atualizar(fyd_tabela, fyd_registro["id"],
                                     {fyd_c: fyd_registro[fyd_c] for fyd_c in fyd_campos})
            else:
                fyd_db.fyd_inserir(fyd_tabela, fyd_registro)
            fyd_total += 1
    fyd_auditar_admin(fyd_db, "importar", "json", "",
                      fyd_detalhe=f"{fyd_total} registros")
    flash(f"Importação concluída: {fyd_total} registro(s).", "ok")
    return redirect(url_for("fyd_admin"))


@fyd_app.errorhandler(FydErroBanco)
def fyd_erro_banco(fyd_erro):
    return render_template("erro.html", fyd_mensagem=str(fyd_erro)), 503


@fyd_app.errorhandler(404)
def fyd_nao_encontrado(fyd_erro):
    return render_template("erro.html",
                           fyd_mensagem="Página não encontrada."), 404


if __name__ == "__main__":
    fyd_porta = int(os.environ.get("PORT", "8080"))
    fyd_app.run(host="0.0.0.0", port=fyd_porta)
