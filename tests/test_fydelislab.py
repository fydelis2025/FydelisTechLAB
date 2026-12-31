# -*- coding: utf-8 -*-
"""Testes do FydelisLab Web (modo local SQLite)."""
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["FYD_DB_LOCAL"] = os.path.join(tempfile.mkdtemp(), "teste.db")
os.environ.pop("SUPABASE_URL", None)
os.environ.pop("SUPABASE_SERVICE_ROLE_KEY", None)

import app as fyd_modulo  # noqa: E402

fyd_app = fyd_modulo.fyd_app
fyd_app.config["TESTING"] = True


def fyd_cliente():
    return fyd_app.test_client()


def fyd_csrf(fyd_cli, fyd_rota="/login"):
    fyd_html = fyd_cli.get(fyd_rota).get_data(as_text=True)
    return re.search(r'name="fyd_csrf" value="([^"]+)"', fyd_html).group(1)


def fyd_entrar(fyd_cli, fyd_email, fyd_senha):
    return fyd_cli.post("/login", data={
        "fyd_csrf": fyd_csrf(fyd_cli), "email": fyd_email, "senha": fyd_senha})


def test_landing_profissional_e_posicionamento():
    fyd_html = fyd_cliente().get("/").get_data(as_text=True)
    assert "FydelisLab" in fyd_html
    assert "lamer" in fyd_html  # acolhimento ao iniciante, sem deboche
    assert "não é ensino para hackear" in fyd_html
    assert "fins de estudo" in fyd_html
    assert "Básico" in fyd_html and "Avançado" in fyd_html
    assert "certificado" in fyd_html.lower()
    assert "Ouvir esta apresentação" in fyd_html
    assert "não prometemos emprego" in fyd_html
    assert "audio-pausar" in fyd_html and "fonte-maior" in fyd_html
    for fyd_trilha in ("Linux", "Windows", "Redes", "AD DS", "Office",
                       "Macros", "MikroTik", "Fortinet", "PowerShell",
                       "Por onde começar", "glossário"):
        assert fyd_trilha in fyd_html


def test_cadastro_exige_termo_e_login_funciona():
    fyd_cli = fyd_cliente()
    fyd_sem_termo = fyd_cli.post("/cadastro", data={
        "fyd_csrf": fyd_csrf(fyd_cli, "/cadastro"), "nome": "Maria Teste",
        "email": "maria@teste.local", "senha": "SenhaForte1"})
    assert "aceite o termo" in fyd_sem_termo.get_data(as_text=True)
    fyd_resp = fyd_cli.post("/cadastro", data={
        "fyd_csrf": fyd_csrf(fyd_cli, "/cadastro"), "nome": "Maria Teste",
        "email": "maria@teste.local", "senha": "SenhaForte1", "aceite": "1"})
    assert fyd_resp.status_code == 302
    fyd_painel = fyd_cli.get("/painel").get_data(as_text=True)
    assert "Maria Teste" in fyd_painel and "Linux e permissões" in fyd_painel


def test_aluno_nao_acessa_admin_e_admin_acessa():
    fyd_cli = fyd_cliente()
    fyd_entrar(fyd_cli, "aluno@fydelislab.local", "Aluno123!")
    assert fyd_cli.get("/admin").status_code == 403
    fyd_cli2 = fyd_cliente()
    fyd_entrar(fyd_cli2, "admin@fydelislab.local", "Admin123!")
    fyd_html = fyd_cli2.get("/admin").get_data(as_text=True)
    assert "Novo exercício" in fyd_html


def test_exercicio_nao_vaza_resposta_e_conferere():
    fyd_cli = fyd_cliente()
    fyd_entrar(fyd_cli, "aluno@fydelislab.local", "Aluno123!")
    fyd_id = "0df8dc44-3e47-51f3-9ea0-e75fd605a288"  # permissões
    fyd_html = fyd_cli.get(f"/exercicio/{fyd_id}").get_data(as_text=True)
    assert "chmod 640" not in fyd_html
    assert "Não é ensino para hackear" in fyd_html
    assert "Ouvir objetivo e passo" in fyd_html
    assert "O que você vai fazer" in fyd_html and "Digite o comando aqui" in fyd_html
    fyd_errada = fyd_cli.post(f"/exercicio/{fyd_id}", data={
        "fyd_csrf": fyd_csrf(fyd_cli, f"/exercicio/{fyd_id}"),
        "resposta": "chmod 777 segredos.txt"})
    assert "ainda não é essa" in fyd_errada.get_data(as_text=True)
    fyd_certa = fyd_cli.post(f"/exercicio/{fyd_id}", data={
        "fyd_csrf": fyd_csrf(fyd_cli, f"/exercicio/{fyd_id}"),
        "resposta": "chmod 640 segredos.txt"})
    fyd_texto = fyd_certa.get_data(as_text=True)
    assert "Parabéns! Você conseguiu!" in fyd_texto and "menor privilégio" in fyd_texto
    assert "XP contabilizados" in fyd_texto and "Próximo exercício" in fyd_texto


