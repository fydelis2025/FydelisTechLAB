<p align="center">
  <img src="static/logo-fydelis.png" alt="Logo do FydelisTechOS" width="180">
</p>

<h1 align="center">FydelisLab Web 3.1</h1>

<p align="center">
  Formação online em <strong>pentest autorizado e defesa</strong> do FydelisTechOS,
  por <strong>Adiel Santos Fontes</strong>.<br>
  23 módulos · 91 exercícios/provas · básico ao avançado · áudio acessível.
</p>

<p align="center">
  <img src="exemplos/captura-inicio.png" alt="Página inicial do FydelisLab" width="900">
</p>

> **Regra da casa:** ensino para fins de estudo, defesa e compreensão de
> segurança — **não é ensino para hackear**, invadir ou prejudicar terceiros.
> Laboratório simulado, somente sistemas próprios ou com autorização.
> Aprender para proteger.

## Onde fica cada coisa

| Parte | Onde fica |
|---|---|
| Código do site | **GitHub** (este repositório) |
| Módulos, exercícios, usuários, progresso, certificados, eventos e auditoria | **Supabase** (produção) |
| Site rodando | **Fly.io** |
| Chaves (`SUPABASE_SERVICE_ROLE_KEY`, `SECRET_KEY`) | Somente **Fly secrets / ambiente do servidor**, nunca no GitHub |

Nenhum banco local, `.env`, segredo, certificado pessoal ou dado pessoal vai
para o GitHub. O SQLite existe só como modo local de demonstração no seu
computador.

## O que o aluno encontra

- **Básico, Intermediário e Avançado separados**, cada nível com módulos,
  progresso, nota de desempenho, XP, certificado e badge próprios.
  **Progressão merecida:** o próximo nível só abre ao concluir os exercícios
  obrigatórios do nível atual com nota mínima (padrão 7,0, configurável pelo
  admin). Módulo de nível não merecido **não aparece** para o aluno; acesso
  por URL direta, POST forjado e replay são barrados no servidor e registrados
  como evento de segurança. Exceção só pelo admin, com motivo em auditoria.
- **Nota de desempenho separada do progresso:** nota é acertos divididos pelas
  tentativas no que o aluno já fez (4 concluídos, 600 XP e 1 erro = **8,0**).
  Progresso é quantos exercícios do total já foram feitos. Um não castiga o outro.
- Painel moderno em cards, com busca e filtros, barras de progresso e
  **“Continuar de onde parei”** para o próximo exercício pendente. Revisão é
  opcional e separada, sem travar o avanço.
- Prova clara e em terminal já aberto: título, **“O que você vai fazer”** em
  uma frase, situação, passo único e formato, com o terminal logo abaixo —
  **Linux no fydelterm**, **Windows/AD DS no PowerShell**, **MikroTik** e
  **Fortinet** no avançado, **disassembler** para Assembly/C/C++. Ao acertar:
  festa acessível, XP contabilizado na hora, nota/progresso atualizados,
  explicação e botão grande **“Próximo exercício”**.
- **Vídeo opcional por exercício/módulo** (YouTube, Vimeo ou .mp4/.webm),
  sem autoplay, com título, descrição e transcrição/resumo para deficiência visual.
- Trilhas: Linux, Windows, Redes (básico/intermediário/avançado), AD DS /
  controlador de domínio, Office, Macros defensivas, MikroTik, Fortinet,
  fundamentos/suporte, virtualização, backup, SQL, Python defensivo,
  segurança web, SOC/forense, nuvem/MFA, LGPD, **programação Assembly/C/C++**
  (lógica no básico, ponteiros/depuração no intermediário, memória/pilha/
  disassembler e código seguro no avançado), **pentest autorizado** (escopo,
  autorização escrita, evidência sem dano, relatório, correção e reteste) e
  glossário pesquisável.
- Certificado por nível e por trilha, com logo/cores do FydelisTechOS, nota,
  XP, data, código de verificação pública e badge compartilhável
  (1080×1080, 1080×1920 e 1200×630). É o certificado do laboratório: não
  promete emprego nem certificação oficial externa.
- Público: hackers éticos e iniciantes/curiosos — inclusive quem o meio chama
  de “lamer” — tratados com respeito. Todo hacker já foi iniciante.