def test_progresso_xp_certificado_e_verificacao():
    fyd_cli = fyd_cliente()
    fyd_cli.post("/cadastro", data={
        "fyd_csrf": fyd_csrf(fyd_cli, "/cadastro"), "nome": "João Certificado",
        "email": "joao@teste.local", "senha": "SenhaForte1", "aceite": "1"})
    import seed as fyd_seed
    fyd_basicos = [e for e in fyd_seed.fyd_exercicios_seed
                   if e["dificuldade_id"] == fyd_seed.FYD_BASICO]
    for fyd_ex in fyd_basicos:
        fyd_cli.post(f"/exercicio/{fyd_ex['id']}", data={
            "fyd_csrf": fyd_csrf(fyd_cli, f"/exercicio/{fyd_ex['id']}"),
            "resposta": fyd_ex["resposta_esperada"]})
    fyd_painel = fyd_cli.get("/painel").get_data(as_text=True)
    assert str(150 * len(fyd_basicos)) in fyd_painel  # XP do nível básico
    assert "Nota de desempenho" in fyd_painel
    fyd_certs = fyd_cli.get("/certificados").get_data(as_text=True)
    fyd_codigo = re.search(r"FYD-[0-9A-F]{8}", fyd_certs).group(0)
    fyd_cert = fyd_cli.get(f"/certificado/{fyd_codigo}").get_data(as_text=True)
    assert "João Certificado" in fyd_cert and "BÁSICO" in fyd_cert
    assert "fins de estudo" in fyd_cert
    fyd_publico = fyd_cliente().get(
        f"/verificar?codigo={fyd_codigo}").get_data(as_text=True)
    assert "Certificado válido" in fyd_publico
    assert "joao@teste.local" not in fyd_publico  # sem expor e-mail


def test_admin_crud_modulo_dificuldade_exercicio():
    fyd_cli = fyd_cliente()
    fyd_entrar(fyd_cli, "admin@fydelislab.local", "Admin123!")
    fyd_resp = fyd_cli.post("/admin/dificuldades/novo", data={
        "fyd_csrf": fyd_csrf(fyd_cli, "/admin/dificuldades/novo"),
        "nome": "Especialista", "descricao": "Nível novo", "ordem": "4",
        "ativo": "1"})
    assert fyd_resp.status_code == 302
    fyd_db = fyd_modulo.fyd_obter_banco()
    fyd_nova = [d for d in fyd_db.fyd_listar("fyd_dificuldades")
                if d["nome"] == "Especialista"][0]
    fyd_cli.post("/admin/modulos/novo", data={
        "fyd_csrf": fyd_csrf(fyd_cli, "/admin/modulos/novo"),
        "titulo": "Módulo novo", "descricao": "Teste",
        "dificuldade_id": fyd_nova["id"], "ordem": "1", "ativo": "1"})
    fyd_mod = [m for m in fyd_db.fyd_listar("fyd_modulos")
               if m["titulo"] == "Módulo novo"][0]
    fyd_cli.post("/admin/exercicios/novo", data={
        "fyd_csrf": fyd_csrf(fyd_cli, "/admin/exercicios/novo"),
        "modulo_id": fyd_mod["id"], "dificuldade_id": fyd_nova["id"],
        "ordem": "1", "titulo": "Exercício novo", "enunciado": "Some 1+1.",
        "resposta_esperada": "2", "alternativas": "dois", "dica": "Conte.",
        "explicacao": "Um mais um são dois.", "xp": "10", "ativo": "1",
        "terminal_tipo": "powershell", "saida_simulada": "2"})
    fyd_ex = [e for e in fyd_db.fyd_listar("fyd_exercicios")
              if e["titulo"] == "Exercício novo"][0]
    # desativar e conferir que some para o aluno
    fyd_cli.post(f"/admin/exercicios/{fyd_ex['id']}/alternar",
                 data={"fyd_csrf": fyd_csrf(fyd_cli, "/admin")})
    fyd_aluno = fyd_cliente()
    fyd_entrar(fyd_aluno, "aluno@fydelislab.local", "Aluno123!")
    assert fyd_aluno.get(f"/exercicio/{fyd_ex['id']}").status_code == 404
    # exportação JSON só para admin
    assert fyd_aluno.get("/admin/exportar").status_code == 403
    assert fyd_cli.get("/admin/exportar").status_code == 200


def test_sql_supabase_rls_e_sem_politica_publica():
    fyd_sql = open(os.path.join(os.path.dirname(__file__), "..",
                                "supabase", "schema.sql"),
                   encoding="utf-8").read().lower()
    assert fyd_sql.count("enable row level security") == 12
    assert "create policy" not in fyd_sql
    assert "on conflict (id) do nothing" in fyd_sql


def test_saude_e_cabecalhos():
    fyd_resp = fyd_cliente().get("/saude")
    assert fyd_resp.get_json()["status"] == "ok"
    assert fyd_resp.headers["X-Content-Type-Options"] == "nosniff"


def fyd_cadastrar(fyd_cli, fyd_nome, fyd_email):
    return fyd_cli.post("/cadastro", data={
        "fyd_csrf": fyd_csrf(fyd_cli, "/cadastro"), "nome": fyd_nome,
        "email": fyd_email, "senha": "SenhaForte1", "aceite": "1"})


def fyd_responder(fyd_cli, fyd_id, fyd_resposta):
    return fyd_cli.post(f"/exercicio/{fyd_id}", data={
        "fyd_csrf": fyd_csrf(fyd_cli, f"/exercicio/{fyd_id}"),
        "resposta": fyd_resposta})


def test_logado_nao_cai_em_cadastro_nem_login():
    fyd_cli = fyd_cliente()
    fyd_cadastrar(fyd_cli, "Ana Logada", "ana@teste.local")
    for fyd_rota in ("/cadastro", "/login", "/"):
        fyd_resp = fyd_cli.get(fyd_rota)
        assert fyd_resp.status_code == 302
        assert "/painel" in fyd_resp.headers["Location"]
    fyd_painel = fyd_cli.get("/painel").get_data(as_text=True)
    assert "Criar conta" not in fyd_painel and ">Entrar<" not in fyd_painel
    assert "Badge" in fyd_painel and "Glossário" in fyd_painel
    assert "Continuar de onde parei" in fyd_painel
    assert "Nota de desempenho" in fyd_painel and "0,0" in fyd_painel


def test_login_retoma_e_nota_calculada():
    # nota de desempenho: só o que foi tentado, separada do progresso geral
    assert fyd_modulo.fyd_calcular_nota(0, 0, 0, 0) == 0.0
    assert fyd_modulo.fyd_calcular_nota(67, 67, 67, 67) == 10.0
    assert fyd_modulo.fyd_calcular_nota(4, 5, 5, 4) == 8.0  # captura: 4 feitos, 1 erro
    assert fyd_modulo.fyd_calcular_nota(2, 2, 3, 2) == 6.7
    import seed as fyd_seed
    fyd_cli = fyd_cliente()
    fyd_cadastrar(fyd_cli, "Beto Nota", "beto@teste.local")
    fyd_ordenados = sorted(
        [e for e in fyd_seed.fyd_exercicios_seed
         if e["dificuldade_id"] == fyd_seed.FYD_BASICO],
        key=lambda e: e["ordem"])
    # primeiro exercício do módulo Linux é pwd (ordem 1); erra, acerta, acerta o ls
    fyd_pwd = [e for e in fyd_seed.fyd_exercicios_seed
               if e["resposta_esperada"] == "pwd"][0]
    fyd_ls = [e for e in fyd_seed.fyd_exercicios_seed
              if e["id"] == "28f73bec-55f2-5054-bae5-c1e5afb6f69a"][0]
    fyd_responder(fyd_cli, fyd_pwd["id"], "comando-errado")
    fyd_painel = fyd_cli.get("/painel").get_data(as_text=True)
    assert "Próximo passo" in fyd_painel
    fyd_responder(fyd_cli, fyd_pwd["id"], "pwd")
    fyd_responder(fyd_cli, fyd_ls["id"], "ls -la")
    fyd_painel = fyd_cli.get("/painel").get_data(as_text=True)
    assert "Nota de desempenho" in fyd_painel and "6,7" in fyd_painel
    assert "Progresso:" in fyd_painel
    assert "Continuar de onde parei" in fyd_painel
    assert "Leitura segura de arquivo" in fyd_painel  # próximo: cat
    assert "Revisão opcional" in fyd_painel
    assert "Nota de desempenho é simples" in fyd_painel
    assert "Ouvir nota, progresso" in fyd_painel


def test_terminais_simulados_por_trilha():
    import seed as fyd_seed
    fyd_cli = fyd_cliente()
    fyd_entrar(fyd_cli, "admin@fydelislab.local", "Admin123!")  # admin vê todos os terminais
    fyd_por_tipo = {}
    for fyd_ex in fyd_seed.fyd_exercicios_seed:
        fyd_por_tipo.setdefault(fyd_ex["terminal_tipo"], fyd_ex)
    fyd_esperado = {"fydelterm": "operador@fydelterm",
                    "powershell": "PS C:",
                    "mikrotik": "[operador@MikroTik]",
                    "fortinet": "FortiGate-Lab"}
    for fyd_tipo, fyd_prompt in fyd_esperado.items():
        fyd_html = fyd_cli.get(
            f"/exercicio/{fyd_por_tipo[fyd_tipo]['id']}").get_data(as_text=True)
        assert fyd_prompt in fyd_html
        assert "simulado" in fyd_html and "Ouvir terminal" in fyd_html
        assert fyd_por_tipo[fyd_tipo]["resposta_esperada"] not in fyd_html
    # help não conta como tentativa e mostra a dica
    fyd_ex = fyd_por_tipo["powershell"]
    fyd_db = fyd_modulo.fyd_obter_banco()
    fyd_antes = len(fyd_db.fyd_listar("fyd_tentativas"))
    fyd_resp = fyd_responder(fyd_cli, fyd_ex["id"], "help")
    assert "Dica:" in fyd_resp.get_data(as_text=True)
    assert len(fyd_db.fyd_listar("fyd_tentativas")) == fyd_antes
    # acerto mostra saída simulada
    fyd_resp = fyd_responder(fyd_cli, fyd_ex["id"], fyd_ex["resposta_esperada"])
    assert fyd_ex["saida_simulada"].splitlines()[0][:20] in \
        fyd_resp.get_data(as_text=True)
    # nenhum shell real no backend
    fyd_codigo = open(os.path.join(os.path.dirname(__file__), "..", "app.py"),
                      encoding="utf-8").read()
    assert "subprocess" not in fyd_codigo and "os.system" not in fyd_codigo


def test_curriculo_completo_trilhas():
    import seed as fyd_seed
    fyd_trilhas = {m["trilha"] for m in fyd_seed.fyd_modulos_seed}
    for fyd_t in ("Linux", "Windows", "Redes", "AD DS", "Office e Macros",
                  "MikroTik", "Fortinet", "Fundamentos"):
        assert fyd_t in fyd_trilhas
    fyd_titulos = " ".join(e["titulo"] for e in fyd_seed.fyd_exercicios_seed) + " " + " ".join(m["titulo"] for m in fyd_seed.fyd_modulos_seed)
    for fyd_tema in ("gateway", "DNS", "PowerShell", "domínio", "macro",
                     "MikroTik", "FortiGate", "intruso", "permissão"):
        assert fyd_tema.lower() in fyd_titulos.lower()
    # MikroTik/Fortinet só no avançado
    for fyd_ex in fyd_seed.fyd_exercicios_seed:
        if fyd_ex["terminal_tipo"] in ("mikrotik", "fortinet"):
            assert fyd_ex["dificuldade_id"] == fyd_seed.FYD_AVANC
    # glossário pesquisável e acessível
    fyd_html = fyd_cliente().get("/glossario").get_data(as_text=True)
    assert "busca-glossario" in fyd_html and "Firewall" in fyd_html
    assert "Ouvir glossário" in fyd_html