<p align="center">
  <img src="exemplos/captura-painel.png" alt="Painel do aluno com nota e continuar de onde parou" width="900">
</p>

<p align="center">
  <img src="exemplos/captura-prova-fydelterm.png" alt="Prova no terminal fydelterm simulado" width="900">
</p>

## Acessibilidade — deficiência visual como requisito

Áudio em pt-BR lê apresentação, enunciado, dica, saída do terminal, feedback,
nota, progresso e certificado, com pausar/continuar, repetir, parar e
velocidade ajustável. HTML semântico, leitor de tela, navegação completa por
teclado, skip link, foco visível, contraste forte, botões grandes, fonte
ampliável, redução de movimento e alternativa textual para tudo que é visual.
Certo/errado nunca é só cor: o texto comemora o acerto ou pede para tentar
de novo sem castigo. Código é lido em trecho próprio, com alternativa textual.

## Painel do professor/admin

<p align="center">
  <img src="exemplos/captura-admin.png" alt="Painel de administração do FydelisLab" width="900">
</p>

Pelo painel **Administração**, sem mexer no código:

- Criar, editar e desativar **dificuldades (com nota mínima), trilhas/módulos
  e exercícios/provas obrigatórios ou opcionais, modelos de certificado e
  glossário**. No exercício: objetivo, situação, passo, formato, linguagem
  (Assembly/C/C++/Python), trecho de código, vídeo/transcrição, resposta,
  dica e explicação. **Liberar nível como exceção** exige motivo e fica em auditoria.
- Criar modelo de certificado por **nível** ou **trilha** (título, texto, cor,
  critério e percentual). Emissão automática quando o critério é cumprido;
  emissão/reemissão manual exige motivo e fica registrada como manual.
- **Usuários:** buscar, ver nota/XP/progresso/certificados, promover/rebaixar
  admin (com proteção do último admin), **bloquear** (encerra sessões na
  hora), desbloquear e **remover** com confirmação forte. Remoção anonimiza a
  conta, revoga certificados e preserva a auditoria.
- **Analisar intrusão:** eventos de login falho/ok, bloqueio por excesso de
  tentativas, cadastros, respostas repetidas, ações admin e alterações, com
  IP, navegador, filtros por período/tipo/busca, alertas simples e exportação
  CSV/JSON. Nunca mostra senha, hash, chave ou resposta correta.
- **Auditoria:** quem fez, o quê, quando, alvo e motivo.

## Arquitetura

- **Python + HTML:** Flask + templates Jinja, sem shell/eval.
- **Supabase:** PostgreSQL via REST/PostgREST, chave service-role somente no
  servidor, **RLS ligado nas 12 tabelas e nenhuma política pública**. O
  navegador nunca lê o banco direto e a resposta correta nunca desce.
- **Autenticação própria:** hash PBKDF2-SHA256, cookie HttpOnly/SameSite
  (Secure em produção), CSRF, limite de tentativas e revogação de sessão por
  versão ao bloquear/remover.
- **Fly.io:** `Dockerfile` não-root, healthcheck `/saude`, app em
  `0.0.0.0:$PORT`.

## Rodar local (demonstração)

```bash
cd fydelislab-web
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python app.py
```

Abra `http://localhost:8080`. Contas só do modo local
(desative com `FYD_DEMO=0`):

- Aluno: `aluno@fydelislab.local` / `Aluno123!`
- Admin: `admin@fydelislab.local` / `Admin123!`

Essas contas **não** vão para o Supabase de produção.

## Atualizar sua cópia antiga sem perder progresso

Se a sua tela mostra só os 9 exercícios antigos em lista, você está numa cópia
antiga ou com o servidor antigo ainda rodando. Para atualizar:

1. Pare o servidor antigo.
2. Extraia o zip novo numa pasta nova.
3. Copie o seu banco local antigo (`fydelislab-local.db`, se existir) para a
   pasta nova, com o mesmo nome. **Não apague esse arquivo**: ele guarda
   usuários, progresso e certificados locais.
4. Rode `python app.py` na pasta nova e abra `http://localhost:8080`.
5. Confira no topo do painel e no rodapé:
   **FydelisLab 3.1 · 23 módulos · 91 exercícios**.