def test_badge_formatos_legenda_links_e_og():
    import io as fyd_io
    from PIL import Image as FydImage
    import seed as fyd_seed
    fyd_cli = fyd_cliente()
    fyd_cadastrar(fyd_cli, "Duda Badge", "duda@teste.local")
    # badge de progresso antes do certificado
    fyd_pwd = [e for e in fyd_seed.fyd_exercicios_seed
               if e["resposta_esperada"] == "pwd"][0]
    fyd_responder(fyd_cli, fyd_pwd["id"], "pwd")
    fyd_html = fyd_cli.get("/badge", follow_redirects=True).get_data(as_text=True)
    assert "badge de progresso" in fyd_html and "não é" in fyd_html
    assert "Instagram" in fyd_html and "#FydelisLab" in fyd_html
    # completa o básico e ganha certificado + badge de conquista
    for fyd_ex in [e for e in fyd_seed.fyd_exercicios_seed
                   if e["dificuldade_id"] == fyd_seed.FYD_BASICO]:
        fyd_responder(fyd_cli, fyd_ex["id"], fyd_ex["resposta_esperada"])
    fyd_certs = fyd_cli.get("/certificados").get_data(as_text=True)
    fyd_codigo = re.search(r"FYD-[0-9A-F]{8}", fyd_certs).group(0)
    fyd_html = fyd_cli.get(f"/badge/{fyd_codigo}").get_data(as_text=True)
    assert "1080×1080" in fyd_html and "1080×1920" in fyd_html
    assert "1200×630" in fyd_html and "Copiar legenda" in fyd_html
    for fyd_rede in ("facebook.com/sharer", "wa.me", "twitter.com/intent",
                     "linkedin.com/sharing"):
        assert fyd_rede in fyd_html
    assert f"/conquista/{fyd_codigo}" in fyd_html
    for fyd_formato, fyd_tamanho in (("quadrado", (1080, 1080)),
                                     ("story", (1080, 1920)),
                                     ("link", (1200, 630))):
        fyd_resp = fyd_cli.get(
            f"/badge/{fyd_codigo}/imagem/{fyd_formato}.png?baixar=1")
        assert fyd_resp.status_code == 200
        assert "attachment" in fyd_resp.headers.get("Content-Disposition", "")
        fyd_img = FydImage.open(fyd_io.BytesIO(fyd_resp.data))
        assert fyd_img.size == fyd_tamanho
    # página pública com OG e sem e-mail
    fyd_publico = fyd_cliente().get(f"/conquista/{fyd_codigo}").get_data(as_text=True)
    assert 'property="og:image"' in fyd_publico
    assert 'name="twitter:card"' in fyd_publico
    assert "Duda Badge" in fyd_publico and "duda@teste.local" not in fyd_publico
    assert fyd_codigo in fyd_publico


def test_migracao_banco_antigo_9_exercicios_preserva_progresso():
    import sqlite3
    import db as fyd_dbmod
    import seed as fyd_seed
    fyd_caminho = os.path.join(tempfile.mkdtemp(), "antigo.db")
    fyd_conn = sqlite3.connect(fyd_caminho)
    fyd_conn.executescript("""
    CREATE TABLE fyd_usuarios (id TEXT PRIMARY KEY, nome TEXT, email TEXT UNIQUE,
      senha_hash TEXT, papel TEXT DEFAULT 'aluno', ativo INTEGER DEFAULT 1, criado_em TEXT);
    CREATE TABLE fyd_dificuldades (id TEXT PRIMARY KEY, nome TEXT, descricao TEXT DEFAULT '',
      ordem INTEGER DEFAULT 1, ativo INTEGER DEFAULT 1);
    CREATE TABLE fyd_modulos (id TEXT PRIMARY KEY, titulo TEXT, descricao TEXT DEFAULT '',
      dificuldade_id TEXT, ordem INTEGER DEFAULT 1, ativo INTEGER DEFAULT 1);
    CREATE TABLE fyd_exercicios (id TEXT PRIMARY KEY, modulo_id TEXT, dificuldade_id TEXT,
      ordem INTEGER DEFAULT 1, titulo TEXT, enunciado TEXT, resposta_esperada TEXT,
      alternativas TEXT DEFAULT '[]', dica TEXT DEFAULT '', explicacao TEXT DEFAULT '',
      xp INTEGER DEFAULT 150, ativo INTEGER DEFAULT 1);
    CREATE TABLE fyd_progresso (id TEXT PRIMARY KEY, usuario_id TEXT, exercicio_id TEXT,
      xp_ganho INTEGER DEFAULT 0, concluido_em TEXT, UNIQUE(usuario_id, exercicio_id));
    CREATE TABLE fyd_tentativas (id TEXT PRIMARY KEY, usuario_id TEXT, exercicio_id TEXT,
      acertou INTEGER DEFAULT 0, criado_em TEXT);
    CREATE TABLE fyd_certificados (id TEXT PRIMARY KEY, usuario_id TEXT, dificuldade_id TEXT,
      codigo TEXT UNIQUE, emitido_em TEXT, UNIQUE(usuario_id, dificuldade_id));
    """)
    fyd_legado = {
        "0df8dc44-3e47-51f3-9ea0-e75fd605a288": "Título editado pelo professor",
        "28f73bec-55f2-5054-bae5-c1e5afb6f69a": "Navegação em diretórios",
        "9e5bf915-6416-506a-b247-395855ce3bf1": "Leitura de arquivo",
        "d37e3754-59fb-554d-a814-efbe881f77de": "Conhecer a própria rede",
        "7921e673-4113-5b7d-8edf-bab72590534e": "Descobrindo portas do seu servidor",
        "2ac873aa-1c42-51bd-a76c-2311e1f94226": "Defesa contra força bruta no SSH",
        "71649eab-ce90-55cf-949f-dd86be85715d": "Reconhecer injeção SQL e defender",
        "a273af63-06fb-5b49-ad37-55fe82d0e962": "Privilégio com responsabilidade",
        "20a56c45-a419-5ac8-805c-157a7ef266ed": "Resposta a incidente: conter o serviço",
    }
    for fyd_d in fyd_seed.fyd_dificuldades_seed:
        fyd_conn.execute("INSERT INTO fyd_dificuldades VALUES (?,?,?,?,1)",
                         (fyd_d["id"], fyd_d["nome"], "descricao antiga", fyd_d["ordem"]))
    for fyd_m in fyd_seed.fyd_modulos_seed[:1]:
        fyd_conn.execute("INSERT INTO fyd_modulos VALUES (?,?,?,?,?,1)",
                         (fyd_m["id"], "Linux e permissões",
                          "Arquivos, diretórios e o princípio do menor privilégio.",
                          fyd_m["dificuldade_id"], 1))
    for fyd_id, fyd_titulo in fyd_legado.items():
        fyd_ex = next(e for e in fyd_seed.fyd_exercicios_seed if e["id"] == fyd_id)
        fyd_conn.execute(
            "INSERT INTO fyd_exercicios VALUES (?,?,?,?,?,?,?,?,?,?,150,1)",
            (fyd_id, fyd_ex["modulo_id"], fyd_ex["dificuldade_id"], 1, fyd_titulo,
             "enunciado antigo", "resposta antiga", "[]", "", ""))
    fyd_conn.execute("INSERT INTO fyd_usuarios VALUES ('u1','Aluno Antigo','antigo@teste.local','x','aluno',1,'2026-01-01')")
    fyd_conn.execute("INSERT INTO fyd_progresso VALUES ('p1','u1','28f73bec-55f2-5054-bae5-c1e5afb6f69a',150,'2026-01-01')")
    fyd_conn.execute("INSERT INTO fyd_certificados VALUES ('c1','u1',?,'FYD-ANTIGO01','2026-01-01')",
                     (fyd_seed.FYD_BASICO,))
    fyd_conn.commit(); fyd_conn.close()
    fyd_banco = fyd_dbmod.FydBancoSQLite(fyd_caminho)
    fyd_modulo.fyd_semear(fyd_banco)
    assert len(fyd_banco.fyd_listar("fyd_modulos")) == 23
    assert len(fyd_banco.fyd_listar("fyd_exercicios")) == 91
    assert len(fyd_banco.fyd_listar("fyd_modelos_certificado")) == 9
    assert fyd_banco.fyd_listar("fyd_progresso")[0]["xp_ganho"] == 150
    fyd_cert = fyd_banco.fyd_listar("fyd_certificados")[0]
    assert fyd_cert["codigo"] == "FYD-ANTIGO01" and fyd_cert["modelo_id"]
    fyd_por_id = {e["id"]: e for e in fyd_banco.fyd_listar("fyd_exercicios")}
    assert fyd_por_id["28f73bec-55f2-5054-bae5-c1e5afb6f69a"]["titulo"] == "Listar arquivos e permissões"
    assert fyd_por_id["0df8dc44-3e47-51f3-9ea0-e75fd605a288"]["titulo"] == "Título editado pelo professor"


def test_painel_moderno_cards_filtros_e_versao():
    fyd_cli = fyd_cliente()
    fyd_cadastrar(fyd_cli, "Eva Painel", "eva@teste.local")
    fyd_html = fyd_cli.get("/painel").get_data(as_text=True)
    assert "FydelisLab 3.1" in fyd_html
    assert "módulos" in fyd_html and "exercícios" in fyd_html
    assert "grade-modulos" in fyd_html and "modulo-card" in fyd_html
    assert "Buscar" in fyd_html and "filtro-trilha" in fyd_html
    assert "A começar" in fyd_html and "Continuar de onde parei" in fyd_html
    assert "MikroTik RouterOS — avançado" not in fyd_html  # futuro oculto
    assert "Nível bloqueado" in fyd_html
    fyd_filtrado = fyd_cli.get("/painel?trilha=Windows").get_data(as_text=True)
    assert "Windows e PowerShell — básico" in fyd_filtrado
    assert "MikroTik RouterOS — avançado" not in fyd_filtrado.split("Módulos e trilhas")[1]
    fyd_busca = fyd_cli.get("/painel?q=intruso").get_data(as_text=True)
    assert "Linux — logs e detecção de intruso" not in fyd_busca  # intermediário oculto