A migração insere o currículo que falta por chave estável, atualiza textos
reconhecidos da versão antiga de 9 exercícios e preserva progresso,
tentativas, certificados e edições suas no admin.

## Preparar o Supabase (tabelas + inserts)

Ordem exata, no **SQL Editor** do seu projeto Supabase:

1. Cole e rode **`supabase/01-tabelas.sql`** inteiro (tabelas, índices,
   constraints e RLS). É idempotente.
2. Cole e rode **`supabase/02-inserts.sql`** inteiro (dificuldades, módulos,
   exercícios/provas, modelos de certificado e glossário). É idempotente e
   não duplica.
3. Confira as contagens:

```sql
select count(*) as dificuldades from public.fyd_dificuldades; -- esperado: 3
select count(*) as modulos from public.fyd_modulos; -- esperado: 17
select count(*) as exercicios from public.fyd_exercicios; -- esperado: 67
select count(*) as modelos_certificado from public.fyd_modelos_certificado; -- esperado: 9
select count(*) as glossario from public.fyd_glossario; -- esperado: 20
```

Alternativa: rodar **`supabase/schema.sql`** completo, que equivale às duas
partes juntas. Para atualizar um Supabase antigo, rode de novo na mesma ordem
(01, depois 02): não apaga progresso nem duplica conteúdo.

Depois, em **Project Settings → API**, pegue a **Project URL** e a chave
**service_role**. Guarde só no servidor/Fly secret — nunca no GitHub, nunca no
HTML, nunca em conversa.

### Virar admin em produção

1. Cadastre-se normalmente pelo site com seu e-mail.
2. No SQL Editor, rode trocando pelo seu e-mail:

```sql
update public.fyd_usuarios set papel = 'admin'
where email = 'seu-email@exemplo.com';
```

3. Saia e entre de novo: aparece o menu **Administração**.

## Publicar o código no GitHub (você executa, quando decidir)

1. Crie um repositório vazio no GitHub, por exemplo `fydelislab-web`.
2. Na pasta do projeto, confira que não há `.env` nem banco local:
   `git status` não deve listar `.env` nem `*.db`.
3. Suba o código:

```bash
cd fydelislab-web
git init
git add .
git commit -m "FydelisLab Web 3.1: laboratório de estudo e defesa"
git branch -M main
git remote add origin https://github.com/SEU-USUARIO/fydelislab-web.git
git push -u origin main
```

O GitHub Actions (`.github/workflows/testes.yml`) roda os testes sem nenhum
segredo, em modo local.

## Rodar no Fly.io (você executa, quando decidir)

Pré-requisitos: conta no Fly.io, `flyctl` instalado e Supabase preparado.

```bash
cd fydelislab-web
fly launch --no-deploy
fly secrets set SUPABASE_URL="https://SEU-PROJETO.supabase.co"
fly secrets set SUPABASE_SERVICE_ROLE_KEY="cole-a-chave-aqui"
fly secrets set SECRET_KEY="uma-frase-longa-e-secreta-sua"
fly deploy
fly open
```

Os valores dos segredos são digitados só no seu terminal.

## Testes

```bash
.venv/bin/pip install pytest
.venv/bin/python -m pytest tests -q
```

Cobrem migração do banco antigo de 9 exercícios, painel moderno com
cards/filtros/versão, terminais fydelterm/PowerShell/MikroTik/Fortinet, nota,
certificado/badge, admin de conteúdo/modelos, usuários com
bloqueio/remoção, análise de segurança/auditoria, SQL separado com RLS e
contagens do seed. Detalhes em `TESTES.md`.

## Segurança e ética

Veja `SECURITY.md`. Resumo: laboratório simulado, consentimento sempre,
conceitos ofensivos só para reconhecimento em alto nível com a mitigação, sem
payload, sem força bruta, sem bypass e sem receita de abuso.

## Licença

A licença é **decisão do Adiel antes de publicar** no GitHub. Este pacote não
inclui licença inventada: escolha a licença no repositório quando for subir o
código, ou mantenha o repositório privado até decidir.

---

FydelisLab — por Adiel Santos Fontes. Conhecimento para compreender, proteger
e evoluir, nunca para causar danos.