def test_admin_modelo_certificado_e_emissao_manual_registrada():
    fyd_cli = fyd_cliente()
    fyd_entrar(fyd_cli, "admin@fydelislab.local", "Admin123!")
    fyd_html = fyd_cli.get("/admin").get_data(as_text=True)
    assert "Novo modelo de certificado" in fyd_html
    assert "Emitir / reemitir certificado" in fyd_html
    fyd_resp = fyd_cli.post("/admin/modelos-certificado/novo", data={
        "fyd_csrf": fyd_csrf(fyd_cli, "/admin/modelos-certificado/novo"),
        "titulo": "Certificado Teste Manual", "texto": "Texto do modelo",
        "cor": "#35c4ff", "dificuldade_id": "", "trilha": "Linux",
        "criterio_tipo": "trilha", "criterio_percentual": "100",
        "ordem": "99", "ativo": "1"})
    assert fyd_resp.status_code == 302
    fyd_db = fyd_modulo.fyd_obter_banco()
    fyd_modelo = [m for m in fyd_db.fyd_listar("fyd_modelos_certificado")
                  if m["titulo"] == "Certificado Teste Manual"][0]
    fyd_aluno = [u for u in fyd_db.fyd_listar("fyd_usuarios")
                 if u["email"] == "aluno@fydelislab.local"][0]
    # sem motivo não emite
    fyd_cli.post("/admin/certificados/emitir", data={
        "fyd_csrf": fyd_csrf(fyd_cli, "/admin"),
        "usuario_id": fyd_aluno["id"], "modelo_id": fyd_modelo["id"],
        "motivo_manual": ""})
    assert not [c for c in fyd_db.fyd_listar("fyd_certificados")
                if c.get("modelo_id") == fyd_modelo["id"]]
    fyd_cli.post("/admin/certificados/emitir", data={
        "fyd_csrf": fyd_csrf(fyd_cli, "/admin"),
        "usuario_id": fyd_aluno["id"], "modelo_id": fyd_modelo["id"],
        "motivo_manual": "Concluiu em aula presencial, prova conferida"})
    fyd_cert = [c for c in fyd_db.fyd_listar("fyd_certificados")
                if c.get("modelo_id") == fyd_modelo["id"]][0]
    assert fyd_cert["origem"] == "manual"
    assert "aula presencial" in fyd_cert["motivo_manual"]
    assert fyd_cert["emitido_por"] == "admin@fydelislab.local"
    fyd_codigo_antigo = fyd_cert["codigo"]
    fyd_cli.post("/admin/certificados/emitir", data={
        "fyd_csrf": fyd_csrf(fyd_cli, "/admin"),
        "usuario_id": fyd_aluno["id"], "modelo_id": fyd_modelo["id"],
        "motivo_manual": "Reemissão a pedido do aluno", "reemitir": "1"})
    fyd_cert2 = [c for c in fyd_db.fyd_listar("fyd_certificados")
                 if c.get("modelo_id") == fyd_modelo["id"]][0]
    assert fyd_cert2["codigo"] != fyd_codigo_antigo
    fyd_publico = fyd_cliente().get(
        f"/verificar?codigo={fyd_cert2['codigo']}").get_data(as_text=True)
    assert "Certificado Teste Manual" in fyd_publico and "manual" in fyd_publico


def test_sql_separado_tabelas_e_inserts():
    import seed as fyd_seed
    fyd_base = os.path.join(os.path.dirname(__file__), "..", "supabase")
    fyd_tabelas = open(os.path.join(fyd_base, "01-tabelas.sql"), encoding="utf-8").read()
    fyd_inserts = open(os.path.join(fyd_base, "02-inserts.sql"), encoding="utf-8").read()
    fyd_schema = open(os.path.join(fyd_base, "schema.sql"), encoding="utf-8").read()
    assert fyd_tabelas.lower().count("enable row level security") == 12
    assert "create policy" not in fyd_tabelas.lower()
    for fyd_tabela in ("fyd_usuarios", "fyd_modulos", "fyd_exercicios",
                       "fyd_modelos_certificado", "fyd_glossario",
                       "fyd_eventos_seguranca", "fyd_auditoria_admin"):
        assert f"create table if not exists public.{fyd_tabela}" in fyd_tabelas
    assert fyd_inserts.count("insert into public.fyd_modulos") == len(fyd_seed.fyd_modulos_seed) == 23
    assert fyd_inserts.count("insert into public.fyd_exercicios") == len(fyd_seed.fyd_exercicios_seed) == 91
    assert fyd_inserts.count("insert into public.fyd_modelos_certificado") == 9
    assert fyd_inserts.count("insert into public.fyd_glossario") == 20
    assert "on conflict (id) do nothing" in fyd_inserts
    assert "admin@fydelislab.local" not in fyd_inserts
    assert "senha_hash" not in fyd_inserts
    assert "fyd_eventos_seguranca" in fyd_schema and "fyd_glossario" in fyd_schema


def test_admin_usuarios_bloqueio_remocao_e_seguranca():
    fyd_aluno = fyd_cliente()
    fyd_cadastrar(fyd_aluno, "Fabio Bloqueio", "fabio@teste.local")
    assert fyd_aluno.get("/admin/usuarios").status_code == 403
    assert fyd_aluno.get("/admin/seguranca").status_code == 403
    # login falho gera evento
    fyd_errado = fyd_cliente()
    fyd_entrar(fyd_errado, "fabio@teste.local", "SenhaErrada1")
    fyd_admin = fyd_cliente()
    fyd_entrar(fyd_admin, "admin@fydelislab.local", "Admin123!")
    fyd_db = fyd_modulo.fyd_obter_banco()
    fyd_usuario = [u for u in fyd_db.fyd_listar("fyd_usuarios")
                   if u["email"] == "fabio@teste.local"][0]
    fyd_lista = fyd_admin.get("/admin/usuarios?q=fabio").get_data(as_text=True)
    assert "Fabio Bloqueio" in fyd_lista and "Nota" in fyd_lista
    # bloquear encerra sessão ativa e impede novo login
    fyd_admin.post(f"/admin/usuarios/{fyd_usuario['id']}/acao", data={
        "fyd_csrf": fyd_csrf(fyd_admin, f"/admin/usuarios/{fyd_usuario['id']}"),
        "acao": "bloquear", "motivo": "Teste de bloqueio"})
    assert fyd_aluno.get("/painel").status_code == 302
    fyd_tenta = fyd_cliente()
    fyd_resp = fyd_entrar(fyd_tenta, "fabio@teste.local", "SenhaForte1")
    assert "bloqueada" in fyd_resp.get_data(as_text=True)
    # desbloquear e entrar de novo
    fyd_admin.post(f"/admin/usuarios/{fyd_usuario['id']}/acao", data={
        "fyd_csrf": fyd_csrf(fyd_admin, f"/admin/usuarios/{fyd_usuario['id']}"),
        "acao": "desbloquear", "motivo": "Teste concluído"})
    fyd_volta = fyd_cliente()
    assert fyd_entrar(fyd_volta, "fabio@teste.local", "SenhaForte1").status_code == 302
    # análise mostra login falho, bloqueio e auditoria; exportação protegida
    fyd_seg = fyd_admin.get("/admin/seguranca").get_data(as_text=True)
    assert "login_falho" in fyd_seg and "bloquear_usuario" in fyd_seg
    assert "senha_hash" not in fyd_seg
    assert fyd_admin.get("/admin/seguranca/exportar?formato=csv").status_code == 200
    assert fyd_admin.get("/admin/seguranca/exportar?formato=json").status_code == 200
    assert fyd_volta.get("/admin/seguranca/exportar").status_code == 403
    # remoção exige confirmação forte e anonimiza
    fyd_admin.post(f"/admin/usuarios/{fyd_usuario['id']}/acao", data={
        "fyd_csrf": fyd_csrf(fyd_admin, f"/admin/usuarios/{fyd_usuario['id']}"),
        "acao": "remover", "motivo": "Pedido do aluno", "confirmacao": "sim"})
    assert [u for u in fyd_db.fyd_listar("fyd_usuarios")
            if u["id"] == fyd_usuario["id"]][0]["status"] == "ativo"
    fyd_admin.post(f"/admin/usuarios/{fyd_usuario['id']}/acao", data={
        "fyd_csrf": fyd_csrf(fyd_admin, f"/admin/usuarios/{fyd_usuario['id']}"),
        "acao": "remover", "motivo": "Pedido do aluno", "confirmacao": "REMOVER"})
    fyd_removido = [u for u in fyd_db.fyd_listar("fyd_usuarios")
                    if u["id"] == fyd_usuario["id"]][0]
    assert fyd_removido["status"] == "removido"
    assert fyd_removido["nome"] == "Usuário removido"
    assert "fabio@teste.local" not in fyd_removido["email"]
    assert fyd_volta.get("/painel").status_code == 302
    # último admin protegido
    fyd_admin_user = [u for u in fyd_db.fyd_listar("fyd_usuarios")
                      if u["email"] == "admin@fydelislab.local"][0]
    # garante que ele é o único admin ativo neste cenário de teste
    for fyd_outro in fyd_db.fyd_listar("fyd_usuarios"):
        if fyd_outro["papel"] == "admin" and fyd_outro["id"] != fyd_admin_user["id"]:
            fyd_db.fyd_atualizar("fyd_usuarios", fyd_outro["id"], {"papel": "aluno"})
    fyd_resp = fyd_admin.post(f"/admin/usuarios/{fyd_admin_user['id']}/acao", data={
        "fyd_csrf": fyd_csrf(fyd_admin, f"/admin/usuarios/{fyd_admin_user['id']}"),
        "acao": "rebaixar", "motivo": "teste"}, follow_redirects=True)
    assert "último administrador" in fyd_resp.get_data(as_text=True)


def test_cenario_captura_nota_desempenho_e_progresso_separados():
    import seed as fyd_seed
    fyd_cli = fyd_cliente()
    fyd_cadastrar(fyd_cli, "Gabi Captura", "gabi@teste.local")
    fyd_linux = [e for e in fyd_seed.fyd_exercicios_seed
                 if e["modulo_id"] == fyd_seed.fyd_modulos_seed[0]["id"]]
    # 1 erro para revisar + 4 concluídos = 600 XP, como na captura
    fyd_responder(fyd_cli, fyd_linux[3]["id"], "chmod 777 segredos.txt")
    for fyd_ex in fyd_linux[:4]:
        fyd_responder(fyd_cli, fyd_ex["id"], fyd_ex["resposta_esperada"])
    fyd_painel = fyd_cli.get("/painel").get_data(as_text=True)
    assert "Nota de desempenho" in fyd_painel and "8,0" in fyd_painel
    assert "Progresso:" in fyd_painel and "4/91" in fyd_painel
    assert "600 XP" in fyd_painel and "Parabéns pelo avanço" in fyd_painel
    assert "0,5" not in fyd_painel
    assert "Continuar de onde parei" in fyd_painel
    assert "Revisão opcional" in fyd_painel


def test_progressao_merecida_oculta_futuro_e_barra_manipulacao():
    import seed as fyd_seed
    fyd_cli = fyd_cliente()
    fyd_cadastrar(fyd_cli, "Heitor Progresso", "heitor@teste.local")
    fyd_painel = fyd_cli.get("/painel").get_data(as_text=True)
    for fyd_nome in ("Básico", "Intermediário", "Avançado"):
        assert fyd_nome in fyd_painel
    assert "MikroTik RouterOS — avançado" not in fyd_painel
    assert "AD DS — controlador de domínio" not in fyd_painel
    assert "Nível bloqueado" in fyd_painel
    fyd_inter = [e for e in fyd_seed.fyd_exercicios_seed
                 if e["dificuldade_id"] == fyd_seed.FYD_INTER][0]
    assert fyd_cli.get(f"/exercicio/{fyd_inter['id']}").status_code == 403
    assert fyd_cli.post(f"/exercicio/{fyd_inter['id']}", data={
        "fyd_csrf": fyd_csrf(fyd_cli, "/painel"),
        "resposta": fyd_inter["resposta_esperada"]}).status_code == 403
    # POST forjado de XP/conclusão é recusado e registrado
    fyd_basico = [e for e in fyd_seed.fyd_exercicios_seed
                  if e["dificuldade_id"] == fyd_seed.FYD_BASICO][0]
    fyd_forjado = fyd_cli.post(f"/exercicio/{fyd_basico['id']}", data={
        "fyd_csrf": fyd_csrf(fyd_cli, f"/exercicio/{fyd_basico['id']}"),
        "resposta": fyd_basico["resposta_esperada"], "xp_ganho": "99999",
        "concluido": "1"})
    assert fyd_forjado.status_code == 400
    fyd_db = fyd_modulo.fyd_obter_banco()
    fyd_eventos = [e for e in fyd_db.fyd_listar("fyd_eventos_seguranca")
                   if e["tipo"] == "manipulacao_progressao"]
    assert len(fyd_eventos) >= 2
    # concluir o básico com nota abre o intermediário, não o avançado
    for fyd_ex in [e for e in fyd_seed.fyd_exercicios_seed
                   if e["dificuldade_id"] == fyd_seed.FYD_BASICO]:
        fyd_responder(fyd_cli, fyd_ex["id"], fyd_ex["resposta_esperada"])
    assert fyd_cli.get(f"/exercicio/{fyd_inter['id']}").status_code == 200
    fyd_avanc = [e for e in fyd_seed.fyd_exercicios_seed
                 if e["dificuldade_id"] == fyd_seed.FYD_AVANC][0]
    assert fyd_cli.get(f"/exercicio/{fyd_avanc['id']}").status_code == 403
    # exceção admin registrada abre o avançado
    fyd_admin = fyd_cliente()
    fyd_entrar(fyd_admin, "admin@fydelislab.local", "Admin123!")
    fyd_usuario = [u for u in fyd_db.fyd_listar("fyd_usuarios")
                   if u["email"] == "heitor@teste.local"][0]
    fyd_admin.post("/admin/liberar-nivel", data={
        "fyd_csrf": fyd_csrf(fyd_admin, "/admin"),
        "usuario_id": fyd_usuario["id"],
        "dificuldade_id": fyd_seed.FYD_AVANC,
        "motivo": "Aproveitamento comprovado em aula"})
    assert fyd_cli.get(f"/exercicio/{fyd_avanc['id']}").status_code == 200
    assert any(a["acao"] == "liberar_nivel_excecao"
               for a in fyd_db.fyd_listar("fyd_auditoria_admin"))


def test_video_assembly_programacao_e_pentest_autorizado():
    import seed as fyd_seed
    fyd_tipos = {e["tipo_exercicio"] for e in fyd_seed.fyd_exercicios_seed}
    assert {"assembly", "programacao", "pentest"} <= fyd_tipos
    fyd_linguagens = {e["linguagem"] for e in fyd_seed.fyd_exercicios_seed}
    assert {"Assembly", "C", "C++"} <= fyd_linguagens
    for fyd_ex in fyd_seed.fyd_exercicios_seed:
        if fyd_ex["tipo_exercicio"] in ("assembly", "programacao"):
            assert fyd_ex["codigo_trecho"] or fyd_ex["linguagem"]
    fyd_html = fyd_cliente().get("/").get_data(as_text=True)
    assert "pentest autorizado" in fyd_html
    assert "Assembly, C e C++" in fyd_html
    assert "Básico, Intermediário e Avançado — separados" in fyd_html
    # admin cadastra vídeo; aluno vê player sem autoplay e com transcrição
    fyd_admin = fyd_cliente()
    fyd_entrar(fyd_admin, "admin@fydelislab.local", "Admin123!")
    fyd_db = fyd_modulo.fyd_obter_banco()
    fyd_alvo = [e for e in fyd_seed.fyd_exercicios_seed
                if e["resposta_esperada"] == "pwd"][0]
    fyd_reg = [e for e in fyd_db.fyd_listar("fyd_exercicios")
               if e["id"] == fyd_alvo["id"]][0]
    fyd_dados = {c: str(fyd_reg.get(c) or "") for c in
                 ("modulo_id", "dificuldade_id", "ordem", "titulo", "enunciado",
                  "objetivo", "situacao", "passo", "formato_exemplo",
                  "tipo_exercicio", "linguagem", "terminal_tipo", "codigo_trecho",
                  "resposta_esperada", "dica", "explicacao", "xp")}
    fyd_dados.update({
        "fyd_csrf": fyd_csrf(fyd_admin, f"/admin/exercicios/{fyd_alvo['id']}/editar"),
        "alternativas": "", "saida_simulada": fyd_reg.get("saida_simulada", ""),
        "video_url": "https://www.youtube.com/watch?v=abc123XYZ_-",
        "video_titulo": "Vídeo: onde estou no terminal",
        "video_descricao": "Apoio curto ao exercício.",
        "video_transcricao": "Transcrição: pwd mostra a pasta atual.",
        "obrigatorio": "1", "ativo": "1"})
    assert fyd_admin.post(f"/admin/exercicios/{fyd_alvo['id']}/editar",
                          data=fyd_dados).status_code == 302
    fyd_cli = fyd_cliente()
    fyd_cadastrar(fyd_cli, "Igor Video", "igor@teste.local")
    fyd_pagina = fyd_cli.get(f"/exercicio/{fyd_alvo['id']}").get_data(as_text=True)
    assert "youtube-nocookie.com/embed/abc123XYZ_-" in fyd_pagina
    assert "autoplay" not in fyd_pagina
    assert "Transcrição: pwd mostra a pasta atual." in fyd_pagina
    assert "Ouvir resumo do vídeo" in fyd_pagina
